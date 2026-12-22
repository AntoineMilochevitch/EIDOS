"""Exercise the Unity contract with a scripted, batched PyTorch controller."""
import argparse
import time
from pathlib import Path

import numpy as np
import torch
from mlagents_envs.base_env import ActionTuple
from mlagents_envs.environment import UnityEnvironment
from memory import NightMemory

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / "builds" / "Eidos" / "Eidos.exe"


@torch.inference_mode()
def decide(obs, device):
    x = torch.as_tensor(obs, device=device)
    energy, water, rest, food = x[:, 0], x[:, 1], x[:, 3], x[:, 10]
    drink, fruit, danger = x[:, 16:18], x[:, 18:20], x[:, 22:24]
    radius = x[:, 27] * 14
    move = torch.randn_like(drink)
    verb = torch.zeros(len(obs), dtype=torch.int32, device=device)

    def approach(target, condition, action):
        distance = target.norm(dim=1) * radius
        visible = condition & (distance > 0)
        close = visible & (distance < 1.45)
        move[visible] = target[visible]
        move[close] = 0
        verb[visible] = 0
        verb[close] = action

    approach(fruit, food < .5, 2)
    eat = (food > 0) & (energy < .72)
    verb[eat] = 3
    move[eat] = 0
    approach(drink, water < .75, 4)
    sleep = ((rest < .22) | ((x[:, 12] < .45) & (rest < .78)) |
             ((x[:, 13] > 0) & (rest < .96))) & (water > .15) & (energy > .15)
    move[sleep] = 0
    verb[sleep] = 5
    flee = danger.norm(dim=1) > 0
    move[flee] = -danger[flee]
    verb[flee] = 1
    direction = torch.nn.functional.normalize(move, dim=1)
    return ActionTuple(continuous=direction.cpu().numpy(), discrete=verb[:, None].cpu().numpy())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--population", type=int, default=100)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--worker", type=int, default=0)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--collect", action="store_true", help="Publier un lot par nuit achevée")
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    args = parser.parse_args()
    if not 1 <= args.population <= 500 or args.steps <= 0:
        parser.error("Population 1..500 et nombre de pas positif requis")
    if not PLAYER.exists():
        parser.error(f"Compiler le lecteur Unity dans {PLAYER}")
    torch.manual_seed(args.seed)
    torch.set_num_threads(1)
    logs = ROOT / "runs"
    logs.mkdir(exist_ok=True)
    memory = NightMemory(logs / f"replay-{time.time_ns()}") if args.collect else None
    env = UnityEnvironment(
        file_name=str(PLAYER), worker_id=args.worker, seed=args.seed, no_graphics=not args.show,
        additional_args=["--llapi", "--population", str(args.population), "--seed", str(args.seed),
                         "-logFile", str(logs / f"unity-{args.worker}.log")], timeout_wait=90)
    try:
        env.reset()
        name, = env.behavior_specs
        spec = env.behavior_specs[name]
        assert spec.action_spec.continuous_size == 2 and list(spec.action_spec.discrete_branches) == [11]
        assert [s.shape for s in spec.observation_specs] == [(36,)]
        transitions = deaths = 0
        dead_ids = set()
        decisions, _ = env.get_steps(name)
        assert len(decisions) == args.population, len(decisions)
        start = time.perf_counter()
        for _ in range(args.steps):
            ids = set(decisions.agent_id.tolist())
            assert not ids.intersection(dead_ids) and len(ids) == len(decisions)
            obs = decisions.obs[0]
            assert np.isfinite(obs).all() and np.isfinite(decisions.reward).all()
            action = decide(obs, args.device)
            env.set_actions(name, action)
            previous = decisions
            transitions += len(decisions)
            env.step()
            decisions, terminal = env.get_steps(name)
            if memory:
                memory.append(previous, action, decisions, terminal)
            assert np.isfinite(terminal.reward).all()
            dead_ids.update(terminal.agent_id.tolist())
            deaths += len(terminal)
        elapsed = time.perf_counter() - start
        print(f"{name} | {args.device} | {args.steps} pas | {transitions} transitions | "
              f"{deaths} morts | {elapsed:.2f} s | {transitions/elapsed:.0f} transitions/s")
        env.reset()
        after, _ = env.get_steps(name)
        if memory:
            print(f"{memory.cycle} nuits achevées | {memory.directory}")
        assert len(after) == args.population, "Population incomplète après reset"
    finally:
        env.close()


if __name__ == "__main__":
    main()
