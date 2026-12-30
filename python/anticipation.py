"""Lien causal entre prédiction latente, affect individuel et mémoire des attentes."""
from copy import deepcopy

import torch

from experience import Trace
from sleep_memory import SleepMemory, predictive_guard
from lewm import HORIZON, NAMES, TARGETS, LeWM, scores, windows, train_epoch, evaluate
from warnings_lewm import AlarmHead, counts


class Anticipation(Trace):
    def __init__(self, source, shadow=False, adapt=False, stable=False):
        if source["format"] != "EidosLeWM1":
            raise ValueError("Format prédictif inconnu")
        self.navigation = None
        if "navigation" in source:
            from autonomy import Navigation
            self.navigation = Navigation(source["navigation"])
        self.shadow = shadow
        self.adapt = adapt
        self.sleep = SleepMemory(source.get("sleep")) if stable and adapt else None
        self.deep = source.get("deep", {})
        self.replay = source.get("replay", {})
        self.attempts = source.get("attempts", 0)
        # The predictor has a separate RNG, so observing it cannot perturb policy sampling.
        with torch.random.fork_rng(devices=[]):
            self.net = LeWM().eval()
            self.warning = source.get("warning")
            if self.warning:
                self.head = AlarmHead().eval()
                self.head.load_state_dict(self.warning["model"])
        self.net.load_state_dict(source["model"])
        self.imagination = None
        self.food_source = None
        self.external_hazards = None
        self.track_hydration = False
        self.coping = None
        self.execute_plan = source.get("execute_plan",False)
        if source.get("food") is not None:
            self.attach_food(source["food"])
        if self.execute_plan and (not self.imagination or not hasattr(self.imagination,"planner")):
            raise ValueError("Planificateur actif manquant")
        if "coping" in source:
            self.enable_coping(source["coping"],source.get("follow_through",False))
        self.validation = source["validation"]
        self.pending = source.get("pending", {})

    def attach_food(self, source):
        from imagination import Shadow
        from food_model import restore
        if source.get("format") in ("EidosSequence1","EidosSequence2"):
            from sequence_planner import SequenceShadow
            self.imagination = SequenceShadow(self.net,source)
        else:
            self.imagination = Shadow(restore(self.net, source))
        self.food_source = source
        self.track_hydration = source.get("format")=="EidosSequence2"

    def enable_coping(self,state=None,follow_through=False):
        if not self.track_hydration:
            raise ValueError("La régulation émotionnelle nécessite un planificateur 9.3")
        from coping import Coping
        self.coping = Coping(state)
        self.imagination.planner.coping = self.coping
        self.imagination.planner.follow_through = follow_through

    def save(self):
        result = dict(format="EidosLeWM1", model=self.net.state_dict(), validation=self.validation,
                    pending=self.pending, warning=self.warning,
                      replay=self.replay, attempts=self.attempts)
        if self.navigation is not None:
            result["navigation"] = self.navigation.people
        if self.imagination:
            result["food"] = self.food_source
            if self.execute_plan:
                result["execute_plan"] = True
        if self.coping is not None:
            result["coping"] = self.coping.people
            result["follow_through"] = self.imagination.planner.follow_through
        if self.sleep:
            result.update(sleep=self.sleep.people, deep=self.deep)
        return result

    def begin(self, steps, people):
        super().begin(steps, people)
        self.people = people
        if self.navigation is not None:
            self.navigation.begin(people)
        if self.coping is not None:
            self.coping.begin(people)
        if self.imagination:
            self.imagination.reset(steps, len(people))
        self.start = [0] * len(people)
        self.trials = self.accepted = 0
        if self.sleep:
            self.sleep.reset_metrics()
        self.alerts = torch.zeros(steps, len(people), dtype=torch.bool)
        self.predicted = torch.zeros(steps, len(people), len(TARGETS))
        self.signals = torch.zeros(steps, len(people), 4)
        self.queue = torch.full((steps+HORIZON, len(people)), float("nan"))
        for i, person in enumerate(people):
            if person in self.pending:
                self.queue[:HORIZON, i] = self.pending[person]

    def evidence(self, name, change):
        # Suppress small changes and unreliable channels. No test-set calibration.
        row = self.validation["targets"][name]
        skill = row["skill"] or 0
        if skill < .10:
            return torch.zeros_like(change)
        excess = (change.abs() - row["mae"]).clamp_min(0)
        return change.sign() * excess * min(1., skill / .35)

    @torch.no_grad()
    def record(self, t, slots, obs, hidden, verb, raw):
        super().record(t, slots, obs, hidden, verb, raw)
        if self.imagination and not self.execute_plan:
            self.imagination.observe(self.net,obs,hidden,verb,raw,t,slots)
        if self.coping is not None:
            self.coping.record(slots,obs,verb)
        if self.adapt:
            # At the onset of deep sleep only, while this person is still alive.
            for j in (obs[:, 115] > .5).nonzero().flatten().tolist():
                i = slots[j]
                previous = self.obs[t-1, i, 115] >= .5 if t else self.deep.get(self.people[i], False)
                if not previous:
                    self.consolidate(t, i)
        x = torch.cat((obs, hidden), -1)
        delta = self.net(x, self.action[t, slots])
        self.predicted[t, slots] = delta

        def expected(name):
            return self.evidence(name, delta[:, NAMES.index(name)])

        # Anticipated harm can matter even before alarm itself has risen.
        harm = torch.maximum(expected("pain"), -expected("health"))
        fear = torch.maximum(expected("alarm"), harm).clamp_min(0)
        hazards = self.imagination.planner.hazards if self.execute_plan else self.external_hazards
        if hazards is not None:
            # Feed the forecast for the actual gesture into Unity's affective circuit.
            p,sd = hazards.predict(self.net,x,self.action[t,slots])
            credible = (p[:,1]-sd[:,1]-.12).clamp_min(0)
            fear = torch.maximum(fear,credible*(.5+.5*obs[:,28]))
        if self.warning:
            features = self.head.features(self.net, x, self.action[t, slots])
            alert = (obs[:, 121] < .10) & (self.head(features) >= self.warning["threshold"])
            self.alerts[t, slots] = alert
            # Diagnostic only. False alarms must not cause the response being measured.
        tone = expected("valence")
        care = expected("care").clamp_min(0)
        # Compare the forecast made five decisions earlier to the affect observed now.
        now = obs[:, TARGETS["valence"]]
        self.queue[t+HORIZON, slots] = now + delta[:, NAMES.index("valence")]
        error = self.evidence("valence", (now - self.queue[t, slots]).nan_to_num())
        signals = torch.stack((fear, tone, care, error), -1).clamp(-1, 1)
        self.signals[t, slots] = signals
        return torch.zeros_like(signals) if self.shadow else signals

    def finish(self, live, done):
        super().finish(live, done)
        if self.navigation is not None:
            self.navigation.finish(done)
        if self.coping is not None:
            self.coping.finish(done)
        self.pending = {person: self.queue[-HORIZON:, i].clone()
                        for i, person in enumerate(self.people) if not done[:, i].any()}

        if self.adapt:
            if self.sleep:
                self.sleep.prune(self.pending)
                self.deep = {p:bool(self.obs[-1,i,115] >= .5) for i,p in enumerate(self.people) if p in self.pending}
            self.replay = {p: self.history(len(live), i) for i, p in enumerate(self.people)
                           if p in self.pending}

    def history(self, t, i):
        # Contiguous history of one survivor. Keep at most one simulated day.
        previous = self.replay.get(self.people[i])
        result = {}
        for key in ("obs", "hidden", "action"):
            part = getattr(self, key)[self.start[i]:t, i:i+1]
            if previous is not None:
                part = torch.cat((previous[key], part))
            result[key] = part[-600:].clone()
        return result

    def metrics(self):
        signal = self.signals[self.live]
        out = dict(apprehension=signal[:, 0].mean().item(), anticipation=signal[:, 1].mean().item(),
                   concern=signal[:, 2].mean().item(), mismatch=signal[:, 3].abs().mean().item())
        if self.navigation is not None:
            out.update(self.navigation.metrics())
        if self.imagination:
            out.update(self.imagination.metrics(self.obs,self.live,self.done))
            if hasattr(self.imagination,"planner"):
                out["plan_active"] = self.execute_plan
        if self.adapt:
            out.update(consolidations=self.trials, adapted=self.accepted)
        if self.sleep:
            out.update(self.sleep.metrics("world"))
        eligible = self.live[HORIZON:]
        out["forecasts"] = int(eligible.sum())
        if out["forecasts"]:
            target = self.obs[:, :, list(TARGETS.values())]
            delta = (target[HORIZON:]-target[:-HORIZON])[eligible]
            stats = scores(self.predicted[:-HORIZON][eligible], delta)
            if self.warning:
                calm = self.obs[:-HORIZON, :, 121][eligible] < .10
                truth = delta[calm, NAMES.index("alarm")] >= .15
                alerts = self.alerts[:-HORIZON][eligible][calm]
                row = counts(alerts, truth)
                out.update(alerts=row["alerts"], rises=row["rises"], hits=row["hits"],
                           precision=row["precision"] if row["alerts"] else None,
                           recall=row["recall"] if row["rises"] else None)
            for name in ("alarm", "valence", "care", "stress", "anger", "seeking"):
                out["skill_"+name] = stats[name]["skill"]
                out["mae_"+name] = stats[name]["mae"]
        return out

    @torch.enable_grad()
    def consolidate(self, t, i):
        trace = self.history(t, i)
        length = len(trace["obs"])
        if length < 100:
            return
        trace["live"] = torch.ones(length, 1, dtype=torch.bool)
        trace["done"] = torch.zeros_like(trace["live"])
        # Split chronologically, leaving a gap between the last train and first validation target.
        awake = (trace["obs"][:, 0, 13] < .5).nonzero().flatten()
        if len(awake) < 100:
            return
        split = int(awake[3*len(awake)//4])
        train = windows({k: v[:split] for k, v in trace.items()}, awake=True)
        val = windows({k: v[split:] for k, v in trace.items()}, awake=True)
        if len(train[0]) < 64 or len(val[0]) < 16:
            return
        self.start[i] = t
        self.replay.pop(self.people[i], None)
        self.trials += 1
        self.attempts += 1
        if self.sleep:
            person = self.people[i]
            with torch.no_grad():
                x, actions, delta = train
                error = (self.net(x[:,0], actions[:,0]) - delta) / self.net.magnitude
                priority = (error.abs().mean(-1) + delta[:,7:].abs().amax(-1)
                            + x[:,0,[121,122,124]].amax(-1) + delta[:,1].abs())
                mixed, anchor = self.sleep.prepare(person, dict(x=x, actions=actions, delta=delta),
                    dict(x=val[0], actions=val[1], delta=val[2]), priority.clamp_max(5))
                train = mixed["x"], mixed["actions"], mixed["delta"]
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(710000+self.attempts)
            candidate = deepcopy(self.net)
            # Keep the coordinate system of the calibrated alarm detector fixed.
            candidate.encoder.requires_grad_(False)
            candidate.dynamics.requires_grad_(False)
            optimizer = torch.optim.AdamW(candidate.readout.parameters(), lr=5e-5)
            train_epoch(candidate, optimizer, train, batch=256)
            before, after = evaluate(self.net, val), evaluate(candidate, val)
            def affect_error(report):
                return sum(report["targets"][name]["mse"] / float(self.net.magnitude[j])**2
                           for j, name in enumerate(NAMES) if j >= 7)
            if self.sleep and not predictive_guard(self.sleep, person, self.net, candidate, anchor):
                return
            if after["score"] < before["score"] and affect_error(after) < affect_error(before):
                self.net = candidate
                self.accepted += 1