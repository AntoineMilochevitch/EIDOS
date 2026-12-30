"""Adaptateur LLAPI des lecteurs EidosPPO2 et EidosPPO1. Une décision par seconde simulée."""
from pathlib import Path

import numpy as np
import torch
from mlagents_envs.base_env import ActionTuple
from mlagents_envs.environment import UnityEnvironment
from mlagents_envs.side_channel.environment_parameters_channel import EnvironmentParametersChannel

from ppo import gae, WIDTH, LIFE_WIDTH

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / "builds" / "Eidos" / "Eidos.exe"
DAY = 600


class Simulator:
    def __init__(self, cfg, directory, watch=False):
        self.life = getattr(cfg, "persistent", False)
        extra = ["--life-dir", str(directory), "--affect", str(int(cfg.affect))] if self.life else []
        if self.life:
            extra += ["--biography", str(int(getattr(cfg, "biography", False)))]
            mode = getattr(cfg, "emotion_policy", None)
            extra += ["--long-memory", str(int(mode in ("stable", "balanced", "adaptive")))]
            extra += ["--adaptive-mood", str(int(mode in ("balanced", "adaptive")))]
        self.predictive = getattr(cfg, "predictive", False)
        if self.predictive:
            extra += ["--lewm", "1"]
        self.channel = EnvironmentParametersChannel()
        self.learners = cfg.learners
        self.legacy = getattr(cfg, "legacy", False)
        player = ROOT / "builds/EidosV1/Eidos.exe" if self.legacy else PLAYER
        self.resilience = getattr(cfg, "resilience", False)
        self.spatial_memory = self.resilience and getattr(cfg,"resilience_mode","both")!="escape"
        self.autonomy = getattr(cfg,"autonomy",False)
        if self.autonomy:
            player = ROOT / "builds/Eidos97/Eidos.exe"
            extra += ["--resilience", "1", "--autonomy", "1"]
        elif self.spatial_memory:
            player = ROOT / "builds/Eidos96/Eidos.exe"
            extra += ["--resilience", "1"]
        if not player.is_file():
            raise FileNotFoundError(f"Lecteur manquant {player}. Utiliser --init pour transférer les poids.")
        self.env = UnityEnvironment(
            file_name=str(player), worker_id=cfg.worker, seed=cfg.seed,
            side_channels=[self.channel], no_graphics=not (watch or cfg.show), timeout_wait=180,
            additional_args=extra + ["--llapi", "--ppo", "1", "--watch", str(int(watch)),
                             "--scenario", cfg.scenario, "--population", str(cfg.population),
                             "--learners", str(cfg.learners), "--seed", str(cfg.seed),
                             "-logFile", str(Path(directory) / f"unity-{cfg.worker}.log")])

    def reset(self, seed):
        self.channel.set_float_parameter("map_seed", float(seed))
        self.env.reset()
        self.name, = self.env.behavior_specs
        spec = self.env.behavior_specs[self.name]
        name, width = ("EidosPPO1?", 111) if self.legacy else ("EidosPPO2?", WIDTH + 6)
        if self.life:
            name, width = "EidosLife1?", LIFE_WIDTH + 7
        if self.predictive:
            name = "EidosMind1?"
        if self.autonomy:
            name, width = "EidosMind3?", LIFE_WIDTH + 17
        elif self.spatial_memory:
            name, width = "EidosMind2?", LIFE_WIDTH + 11
        if (not self.name.startswith(name) or spec.action_spec.continuous_size != (6 if self.predictive else 2) or
                list(spec.action_spec.discrete_branches) != [24] or
                [s.shape for s in spec.observation_specs] != [(width,)]):
            raise RuntimeError("Lecteur incompatible. Recompiler Unity avec le mode PPO correspondant.")
        decisions, _ = self.env.get_steps(self.name)
        if not (1 <= len(decisions) <= self.learners) or (not self.life and len(decisions) != self.learners):
            raise RuntimeError("Nombre de places contrôlées incorrect après reset")
        return decisions

    def step(self, verb, raw, signal=None):
        move = raw.tanh() * (verb < 2)[:, None]
        if self.predictive:
            if signal is None or signal.shape != (len(verb), 4) or not torch.isfinite(signal).all():
                raise RuntimeError("Signal anticipatoire manquant ou non fini")
            move = torch.cat((move, signal.clamp(-1, 1)), dim=-1)
        self.env.set_actions(self.name, ActionTuple(continuous=move.numpy(), discrete=verb.int()[:, None].numpy()))
        self.env.step()
        return self.env.get_steps(self.name)

    def close(self):
        self.env.close()


