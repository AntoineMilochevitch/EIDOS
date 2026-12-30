"""Entraîner ou observer PPO dans EIDOS. Voir docs/PPO.md."""
import argparse
from copy import deepcopy
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import shutil
import time
import sys
import tempfile
import traceback

import torch

from ppo import make_policy, WIDTH, optimize
from rollout import DAY, ROOT, Simulator, collect

BASE = ROOT / "runs" / "ppo"
# Ordre sérialisé par l'énumération Scenario de Unity.
SCENARIOS = ["Normal", "Eden", "Drought", "Famine", "Hunt", "LongNight", "Scarcity", "Crowd"]


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="survie01")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true")
    mode.add_argument("--watch", action="store_true", help="Observer en temps réel, sans mise à jour")
    mode.add_argument("--test", action="store_true", help="Mesurer le checkpoint sur des cartes de test")
    parser.add_argument("--open", action="store_true", help="Ouvrir le tableau de bord dans le navigateur")
    mode.add_argument("--init", type=Path, help="Poids initiaux d'une autre expérience")
    parser.add_argument("--watch-seconds", type=int, help="Durée maximale de la visualisation en secondes simulées")
    parser.add_argument("--best", action="store_true", help="Utiliser le meilleur modèle pour --watch ou --test")
    parser.add_argument("--scenario", choices=SCENARIOS, default="Eden")
    parser.add_argument("--arch", choices=("mlp", "gru"), help="Architecture, MLP par défaut")
    parser.add_argument("--seq-len", type=int, default=128, help="Longueur des séquences GRU")
    parser.add_argument("--reset-memory", action="store_true", help="Test GRU avec mémoire effacée à chaque décision")
    parser.add_argument("--population", type=int)
    parser.add_argument("--learners", type=int, default=16)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--worker", type=int, default=2)
    parser.add_argument("--show", action="store_true", help="Afficher le lecteur accéléré")
    parser.add_argument("--updates", type=int, default=200, help="Objectif total, reprise comprise")
    parser.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=512)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--gamma", type=float, default=math.exp(-1 / 180))
    parser.add_argument("--lam", type=float, default=.97)
    parser.add_argument("--clip", type=float, default=.2)
    parser.add_argument("--entropy", type=float, default=.005)
    parser.add_argument("--target-kl", type=float, default=.015)
    parser.add_argument("--eval-every", type=int, default=10)
    parser.add_argument("--eval-maps", type=int, default=3)
    parser.add_argument("--train-days", type=int, default=2, help="Journées consécutives par carte avant optimisation")
    parser.add_argument("--eval-days", type=int, default=2)
    cfg = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", cfg.run):
        parser.error("Nom d'expérience invalide")
    if cfg.population is None:
        cfg.population = 100 if cfg.scenario == "Crowd" else 16
    if not 1 <= cfg.learners <= min(16, cfg.population) or cfg.population > 500:
        parser.error("1 à 16 places contrôlées dans une population de 1 à 500")
    if not (0 <= cfg.seed < 1000000 and 1 <= cfg.updates < 1000000 and 0 <= cfg.worker < 5000):
        parser.error("Graine, nombre de mises à jour ou worker invalide")
    if min(cfg.eval_every, cfg.eval_maps, cfg.train_days, cfg.eval_days, cfg.epochs, cfg.batch_size) < 1:
        parser.error("Fréquences, durées et tailles doivent être positives")
    if not (0 < cfg.gamma <= 1 and 0 <= cfg.lam <= 1 and 0 < cfg.clip < 1 and
            0 < cfg.lr < 1 and 0 <= cfg.entropy < 1 and 0 < cfg.target_kl < 1):
        parser.error("Hyperparamètre invalide")
    if cfg.watch_seconds is not None and (not cfg.watch or cfg.watch_seconds < 1):
        parser.error("--watch-seconds attend une durée positive avec --watch")
    if cfg.best and not (cfg.watch or cfg.test):
        parser.error("--best accompagne --watch ou --test")
    if cfg.reset_memory and not cfg.test:
        parser.error("--reset-memory s'utilise avec --test")
    return cfg


def atomic(path, write):
    # Windows may temporarily deny replacement while a browser or a watcher reads the file.
    fd, filename = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    os.close(fd)
    tmp = Path(filename)
    try:
        write(tmp)
        for attempt in range(7):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 6:
                    raise
                time.sleep(.015 * 2**attempt)
    finally:
        tmp.unlink(missing_ok=True)


