"""PPO partagé, actions hybrides et GAE sur des trajectoires alignées par identité."""
import math

import torch
from torch import nn
from torch.distributions import Categorical, Normal


def layer(n_in, n_out, scale=math.sqrt(2)):
    linear = nn.Linear(n_in, n_out)
    nn.init.orthogonal_(linear.weight, scale)
    nn.init.zeros_(linear.bias)
    return linear


WIDTH = 120
LIFE_WIDTH = WIDTH + 24


def tower(width):
    return nn.Sequential(layer(width, 128), nn.Tanh(), layer(128, 128), nn.Tanh())


class Policy(nn.Module):
    def __init__(self, width=WIDTH):
        super().__init__()
        self.width = width
        self.actor = tower(width)
        self.verbs = layer(128, 24, .01)
        self.direction = layer(128, 2, .01)
        self.log_std = nn.Parameter(torch.full((2,), -.45))
        self.critic = nn.Sequential(tower(width), layer(128, 1, 1.))

    def value(self, obs):
        return self.critic(obs).squeeze(-1)

    def forward(self, obs, verb=None, raw=None):
        return self.actions(obs, self.actor(obs), self.value(obs), verb, raw)

    def verb_logits(self, obs, h):
        allowed = obs[:, 87:111] > .5
        busy = obs[:, 57] > .5
        resting = (obs[:, 13] > .5)
        if self.width >= WIDTH:
            resting = resting | (obs[:, 113] > .5)
        # Annuler n'a de sens que pendant une tâche ou le sommeil.
        allowed[:, 23] &= busy | resting
        # Préférence initiale pour terminer une tâche, avec fuite et annulation possibles.
        current = (obs[:, 59] * 23).round().long().unsqueeze(1)
        strength = 4. * busy.float()
        if self.width >= WIDTH:
            strength = strength + 4.9 * resting.float()
        prior = torch.zeros_like(obs[:, 87:111]).scatter_(1, current, strength[:, None])
        if self.width >= WIDTH:
            # One sleep decision can last much longer than a step of walking.
            prior[:, 5] -= 3. * (~resting).float()
        logits = self.verbs(h)
        if self.width == LIFE_WIDTH:
            # Moduler la dispersion du choix sans prescrire de verbe ni modifier le masque.
            temperature = 1 + obs[:, 143] * (.45 * obs[:, 120] + .25 * obs[:, 7] - .45 * obs[:, 121])
            logits = logits / temperature.clamp(.75, 1.25)[:, None]
        return (logits + prior).masked_fill(~allowed, -torch.inf)

    def actions(self, obs, h, value, verb=None, raw=None):
        return self.sample(self.verb_logits(obs, h), h, value, verb, raw)

    def sample(self, logits, h, value, verb=None, raw=None, motion_shift=None):
        choice = Categorical(logits=logits)
        mean = self.direction(h)
        if motion_shift is not None:
            mean = mean + motion_shift
        motion = Normal(mean, self.log_std.clamp(-2.5, .5).exp())
        if verb is None:
            verb, raw = choice.sample(), motion.sample()
        # Store the unconstrained sample. The tanh Jacobian cancels in the PPO ratio.
        logp = choice.log_prob(verb) + (verb < 2) * motion.log_prob(raw).sum(-1)
        entropy = choice.entropy() + choice.probs[:, :2].sum(-1) * motion.entropy().sum(-1)
        return verb, raw, logp, entropy, value


class RecurrentPolicy(Policy):
    """Deux mémoires privées par vie. Les projections nulles préservent un MLP transféré."""

    def __init__(self, hidden=64, width=WIDTH):
        super().__init__(width)
        self.hidden = hidden
        self.actor_gru = nn.GRU(128, hidden, batch_first=True)
        self.critic_gru = nn.GRU(128, hidden, batch_first=True)
        self.actor_delta = layer(hidden, 128, 0.)
        self.critic_delta = layer(hidden, 128, 0.)

    def initial_state(self, n):
        return self.log_std.new_zeros(n, 2, self.hidden)

    def encode(self, obs, state):
        # obs [vies, temps, capteurs], state [vies, acteur/critique, unités]
        a, c = self.actor(obs), self.critic[0](obs)
        ah, a_last = self.actor_gru(a, state[:, 0].unsqueeze(0).contiguous())
        ch, c_last = self.critic_gru(c, state[:, 1].unsqueeze(0).contiguous())
        h = a + self.actor_delta(ah)
        value = self.critic[1](c + self.critic_delta(ch)).squeeze(-1)
        return h, value, torch.stack((a_last[0], c_last[0]), dim=1)

    def step(self, obs, state):
        h, value, following = self.encode(obs[:, None], state)
        return self.actions(obs, h[:, 0], value[:, 0]), following

    def value(self, obs, state):
        return self.encode(obs[:, None], state)[1][:, 0]

    def forward(self, obs, state, valid, verb, raw):
        h, value, _ = self.encode(obs, state)
        # Exclure les pas de remplissage avant même de construire les distributions.
        return self.actions(obs[valid], h[valid], value[valid], verb[valid], raw[valid])


