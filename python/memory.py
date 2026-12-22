"""Keep real transitions by life ID. Only a night boundary publishes a replay batch."""
from pathlib import Path

import numpy as np


class NightMemory:
    def __init__(self, directory: Path):
        self.directory = directory
        directory.mkdir(parents=True, exist_ok=False)
        self.chunks = []
        self.eligible = set()
        self.cycle = 0
        self.tick = 0
        self.world = 0

    def append(self, previous, action, current, terminal):
        # IDs can be reordered, removed or entirely replaced on extinction.
        lookup = {int(key): i for i, key in enumerate(previous.agent_id)}
        extinct = bool(lookup) and len(terminal) > 0 and set(lookup) == set(terminal.agent_id.tolist())
        for batch, ended in ((current, False), (terminal, True)):
            if extinct and not ended:
                continue
            if not len(batch):
                continue
            pairs = [(lookup[int(k)], j) for j, k in enumerate(batch.agent_id) if int(k) in lookup]
            if not pairs:
                continue
            a, b = map(np.asarray, zip(*pairs))
            ids = batch.agent_id[b].astype(np.int64) + (self.world << 32)
            self.eligible.update(ids[(batch.obs[0][b, 14] > .5) | ended].tolist())
            self.chunks.append(dict(life=ids, obs=previous.obs[0][a], move=action.continuous[a],
                                    verb=action.discrete[a, 0], reward=batch.reward[b],
                                    next_obs=batch.obs[0][b], done=np.full(len(a), ended)))
        if extinct:
            self.world += 1
            self.tick = 0
            return
        if not len(current):
            return
        # A world reset at extinction does not count as a night of sleep.
        same_world = any(int(k) in lookup for k in current.agent_id)
        self.tick = self.tick + 1 if same_world else 0
        if self.tick and self.tick % 6000 == 0:
            self.publish()

    def publish(self):
        self.cycle += 1
        if self.chunks and self.eligible:
            data = {k: np.concatenate([c[k] for c in self.chunks]) for k in self.chunks[0]}
            keep = np.isin(data["life"], list(self.eligible))
            np.savez(self.directory / f"night-{self.cycle:04}.npz",
                     **{k: v[keep] for k, v in data.items()})
        self.chunks.clear()
        self.eligible.clear()