def dashboard(folder, cfg, history, status):
    payload = dict(arch=getattr(cfg, "arch", "mlp"), seq_len=getattr(cfg, "seq_len", None), run=cfg.run, scenario=cfg.scenario, learners=cfg.learners, population=cfg.population,
                   device=cfg.device, goal=cfg.updates, train_days=cfg.train_days, eval_days=cfg.eval_days, maps=cfg.eval_maps,
                   status=status, updated=datetime.now().isoformat(timespec="seconds"), history=history)
    if getattr(cfg, "persistent", False):
        payload.update(emotion_policy=getattr(cfg, "emotion_policy", None), persistent=True, affect=cfg.affect, learning=cfg.learn, biography=getattr(cfg, "biography", False),
                       predictive=getattr(cfg, "predictive", False), shadow=getattr(cfg, "shadow", False),
                       adapt_lewm=getattr(cfg, "adapt_lewm", False))
    data = json.dumps(payload, allow_nan=False, separators=(",", ":"))
    for name, content in (("metrics.json", data), ("metrics.js", "render(" + data + ")")):
        try:
            atomic(folder / name, lambda p: p.write_text(content, encoding="utf-8"))
        except OSError as exc:
            print(f"Tableau de bord {name} indisponible, nouvel essai au prochain relevé. {exc}", file=sys.stderr)


def evaluate(sim, actor, cfg, first=9000000):
    # Fixed map seeds and sampling streams. Evaluation never changes the training RNG.
    metrics = []
    with torch.random.fork_rng(devices=[]):
        for i in range(cfg.eval_maps):
            torch.random.default_generator.manual_seed(first + i)
            _, row = collect(sim, actor, first + i, DAY * cfg.eval_days, cfg, False)
            metrics.append(row)
    return {key: sum(m[key] for m in metrics) / len(metrics) for key in metrics[0]}


def save(folder, model, optimizer, cfg, history, best):
    state = dict(version=1 if cfg.legacy else (3 if cfg.arch == "gru" else 2), config={**vars(cfg), "init": str(cfg.init) if cfg.init else None},
                 model=model.state_dict(), optimizer=optimizer.state_dict(), history=history, best=best,
                 rng=torch.get_rng_state(),
                 cuda_rng=torch.cuda.get_rng_state() if cfg.device == "cuda" else None)
    atomic(folder / "last.pt", lambda p: torch.save(state, p))


