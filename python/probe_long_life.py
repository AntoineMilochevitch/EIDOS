"""Audit des essais appariés, du retour aux ressources et des profils persistants."""
import argparse
import json
from pathlib import Path
from collections import defaultdict

import numpy as np
import torch

from probe_stability import compare, history, load, overview, ROOT
from rollout import DAY

WINDOW = 60


def trajectories(folder, saved):
    """Aligner par identité à travers les jours, jamais par position dans un lot."""
    chunks = defaultdict(list)
    dead = set()
    for day, row in enumerate(saved["history"], 1):
        trace = load(folder / f"risk-{day:04d}.pt")
        people = trace.pop("people").tolist()
        mask = trace.pop("live")
        if (len(people) != len(set(people)) or set(people) & dead or
                int(mask.sum()) != row["train"]["transitions"] or
                set(people) != {p["id"] for p in row["profiles"]}):
            raise ValueError(f"{folder} • incohérence des vies à J{day}")
        for i, person in enumerate(people):
            count = int(mask[:, i].sum())
            if not count or not mask[:count, i].all() or len(chunks[person]) != day-1:
                raise ValueError("Trou dans les observations")
            chunk = {k:v[:count,i].numpy() for k,v in trace.items()}
            if chunk["done"][:-1].any() or (count < DAY and not chunk["done"][-1]):
                raise ValueError("Frontière de vie incorrecte")
            if chunk["done"][-1]:
                dead.add(person)
            chunks[person].append(chunk)
    world = json.loads(saved["world"])
    if dead != {p["id"] for p in world["people"] if not p["alive"]}:
        raise ValueError("Décès incompatibles avec les traces")
    return {p:{k:np.concatenate([row[k] for row in days]) for k in days[0]} for p,days in chunks.items()}


def starts(threat, sleep):
    """Un nouveau signal après 30 s sans indice, sans chevauchement des fenêtres."""
    times = np.flatnonzero(threat)
    if not len(times):
        return []
    fresh = times[np.diff(times, prepend=-31) > 30]
    result = []
    for t in fresh:
        if not sleep[t] and (not result or t-result[-1] > WINDOW):
            result.append(int(t))
    return result


def events(lives, horizon, rules):
    result = {}
    episodes = 0
    run = 0
    for resource, limit, seen in [("food",rules["energyComfort"],"fruit_seen"),
                                  ("water",rules["waterComfort"],"water_seen")]:
        n = served = deaths = matched = restored = comparison = 0
        for trace in lives.values():
            # A meal adds to digestion before energy increases. Digestion alone is not a meal.
            reserve = trace["energy"] + trace["digestion"] if resource == "food" else trace["water"]
            threat = trace["exposure"] > 0
            sleep = trace["sleep"]
            t = np.arange(len(reserve))
            # Exclude right-censored windows at the administrative endpoint, not deaths.
            eligible = (~sleep) & (reserve < limit) & (t + WINDOW < horizon)
            recent = np.cumsum(threat)
            recent[31:] -= recent[:-31].copy()
            pool = np.flatnonzero(eligible & (recent == 0))
            increments = np.flatnonzero(np.diff(reserve) > .05) + 1

            def replenished(i):
                return int(np.any((increments > i) & (increments <= i + WINDOW)))

            for i in starts(threat, sleep):
                if resource == "food":
                    episodes += 1
                    run += int(trace["verb"][i] == 1)
                if not eligible[i]:
                    continue
                n += 1
                observed = replenished(i)
                served += observed
                deaths += int(trace["done"][i:i+WINDOW].any() and not observed)
                # Same individual, same initial visibility, close reserves and time of day.
                # A later threat in the comparator remains possible.
                delta = abs(reserve[pool] - reserve[i])
                clock = abs(pool % DAY - i % DAY)
                clock = np.minimum(clock, DAY-clock)
                valid = np.flatnonzero((abs(pool-i) > WINDOW) & (delta <= .08) & (clock <= 60)
                                       & (trace[seen][pool] == trace[seen][i]))
                if len(valid):
                    j = pool[valid[np.argmin(delta[valid]/.08 + clock[valid]/60)]]
                    matched += 1
                    restored += observed
                    comparison += replenished(j)
                    pool = pool[abs(pool-j) > WINDOW]
        result[resource] = dict(low=n, restored=served, died_without_recovery=deaths,
                                matched=matched, exposed=restored, quiet=comparison)
    return dict(episodes=episodes, run_at_onset=run, **result)