def make_policy(arch, legacy=False, weights=None):
    if arch == "gru" and legacy:
        raise ValueError("La GRU requiert le lecteur EidosPPO2")
    policy = RecurrentPolicy() if arch == "gru" else Policy(111 if legacy else WIDTH)
    if weights is not None:
        if arch == "gru" and "actor_gru.weight_ih_l0" not in weights:
            # Valider strictement la partie MLP avant d'ajouter la mémoire.
            base = Policy()
            base.load_state_dict(weights)
            weights = {**policy.state_dict(), **weights}
        policy.load_state_dict(weights)
    return policy.eval()


def gae(rewards, values, done, live, bootstrap, gamma, lam):
    """Chaque colonne est une vie. Une limite de temps conserve la valeur suivante."""
    advantage = torch.zeros_like(rewards)
    tail = torch.zeros_like(bootstrap)
    following = bootstrap
    for t in reversed(range(len(rewards))):
        discount = gamma * (~done[t])
        delta = rewards[t] + discount * following - values[t]
        tail = (delta + discount * lam * tail) * live[t]
        advantage[t] = tail
        following = values[t]
    return advantage, advantage + values


def optimize(model, optimizer, batch, cfg):
    batch = {key: data.to(next(model.parameters()).device) for key, data in batch.items()}
    recurrent = "valid" in batch
    valid = batch.get("valid", slice(None))
    active = batch["adv"][valid]
    adv = (batch["adv"] - active.mean()) / (active.std(unbiased=False) + 1e-8)
    size = cfg.batch_size // cfg.seq_len if recurrent else cfg.batch_size
    records = []
    for _ in range(cfg.epochs):
        epoch = []
        for i in torch.randperm(len(adv), device=adv.device).split(size):
            if recurrent:
                mask = valid[i]
                _, _, logp, entropy, value = model(batch["obs"][i], batch["state"][i], mask,
                                                 batch["verb"][i], batch["raw"][i])
            else:
                mask = slice(None)
                _, _, logp, entropy, value = model(batch["obs"][i], batch["verb"][i], batch["raw"][i])
            logratio = logp - batch["logp"][i][mask]
            ratio = logratio.exp()
            clipped = ratio.clamp(1 - cfg.clip, 1 + cfg.clip)
            advantage = adv[i][mask]
            actor_loss = -torch.min(ratio * advantage, clipped * advantage).mean()
            value_loss = (value - batch["target"][i][mask]).square().mean()
            loss = actor_loss + .5 * value_loss - cfg.entropy * entropy.mean()
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            norm = nn.utils.clip_grad_norm_(model.parameters(), .5, error_if_nonfinite=True)
            optimizer.step()
            with torch.no_grad():
                kl = (ratio - 1 - logratio).mean()
                fraction = ((ratio - 1).abs() > cfg.clip).float().mean()
                epoch.append(torch.stack([actor_loss, value_loss, entropy.mean(), kl, fraction, norm]))
        records.extend(epoch)
        if torch.stack(epoch)[:, 3].mean().item() > cfg.target_kl:
            break
    keys = ("policy_loss", "value_loss", "entropy", "kl", "clip_fraction", "grad_norm")
    result = dict(zip(keys, torch.stack(records).mean(0).tolist()))
    target = batch["target"][valid]
    variance = target.var(unbiased=False)
    result["explained"] = (1 - (target - batch["value"][valid]).var(unbiased=False) / variance).item() if variance > 1e-8 else None
    return result