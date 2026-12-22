"""Adaptateur LLAPI des lecteurs EidosPPO2 et EidosPPO1. Une décision par seconde simulée."""
from pathlib import Path

import numpy as np
import torch
from mlagents_envs.base_env import ActionTuple
from mlagents_envs.environment import UnityEnvironment
from mlagents_envs.side_channel.environment_parameters_channel import EnvironmentParametersChannel

from ppo import gae, WIDTH

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / "builds" / "Eidos" / "Eidos.exe"
DAY = 600


class Simulator:
    def __init__(self, cfg, directory, watch=False):
        self.channel = EnvironmentParametersChannel()
        self.learners = cfg.learners
        self.legacy = getattr(cfg, "legacy", False)
        player = ROOT / "builds/EidosV1/Eidos.exe" if self.legacy else PLAYER
        if not player.is_file():
            raise FileNotFoundError(f"Lecteur manquant {player}. Utiliser --init pour transférer les poids.")
        self.env = UnityEnvironment(
            file_name=str(player), worker_id=cfg.worker, seed=cfg.seed,
            side_channels=[self.channel], no_graphics=not (watch or cfg.show), timeout_wait=180,
            additional_args=["--llapi", "--ppo", "1", "--watch", str(int(watch)),
                             "--scenario", cfg.scenario, "--population", str(cfg.population),
                             "--learners", str(cfg.learners), "--seed", str(cfg.seed),
                             "-logFile", str(Path(directory) / f"unity-{cfg.worker}.log")])

    def reset(self, seed):
        self.channel.set_float_parameter("map_seed", float(seed))
        self.env.reset()
        self.name, = self.env.behavior_specs
        spec = self.env.behavior_specs[self.name]
        name, width = ("EidosPPO1?", 111) if self.legacy else ("EidosPPO2?", WIDTH + 6)
        if (not self.name.startswith(name) or spec.action_spec.continuous_size != 2 or
                list(spec.action_spec.discrete_branches) != [24] or
                [s.shape for s in spec.observation_specs] != [(width,)]):
            raise RuntimeError("Lecteur incompatible. Recompiler Unity avec le mode PPO correspondant.")
        decisions, _ = self.env.get_steps(self.name)
        if len(decisions) != self.learners:
            raise RuntimeError("Nombre de places contrôlées incorrect après reset")
        return decisions

    def step(self, verb, raw):
        move = raw.tanh() * (verb < 2)[:, None]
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


@torch.no_grad()
def collect(sim, policy, seed, steps, cfg, training=True):
    decisions = sim.reset(seed)
    n = len(decisions)
    columns = {int(k): i for i, k in enumerate(decisions.agent_id)}
    shape = (steps, n)
    live = torch.zeros(shape, dtype=torch.bool)
    done = torch.zeros_like(live)
    rewards = torch.zeros(shape)
    width = 111 if sim.legacy else WIDTH
    totals = np.zeros(6, dtype=np.float64)
    data = {"obs": torch.zeros(*shape, width), "raw": torch.zeros(*shape, 2),
            "verb": torch.zeros(shape, dtype=torch.long), "logp": torch.zeros(shape),
            "value": torch.zeros(shape)}
    bootstrap = torch.zeros(n)
    for t in range(steps):
        ids = decisions.agent_id.tolist()
        slots = [columns[k] for k in ids]
        obs = torch.from_numpy(decisions.obs[0][:, :width])
        verb, raw, logp, _, value = policy(obs)
        live[t, slots] = True
        for key, tensor in zip(data, (obs, raw, verb, logp, value)):
            data[key][t, slots] = tensor
        decisions, terminal = sim.step(verb, raw)
        reward, ended = align(ids, decisions, terminal)
        rewards[t, slots], done[t, slots] = reward, ended
        if not sim.legacy and len(terminal):
            totals += terminal.obs[0][:, width:].sum(axis=0)
        if ended.all():
            break  # Unity can already be sending the next world's initial observations.
    else:
        slots = [columns[k] for k in decisions.agent_id.tolist()]
        bootstrap[slots] = policy.value(torch.from_numpy(decisions.obs[0][:, :width]))
        if not sim.legacy:
            totals += decisions.obs[0][:, width:].sum(axis=0)
    if not torch.isfinite(rewards).all() or not torch.isfinite(data["obs"]).all():
        raise FloatingPointError("Observation ou récompense non finie")
    if training:
        data["adv"], data["target"] = gae(rewards, data["value"], done, live, bootstrap, cfg.gamma, cfg.lam)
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
    return batch, metrics