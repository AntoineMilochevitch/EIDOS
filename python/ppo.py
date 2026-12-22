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
        h = self.actor(obs)
        allowed = obs[:, 87:111] > .5
        busy = obs[:, 57] > .5
        resting = (obs[:, 13] > .5)
        if self.width == WIDTH:
            resting = resting | (obs[:, 113] > .5)
        # Annuler n'a de sens que pendant une tâche ou le sommeil.
        allowed[:, 23] &= busy | resting
        # Préférence initiale pour terminer une tâche, avec fuite et annulation possibles.
        current = (obs[:, 59] * 23).round().long().unsqueeze(1)
        strength = 4. * busy.float()
        if self.width == WIDTH:
            strength = strength + 4.9 * resting.float()
        prior = torch.zeros_like(obs[:, 87:111]).scatter_(1, current, strength[:, None])
        if self.width == WIDTH:
            # One sleep decision can last much longer than a step of walking.
            prior[:, 5] -= 3. * (~resting).float()
        choice = Categorical(logits=(self.verbs(h) + prior).masked_fill(~allowed, -torch.inf))
        motion = Normal(self.direction(h), self.log_std.clamp(-2.5, .5).exp())
        if verb is None:
            verb, raw = choice.sample(), motion.sample()
        # Store the unconstrained sample. The tanh Jacobian cancels in the PPO ratio.
        logp = choice.log_prob(verb) + (verb < 2) * motion.log_prob(raw).sum(-1)
        entropy = choice.entropy() + choice.probs[:, :2].sum(-1) * motion.entropy().sum(-1)
        return verb, raw, logp, entropy, self.value(obs)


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
    adv = batch["adv"]
    adv = (adv - adv.mean()) / (adv.std(unbiased=False) + 1e-8)
    records = []
    for _ in range(cfg.epochs):
        epoch = []
        for i in torch.randperm(len(adv), device=adv.device).split(cfg.batch_size):
            _, _, logp, entropy, value = model(batch["obs"][i], batch["verb"][i], batch["raw"][i])
            logratio = logp - batch["logp"][i]
            ratio = logratio.exp()
            clipped = ratio.clamp(1 - cfg.clip, 1 + cfg.clip)
            actor_loss = -torch.min(ratio * adv[i], clipped * adv[i]).mean()
            value_loss = (value - batch["target"][i]).square().mean()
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
    target = batch["target"]
    variance = target.var(unbiased=False)
    result["explained"] = (1 - (target - batch["value"]).var(unbiased=False) / variance).item() if variance > 1e-8 else None
    return result