def run(cfg):
    folder = BASE / cfg.run
    checkpoint = folder / ("best.pt" if cfg.best else "last.pt")
    saved = None
    source_arch = "mlp"
    if cfg.resume or cfg.watch or cfg.test or cfg.init:
        if not (cfg.init or checkpoint).is_file():
            raise SystemExit(f"Checkpoint introuvable dans {cfg.init or checkpoint}")
        saved = torch.load(cfg.init or checkpoint, map_location="cpu", weights_only=True)
        if saved["version"] not in (1, 2, 3):
            raise ValueError("Format de checkpoint incompatible")
        source_arch = "gru" if saved["version"] == 3 else "mlp"
        if cfg.arch and cfg.arch != source_arch and not (cfg.init and cfg.arch == "gru"):
            raise SystemExit("Architecture incompatible. Pour ajouter la GRU, choisir un nouveau --run avec --init.")
    cfg.arch = cfg.arch or source_arch
    if cfg.reset_memory and cfg.arch != "gru":
        raise SystemExit("--reset-memory requiert un modèle GRU")
    if cfg.resume or cfg.watch or cfg.test:
        for k, v in saved["config"].items():
            if k == "reset_memory" or (cfg.test and k in ("eval_maps", "eval_days")):
                continue
            if k not in ("updates", "worker", "device", "show", "watch", "resume", "init", "best", "open", "test", "watch_seconds"):
                setattr(cfg, k, v)
    if cfg.arch == "gru" and not 1 <= cfg.seq_len <= cfg.batch_size:
        raise SystemExit("--seq-len doit être compris entre 1 et --batch-size")
    cfg.legacy = bool(saved and saved["version"] == 1 and not cfg.init)
    if cfg.legacy:
        cfg.train_days = 1
        print("Ancien monde EidosPPO1. Pour migrer dans le nouveau monde, utiliser un autre nom et --init.")
    if cfg.device == "auto":
        cfg.device = "cuda" if torch.cuda.is_available() and not (cfg.watch or cfg.test) else "cpu"
    if cfg.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA indisponible. Utiliser --device cpu")
    torch.set_num_threads(1)
    torch.manual_seed(cfg.seed)
    weights = None
    if saved:
        weights = saved["model"]
        if cfg.init and saved["version"] == 1:
            for name in ("actor.0.weight", "critic.0.0.weight"):
                weights[name] = torch.nn.functional.pad(weights[name], (0, WIDTH - 111))
    actor = make_policy(cfg.arch, cfg.legacy, weights)
    if cfg.test:
        sim = Simulator(cfg, folder)
        try:
            stats = evaluate(sim, actor, cfg, first=11000000)
            output = dict(checkpoint=checkpoint.name, arch=cfg.arch, reset_memory=cfg.reset_memory,
                          update=saved["update"] if cfg.best else saved["history"][-1]["update"],
                          scenario=cfg.scenario, days=cfg.eval_days,
                          maps=cfg.eval_maps, first_seed=11000000, metrics=stats)
            print(json.dumps(output, indent=2))
            atomic(folder / ("test-reset.json" if cfg.reset_memory else "test.json"), lambda p: p.write_text(json.dumps(output, indent=2), encoding="utf-8"))
        finally:
            sim.close()
        return
    if cfg.watch:
        torch.random.default_generator.manual_seed(9000000)
        sim = Simulator(cfg, folder, watch=True)
        try:
            print(collect(sim, actor, 9000000, cfg.watch_seconds or DAY * cfg.eval_days, cfg, False)[1])
        except KeyboardInterrupt:
            print("Observation interrompue.")
        finally:
            sim.close()
        return
    model = deepcopy(actor).to(cfg.device).train()
    optimizer = torch.optim.Adam(model.parameters(), lr=cfg.lr, eps=1e-5)
    history, best = [], None
    if cfg.resume:
        history, best = saved["history"], saved["best"]
        optimizer.load_state_dict(saved["optimizer"])
        torch.set_rng_state(saved["rng"])
        if cfg.device == "cuda" and saved["cuda_rng"] is not None:
            torch.cuda.set_rng_state(saved["cuda_rng"])
        if history[-1]["update"] >= cfg.updates:
            raise SystemExit("Objectif déjà atteint. Augmenter --updates.")
    elif folder.exists():
        raise SystemExit("Dossier existant. Choisir un autre --run ou utiliser --resume.")
    else:
        folder.mkdir(parents=True)
    shutil.copyfile(Path(__file__).with_name("dashboard.html"), folder / "dashboard.html")
    print(f"Dashboard   {(folder / 'dashboard.html').as_uri()}\nOptimisation {cfg.device} | {cfg.scenario} | {cfg.arch.upper()}", flush=True)
    dashboard(folder, cfg, history, "Démarrage")
    if cfg.open:
        import webbrowser
        webbrowser.open((folder / "dashboard.html").as_uri())
    sim = None

    def record(row):
        nonlocal best
        ev = row.get("eval")
        if ev:
            score = (ev["survival"], ev["life"], -ev["critical"])
            if best is None or score > best:
                best = score
                state = dict(version=1 if cfg.legacy else (3 if cfg.arch == "gru" else 2), config={**vars(cfg), "init": None}, model=model.state_dict(),
                             update=row["update"], evaluation=ev)
                atomic(folder / "best.pt", lambda p: torch.save(state, p))
            print(f"Évaluation {row['update']} | survie J{cfg.eval_days} {ev['survival']:.1%} | "
                  f"temps critique {ev['critical']:.1%} | retour {ev['reward']:.3f}", flush=True)
        history.append(row)
        save(folder, model, optimizer, cfg, history, best)
        dashboard(folder, cfg, history, "En cours")

    status = "Erreur"
    try:
        sim = Simulator(cfg, folder)
        if not history:
            dashboard(folder, cfg, history, "Évaluation initiale")
            record(dict(update=0, total=0, eval=evaluate(sim, actor, cfg)))
        for update in range(history[-1]["update"] + 1, cfg.updates + 1):
            start = time.perf_counter()
            seed = cfg.seed + update - 1
            dashboard(folder, cfg, history, f"Collecte · {update}")
            # Only update at a complete day boundary. Extinction alone never triggers an update.
            chunks, stats = [], []
            for attempt in range(8):
                map_seed = seed if not attempt else 2000000 + (seed * 7 + attempt) % 6000000
                batch, metrics = collect(sim, actor, map_seed, DAY * cfg.train_days, cfg)
                chunks.append(batch)
                stats.append(metrics)
                if metrics["survival"] > 0:
                    break
            else:
                raise RuntimeError("Huit extinctions avant la fin du lot. Essayer Eden ou --train-days 1.")
            batch = {key: torch.cat([b[key] for b in chunks]) for key in chunks[0]}
            count = sum(row["transitions"] for row in stats)
            train = {k: sum(row[k] for row in stats) / len(stats) for k in metrics}
            train["transitions"] = count
            dashboard(folder, cfg, history, f"Optimisation · {update}")
            losses = optimize(model, optimizer, batch, cfg)
            actor.load_state_dict(model.state_dict())
            elapsed = time.perf_counter() - start
            row = dict(update=update, seed=seed, worlds=len(stats), total=history[-1]["total"] + count,
                       train=train, ppo=losses, seconds=elapsed, speed=count / elapsed)
            print(f"{update}/{cfg.updates} | retour {train['reward']:.3f} | survie J{cfg.train_days} {train['survival']:.1%} | "
                  f"critique {train['critical']:.1%} | KL {losses['kl']:.4f} | {count/elapsed:.0f} décisions/s", flush=True)
            if update % cfg.eval_every == 0 or update == cfg.updates:
                dashboard(folder, cfg, history, f"Évaluation · {update}")
                row["eval"] = evaluate(sim, actor, cfg)
            record(row)
        status = "Terminé"
    except KeyboardInterrupt:
        status = "Interrompu"
        print("Arrêt demandé. Dernier checkpoint complet conservé.")
    except Exception:
        try:
            (folder / "error.log").write_text(traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        raise
    finally:
        try:
            dashboard(folder, cfg, history, status)
        finally:
            if sim is not None:
                sim.close()


if __name__ == "__main__":
    run(arguments())