def align(ids, current, terminal):
    """Les récompenses de t+1 sont dans l'ordre des nouveaux lots, y compris au dernier décès."""
    expected = set(ids)
    alive, ended = set(current.agent_id.tolist()), set(terminal.agent_id.tolist())
    if (len(expected) != len(ids) or len(ended) != len(terminal) or
            len(alive) != len(current) or not ended <= expected):
        raise RuntimeError("Identifiants LLAPI dupliqués ou terminaux inattendus")
    # On extinction, DecisionSteps may already contain reused IDs from the next world.
    if ended != expected and alive != expected - ended:
        raise RuntimeError("Transition LLAPI manquante ou croisement de vies")
    groups = (terminal,) if ended == expected else (current, terminal)
    reward = {int(k): r for group in groups for k, r in zip(group.agent_id, group.reward)}
    return torch.tensor([reward[k] for k in ids], dtype=torch.float32), torch.tensor([k in ended for k in ids])


def sequences(data, live, starts, length):
    """Tronçons contigus par vie, complétés uniquement à droite."""
    steps, n = live.shape
    blocks = len(starts)
    def split(tensor):
        tail = tensor.shape[2:]
        padded = tensor.new_zeros((blocks * length, n, *tail))
        padded[:steps] = tensor
        return padded.reshape(blocks, length, n, *tail).transpose(1, 2)

    valid = split(live)
    keep = valid.any(-1)
    result = {key: split(value)[keep] for key, value in data.items()}
    result.update(valid=valid[keep], state=torch.stack(starts)[keep])
    return result