def hunger_cases(lives, world):
    """Les actions sont des demandes, sans garantie de réalisation dans Unity."""
    cases = []
    for p in world["people"]:
        if p["death"] != 2:
            continue
        trace = lives[p["id"]]
        verb = trace["verb"][-180:]
        seen = trace["fruit_seen"][-180:]
        row = dict(person=p["id"], day=(p["diedAt"]-1)//(10*DAY)+1,
                   exposure_last_day=int((trace["exposure"][-DAY:] > 0).sum()),
                   seconds=len(verb), fruit_seen=int(seen.sum()),
                   gather=int((verb == 2).sum()), eat=int((verb == 3).sum()))
        if "gather_allowed" in trace:
            visible = trace["fruit_distance"][-180:][seen]
            row.update(gather_allowed=int(trace["gather_allowed"][-180:].sum()),
                       within_reach=int((visible <= world["rules"]["reach"]).sum()),
                       closest_fruit=float(visible.min()) if visible.size else None,
                       eat_without_stock=int(((verb == 3) & ~trace["inventory"][-180:]).sum()))
        cases.append(row)
    return cases


def period(rows, start, end):
    selected = rows[start:end]
    if not selected:
        return None
    n = sum(r["transitions"] for r in selected)
    def change(key):
        return selected[-1][key] - (rows[start-1][key] if start else 0)
    return dict(seconds=n, living=selected[-1]["living"], bites=change("bites"),
                attacks=change("attack_deaths"), bites_per_1000=1000*change("bites")/n,
                **{k:sum(r["transitions"]*r[k] for r in selected)/n for k in
                   ("critical","stress","alarm","thirst_critical","hunger_critical","valence")})


def inspect(folder, maps, until):
    saved = load(folder / "state.pt")
    settings = saved["settings"]
    world = json.loads(saved["world"])
    if settings["learners"] != settings["population"] or not settings["biography"]:
        raise ValueError("Le groupe entier doit être suivi depuis la naissance")
    rows = [r["train"] for r in saved["history"]]
    if len(rows) > until or (len(rows) < until and world["living"]):
        raise ValueError(f"{folder} • essai incomplet ou cible incorrecte")
    lives = trajectories(folder, saved)
    diag = events(lives, until*DAY, world["rules"])
    for k in ("bites","bites_asleep","attack_deaths","thirst_deaths"):
        if any(b[k] < a[k] for a,b in zip(rows, rows[1:])):
            raise ValueError(f"Compteur décroissant {k}")
    if sum(p["bites"] for p in world["people"]) != rows[-1]["bites"]:
        raise ValueError("Comptage des morsures incohérent")
    days = len(rows)
    people = sorted(saved["memory"])
    all_counts = overview(saved)
    series = []
    for day, r in enumerate(rows,1):
        series.append(dict(day=day, **{k:r.get(k) for k in ("living","transitions","bites","attack_deaths",
                           "thirst_deaths","critical","alarm","mood","threat_direction","threat_run")}))
    probes = {}
    if len(people) >= 3 and days > 5:
        for earlier in (5,10,20,30):
            if earlier >= days:
                break
            early = load(folder / f"day{earlier}.pt")
            if earlier > 5:
                # The LeWM test does not need to be rerun for each intermediate age.
                early.pop("mind", None)
                late = {k:v for k,v in saved.items() if k != "mind"}
            else:
                late = saved
            report = compare(early, late, maps)
            probes[str(earlier)] = dict(self_similarity=report["self_similarity"],
                others_similarity=report["others_similarity"], matches=report["unique_matches"],
                disagreement_start=report["early"]["pair_disagreement"],
                disagreement_final=report["late"]["pair_disagreement"],
                similarity=report["similarity"])
            if earlier == 5 and "lewm" in report["late"]:
                all_counts["lewm"] = [report[k]["lewm"] for k in ("early","late")]
    original = folder.parent / f'{settings["emotion_policy"]}81{settings["scenario"]}{settings["seed"]}' / "day5.pt"
    same = None
    if original.is_file() and original.parent != folder and days >= 5:
        same = history(load(original)) == history(saved)[:5]
        if not same:
            raise ValueError(f"{folder} • trajectoire différente à J5")
    return dict(name=folder.name, settings=settings, repeated_day5=same,
                **all_counts, ids=people, series=series, profiles=probes, alerts=diag,
                hunger_cases=hunger_cases(lives, world),
                periods=dict(full=period(rows,0,days), first=period(rows,0,5), after=period(rows,5,days),
                             last=period(rows,30,40)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--maps", type=Path, default=ROOT / "runs/lewm/test_affects")
    parser.add_argument("--days", type=int, default=40)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.manual_seed(123)
    results = [inspect(f,args.maps,args.days) for f in args.folders]
    for r in results:
        print(r["name"], r["days"], r["population"], r["periods"]["full"]["bites"], r["alerts"]["episodes"])
    args.output.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