@torch.no_grad()
def collect(sim, policy, seed, steps, cfg, training=True, observe=None, memory=None, mind=None, emotions=None):
    decisions = sim.reset(seed)
    n = len(decisions)
    columns = {int(k): i for i, k in enumerate(decisions.agent_id)}
    shape = (steps, n)
    live = torch.zeros(shape, dtype=torch.bool)
    done = torch.zeros_like(live)
    recall = torch.zeros(*shape,4) if getattr(sim,"resilience",False) else None
    routes = torch.zeros(*shape,9) if getattr(sim,"autonomy",False) else None
    rewards = torch.zeros(shape)
    width = LIFE_WIDTH if memory is not None else (111 if sim.legacy else WIDTH)
    totals = np.zeros(6, dtype=np.float64)
    data = {"obs": torch.zeros(*shape, width), "raw": torch.zeros(*shape, 2),
            "verb": torch.zeros(shape, dtype=torch.long), "logp": torch.zeros(shape),
            "value": torch.zeros(shape)}
    state = policy.initial_state(n) if hasattr(policy, "initial_state") else None
    if memory is not None:
        if state is None or steps != DAY:
            raise ValueError("Le mode persistant attend une GRU et un jour de collecte")
        people = decisions.obs[0][:, -1].astype(int).tolist()
        if len(set(people)) != n or not set(memory).issubset(people):
            raise RuntimeError("Identités persistantes incompatibles")
        for i, person in enumerate(people):
            if person in memory:
                state[i] = memory[person]
        totals -= decisions.obs[0][:, width:width+6].sum(axis=0, dtype=np.float64)
    if emotions is not None:
        if memory is None or training:
            raise ValueError("L'adaptation émotionnelle utilise la GRU de survie gelée")
        emotions.begin(steps, people)
    if mind is not None:
        mind.begin(steps, people)
        if recall is not None:
            mind.imagination.planner.water_search = getattr(cfg,"water_search",False)
            mind.imagination.planner.escape_adjustment = getattr(cfg,"resilience_mode","both")!="memory"
    starts = []
    reset_memory = getattr(cfg, "reset_memory", False)
    bootstrap = torch.zeros(n)
    for t in range(steps):
        ids = decisions.agent_id.tolist()
        slots = [columns[k] for k in ids]
        if memory is not None and [people[i] for i in slots] != decisions.obs[0][:, -1].tolist():
            raise RuntimeError("Réaffectation d'une place au cours d'une journée")
        obs = torch.from_numpy(decisions.obs[0][:, :width])
        if observe is not None:
            obs = observe(obs)
        if state is None:
            verb, raw, logp, _, value = policy(obs)
        else:
            if training and t % cfg.seq_len == 0:
                starts.append(state.clone())
            prior = state[slots]
            if emotions is None:
                outputs, following = policy.step(obs, prior)
            else:
                outputs, following = emotions.step(policy, obs, prior, t, slots)
            verb, raw, logp, _, value = outputs
            if not reset_memory:
                state[slots] = following
        if getattr(mind,"execute_plan",False):
            if training or emotions is None or not emotions.motor:
                raise ValueError("Le plan actif exige le contrôleur adaptatif sans optimisation PPO")
            local = None
            if recall is not None:
                local = (torch.from_numpy(decisions.obs[0][:,width+6:width+10]) if sim.spatial_memory
                         else obs.new_zeros(len(obs),4))
                recall[t,slots] = local
            extras = {}
            if routes is not None:
                sites = torch.from_numpy(decisions.obs[0][:,width+10:width+16])
                nav = mind.navigation.prepare(obs,slots,sites)
                routes[t,slots] = nav
                extras["navigation"] = nav
            verb,raw,changed = mind.imagination.observe(mind.net,obs,prior[:,0],verb,raw,t,slots,
                                                       execute=True,recall=local,**extras)
            if routes is not None:
                mind.navigation.record(obs,slots,nav,verb,raw)
            if changed.any():
                # Never train the GRU's emotional or motor residuals on a substituted
                # action. The waking mask excludes every return spanning the substitution.
                replaced = torch.as_tensor(slots)[changed]
                emotions.buffer["awake"][t,replaced] = False
                emotions.buffer["verb"][t,replaced] = verb[changed]
                emotions.motor.rows[t,replaced,3] = 0
                logp = logp.masked_fill(changed,0.)
        live[t, slots] = True
        for key, tensor in zip(data, (obs, raw, verb, logp, value)):
            data[key][t, slots] = tensor
        signal = mind.record(t, slots, obs, prior[:, 0], verb, raw) if mind is not None else None
        if signal is None:
            decisions, terminal = sim.step(verb, raw)
        else:
            decisions, terminal = sim.step(verb, raw, signal)
        reward, ended = align(ids, decisions, terminal)
        rewards[t, slots], done[t, slots] = reward, ended
        if hasattr(mind, "record_outcome"):
            mind.record_outcome(t, columns, decisions, terminal, bool(ended.all()))
        if emotions is not None:
            emotions.buffer["reward"][t, slots] = reward
        if not sim.legacy and len(terminal):
            totals += terminal.obs[0][:, width:width+6].sum(axis=0, dtype=np.float64)
        if state is not None and ended.any():
            state[torch.as_tensor(slots)[ended]] = 0
        if ended.all():
            break  # Unity can already be sending the next world's initial observations.
    else:
        slots = [columns[k] for k in decisions.agent_id.tolist()]
        if training:
            last = torch.from_numpy(decisions.obs[0][:, :width])
            bootstrap[slots] = policy.value(last) if state is None else policy.value(last, state[slots])
        if not sim.legacy:
            totals += decisions.obs[0][:, width:width+6].sum(axis=0, dtype=np.float64)
    if mind is not None:
        mind.finish(live, done)
    if not torch.isfinite(rewards).all() or not torch.isfinite(data["obs"]).all():
        raise FloatingPointError("Observation ou récompense non finie")
    if training:
        data["adv"], data["target"] = gae(rewards, data["value"], done, live, bootstrap, cfg.gamma, cfg.lam)
    if starts:
        batch = sequences({k: v[:t+1] for k, v in data.items()}, live[:t+1], starts, cfg.seq_len)
        obs = batch["obs"][batch["valid"]]
    else:
        batch = {key: tensor[live] for key, tensor in data.items()}
        obs = batch["obs"]
    critical = (obs[:, 0] < .15) | (obs[:, 1] < .15) | (obs[:, 2] < .25) | (obs[:, 3] < .1)
    metrics = dict(reward=rewards.sum().item() / n, survival=1 - done.sum().item() / n,
                   life=live.sum().item() / n, critical=critical.float().mean().item(),
                   water=obs[:, 1].mean().item(), energy=obs[:, 0].mean().item(),
                   sleep=obs[:, 13].mean().item(), transitions=len(obs))
    if not sim.legacy:
        meals, drinks, wasted, bouts, deep, asleep = totals.tolist()
        days = len(obs) / DAY
        metrics.update(meals=meals / days, drinks=drinks / days, waste=wasted / days,
                       bouts=bouts / days, duration=asleep / max(1, bouts), deep=deep / len(obs),
                       sleep=asleep / len(obs), debt=obs[:, 116].mean().item())
    if memory is not None:
        memory.clear()
        for i, person in enumerate(people):
            if not done[:, i].any():
                memory[person] = state[i].clone()
        keys = ("seeking", "alarm", "anger", "care", "separation", "play", "desire",
                "valence", "activation", "hostility", "openness")
        metrics.update(zip(keys, obs[:, 120:131].mean(0).tolist()))
        metrics.update(cohort=n, stress=obs[:, 6].mean().item())
        if getattr(cfg, "biography", False):
            # One observation per simulated second, stopping at each individual's death.
            personal = data["obs"][:, :, [121, 120, 122, 135, 127, 6]]
            averages = (personal * live.unsqueeze(-1)).sum(0) / live.sum(0).clamp_min(1)[:, None]
            metrics["personal"] = dict(zip(people, averages.tolist()))
    if emotions is not None:
        metrics.update(emotions.finish(done))
        if emotions.stable:
            metrics.update(thirst_critical=(obs[:,1] < .15).float().mean().item(),
                           hunger_critical=(obs[:,0] < .15).float().mean().item())
    if getattr(mind,"track_hydration",False):
        from hazards import drink_attempts
        metrics.update(drink_attempts(live,done,data["verb"],data["obs"][:,:,57]>.5))
    if memory is not None and getattr(cfg, "risk_trace", False) and not cfg.watch:
        # Passive diagnostics only, never appended to observations or used by the learner.
        from threat_learning import cues
        view = data["obs"]
        intensity = cues(view.flatten(0, 1))[1].reshape(shape)
        batch["risk_trace"] = dict(people=torch.tensor(people), live=live, done=done,
                                   verb=data["verb"], exposure=intensity,
                                   energy=view[:,:,0].clone(), water=view[:,:,1].clone(),
                                   health=view[:,:,2].clone(), fear=view[:,:,121].clone(),
                                   sleep=(view[:,:,13] > .5) | (view[:,:,113] > .5),
                                   pain=view[:,:,56].clone(), digestion=view[:,:,111].clone(),
                                   gather_allowed=view[:,:,89] > .5, busy=view[:,:,57] > .5,
                                   inventory=(view[:,:,10] + view[:,:,64]) > 0,
                                   fruit_distance=view[:,:,18:20].norm(dim=-1) * (14 * view[:,:,27]),
                                   water_seen=view[:,:,36] > .5, fruit_seen=view[:,:,37] > .5)
        if routes is not None:
            batch["risk_trace"]["routes"] = routes
        if recall is not None:
            batch["risk_trace"].update(recall=recall,stream=view[:,:,47:49].clone(),
                contact=view[:,:,55].clone(),doses=view[:,:,65].clone(),curiosity=view[:,:,29].clone(),
                patience=view[:,:,139].clone(),velocity=view[:,:,53:55].clone(),
                move=data["raw"].tanh()*(data["verb"]<2).unsqueeze(-1),
                cues=(view[:,:,39]>.5) | (view[:,:,41:43].square().sum(-1)>.1))
    return batch, metrics