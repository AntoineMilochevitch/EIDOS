"""Monde persistant EIDOS. Politique GRU gelée par défaut, expérience PPO avec --learn."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import tempfile
import time
import webbrowser

import torch

from ppo import LIFE_WIDTH, WIDTH, RecurrentPolicy, make_policy, optimize
from rollout import DAY, ROOT, Simulator, collect
from train import SCENARIOS, atomic, dashboard

BASE = ROOT / "runs" / "life"


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", action="store_true")
    mode.add_argument("--init", type=Path, help="Modèle PPO2 ou GRU")
    mode.add_argument("--lewm", type=Path, help="LeWM préentraîné et sa GRU de collecte")
    parser.add_argument("--emotion-policy", choices=("shared", "personal", "stable", "balanced", "adaptive"),
                        help="Adapter les préférences au sommeil profond. adaptive apprend aussi les déplacements face au danger")
    planner = parser.add_mutually_exclusive_group()
    planner.add_argument("--imagine-food", type=Path, help="Comparer les actions alimentaires en observation seule")
    planner.add_argument("--planner", type=Path, help="Planification émotionnelle à cinq étapes")
    parser.add_argument("--follow-through",action="store_true",help="Comparer le bénéfice de finir un geste au risque de rester exposé")
    parser.add_argument("--autonomy",action="store_true",help="9.7 · Souvenirs des ressources, exploration et fuite latérale")
    parser.add_argument("--water-search",action="store_true",help="Tester la recherche locale sous forte soif")
    parser.add_argument("--resilience-mode",choices=("both","memory","escape"),default="both",
                        help="Isoler la mémoire des lieux ou le nouvel ajustement de fuite")
    parser.add_argument("--resilience", action="store_true", help="9.6 · Réévaluer les lieux après des retours sans incident")
    parser.add_argument("--coping",action="store_true",help="9.4 · Apprendre à agir malgré la peur, avec un planificateur 9.3")
    parser.add_argument("--execute-plan", action="store_true", help="Exécuter le premier geste du plan et réévaluer ensuite")
    parser.add_argument("--shadow", action="store_true", help="Mesurer LeWM sans influencer le corps")
    parser.add_argument("--adapt-lewm", action="store_true", help="Tester une adaptation prédictive pendant le sommeil profond")
    mode.add_argument("--watch", action="store_true", help="Observer une journée depuis la sauvegarde, sans écrire")
    parser.add_argument("--days", type=int, default=30, help="Objectif total, reprise comprise")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scenario", choices=SCENARIOS, default="Normal")
    parser.add_argument("--population", type=int, default=100)
    parser.add_argument("--learners", type=int, default=16)
    parser.add_argument("--worker", type=int, default=26)
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="auto")
    parser.add_argument("--learn", action="store_true", help="Expérience PPO en fin de journée")
    parser.add_argument("--no-affect", action="store_false", dest="affect")
    parser.add_argument("--no-biography", action="store_false", dest="biography",
                        help="Témoin avec affects mais sans mémoire autobiographique ni évolution des traits")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--risk-trace", action="store_true",
                        help="Archiver les perceptions locales et décisions pour l’analyse après alerte")
    parser.add_argument("--open", action="store_true")
    cfg = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", cfg.run):
        parser.error("Nom de session invalide")
    if not 1 <= cfg.learners <= min(16, cfg.population) or cfg.population > 500:
        parser.error("Choisir 1 à 16 agents contrôlés et au maximum 500 habitants")
    if not (1 <= cfg.days <= 10000 and 0 <= cfg.seed < 1000000 and 0 <= cfg.worker < 5000):
        parser.error("Durée, graine ou worker invalide")
    if cfg.risk_trace and (cfg.learn or cfg.watch):
        parser.error("--risk-trace requiert une session persistante sans --learn ni --watch")
    if cfg.emotion_policy in ("stable", "balanced", "adaptive") and not cfg.biography:
        parser.error("La mémoire longue requiert la mémoire autobiographique")
    if cfg.emotion_policy and (cfg.learn or not cfg.affect or not (cfg.init or cfg.lewm)):
        parser.error("--emotion-policy requiert --lewm ou --init à la création, avec affects et sans --learn")
    if (cfg.resume or cfg.watch) and (cfg.learn or not cfg.affect or not cfg.biography):
        parser.error("La sauvegarde définit déjà les modes affectif et d'apprentissage")
    if cfg.autonomy and not (cfg.water_search and cfg.resilience_mode=="both"):
        parser.error("--autonomy nécessite --water-search et le mode de résilience complet")
    if cfg.water_search and not cfg.resilience:
        parser.error("--water-search nécessite --resilience")
    if cfg.resilience_mode!="both" and not cfg.resilience:
        parser.error("--resilience-mode accompagne --resilience à la création")
    if cfg.resilience and not (cfg.coping and cfg.execute_plan and cfg.biography):
        parser.error("--resilience nécessite --coping --execute-plan et la biographie")
    if cfg.follow_through and not cfg.coping:
        parser.error("--follow-through nécessite --coping")
    if cfg.coping and not cfg.planner:
        parser.error("--coping accompagne --planner à la création de la session")
    if cfg.planner and (not cfg.lewm or cfg.learn):
        parser.error("--planner requiert --lewm et une GRU gelée")
    if cfg.execute_plan and (not cfg.planner or cfg.shadow or cfg.emotion_policy!="adaptive"):
        parser.error("--execute-plan requiert --planner avec --emotion-policy adaptive, sans --shadow")
    if cfg.imagine_food and not cfg.lewm:
        parser.error("--imagine-food accompagne --lewm à la création. Le module est ensuite sauvegardé.")
    if (cfg.shadow or cfg.adapt_lewm) and not cfg.lewm:
        parser.error("--shadow et --adapt-lewm accompagnent --lewm à la création")
    if cfg.lewm and not cfg.affect:
        parser.error("LeWM requiert les affects actifs. Pour isoler la prédiction, utiliser --shadow.")
    cfg.biography = cfg.affect and cfg.biography
    cfg.predictive = cfg.lewm is not None
    cfg.persistent, cfg.arch, cfg.seq_len = True, "gru", 128
    cfg.train_days, cfg.eval_days, cfg.eval_maps, cfg.updates = 1, 1, 0, cfg.days
    cfg.batch_size, cfg.epochs, cfg.target_kl = 512, 4, .015
    cfg.gamma, cfg.lam, cfg.clip, cfg.entropy = .994459848, .97, .2, .005
    return cfg


def transfer(actor, source):
    if source["version"] not in (2, 3):
        raise ValueError("Le transfert suppose le monde de survie EidosPPO2")
    old = make_policy("gru", weights=source["model"]).state_dict()
    for k in ("actor.0.weight", "critic.0.0.weight"):
        old[k] = torch.nn.functional.pad(old[k], (0, LIFE_WIDTH - WIDTH))
    actor.load_state_dict(old)


def validate(snapshot, cfg, day, memory):
    world = json.loads(snapshot)
    people = world["people"]
    alive = [p["id"] for p in people if p["alive"]]
    if (world["seed"] != cfg.seed or world["profile"]["scenario"] != SCENARIOS.index(cfg.scenario)
            or len(people) != cfg.population or world["affective"] != cfg.affect
            or world.get("rules", {}).get("longMemory", False) != (getattr(cfg,"emotion_policy",None) in ("stable","balanced","adaptive"))
            or world.get("rules", {}).get("adaptiveMood", False) != (getattr(cfg,"emotion_policy",None) in ("balanced","adaptive"))
            or world.get("biographical", False) != getattr(cfg, "biography", False)
            or len({p["id"] for p in people}) != len(people)
            or world["living"] != len(alive) or not set(memory).issubset(alive[:cfg.learners])
            or not (day - 1) * DAY * 10 < world["tick"] <= day * DAY * 10
            or (alive and world["tick"] != day * DAY * 10)):
        raise ValueError("Instantané incohérent avec le jour ou les identités attendues")
    return world


def profiles(world, day, learners, personal):
    # Same living-at-dawn order as Simulation.Bind, including lives ending during this day.
    start = (day - 1) * DAY * 10
    cohort = [p for p in world["people"] if p["alive"] or p["diedAt"] > start][:learners]
    if set(personal) != {p["id"] for p in cohort}:
        raise ValueError("Le groupe observé ne correspond pas aux profils du matin")
    rows = []
    for p in cohort:
        story = p["story"]
        born = [p["fear"], p["curiosity"], 1 - p["impulsivity"], p["sociability"]]
        changes = [story[k] for k in ("vigilance", "exploration", "tolerance", "sociability")]
        current = [min(1., max(0., x + y)) for x, y in zip(born, changes)]
        recent = story["episodes"][-1] if story["episodes"] else None
        event = [recent[k] for k in ("kind", "tick", "other")] if recent else None
        rows.append(dict(id=p["id"], alive=p["alive"], base=born, traits=current, event=event,
                         memories=len(story["episodes"]), sleeps=story["consolidations"],
                         affects=personal[p["id"]]))
        if world.get("rules", {}).get("longMemory"):
            rows[-1]["mood"] = story["mood"]
    return rows


def run(cfg):
    folder = BASE / cfg.run
    checkpoint = folder / "state.pt"
    previous = None
    if cfg.resume or cfg.watch:
        previous = torch.load(checkpoint, map_location="cpu", weights_only=True)
        if previous["format"] != "EidosLife1":
            raise ValueError("Format de session inconnu")
        cfg.biography = False  # Older worlds keep their original emotional dynamics.
        for key, value in previous["settings"].items():
            setattr(cfg, key, value)
    elif folder.exists():
        raise SystemExit("Nom déjà utilisé. Choisir un autre nom ou ajouter --resume.")
    if cfg.resume and (folder / "risk-0001.pt").exists():
        cfg.risk_trace = True
    if getattr(cfg, "risk_trace", False) and (cfg.learn or not cfg.biography or cfg.population != cfg.learners):
        raise ValueError("Le diagnostic requiert la biographie et toute la population sous contrôle de la GRU gelée")
    if getattr(cfg, "risk_trace", False) and cfg.resume and not (folder / "risk-0001.pt").exists():
        raise ValueError("Activer --risk-trace dès la première journée")
    if cfg.device == "auto":
        cfg.device = "cuda" if cfg.learn and not cfg.watch and torch.cuda.is_available() else "cpu"
    torch.set_num_threads(1)
    torch.manual_seed(cfg.seed)
    actor = RecurrentPolicy(width=LIFE_WIDTH).eval()
    memory, history, snapshot = {}, [], None
    mind = None
    if cfg.predictive:
        from anticipation import Anticipation
        source = previous["mind"] if previous else torch.load(cfg.lewm, map_location="cpu", weights_only=True)
        mind = Anticipation(source, shadow=cfg.shadow, adapt=cfg.adapt_lewm,
                            stable=cfg.emotion_policy in ("stable", "balanced", "adaptive"))
        if cfg.autonomy and mind.navigation is None:
            if previous:
                raise ValueError("Mémoire de navigation absente du point de contrôle")
            from autonomy import Navigation
            mind.navigation = Navigation()
        if not previous:
            actor.load_state_dict(source["actor"])
            if getattr(cfg,"planner",None):
                planner = torch.load(cfg.planner,map_location="cpu",weights_only=True)
                if planner.get("format") not in ("EidosSequence1","EidosSequence2"):
                    raise ValueError("Fichier de planification incompatible")
                mind.attach_food(planner)
                mind.execute_plan = cfg.execute_plan
                if cfg.coping:
                    mind.enable_coping(follow_through=cfg.follow_through)
            if getattr(cfg,"imagine_food",None):
                mind.attach_food(torch.load(cfg.imagine_food, map_location="cpu", weights_only=True))
    if previous:
        actor.load_state_dict(previous["model"])
        memory, history, snapshot = previous["memory"], previous["history"], previous["world"]
        world = validate(snapshot, cfg, len(history), memory)
        if not world["living"]:
            raise SystemExit("Population éteinte. La session reste consultable dans le tableau de bord.")
        if not cfg.watch and len(history) >= cfg.days:
            raise SystemExit("Objectif atteint. Augmenter --days.")
    elif cfg.init:
        transfer(actor, torch.load(cfg.init, map_location="cpu", weights_only=True))
    emotions = None
    if cfg.emotion_policy:
        from emotional_policy import EmotionalPolicy
        emotions = EmotionalPolicy(cfg.emotion_policy, previous["emotions"] if previous else None)
    learning = cfg.learn and not cfg.watch
    if learning:
        model = deepcopy(actor).to(cfg.device).train()
        optimizer = torch.optim.Adam(model.parameters(), lr=.0001, eps=1e-5)
        if previous:
            optimizer.load_state_dict(previous["optimizer"])
    if previous:
        torch.set_rng_state(previous["rng"])
        if cfg.device == "cuda" and previous["cuda_rng"] is not None:
            torch.cuda.set_rng_state(previous["cuda_rng"])
    settings = {k: getattr(cfg, k) for k in ("population", "learners", "seed", "scenario", "affect", "learn",
                                                 "predictive", "shadow", "adapt_lewm", "biography", "emotion_policy", "resilience", "resilience_mode", "water_search", "autonomy")}
    if not cfg.watch:
        folder.mkdir(parents=True, exist_ok=cfg.resume)
        page = folder / "dashboard.html"
        shutil.copyfile(Path(__file__).with_name("dashboard.html"), page)
        dashboard(folder, cfg, history, "Démarrage")
        if cfg.open:
            webbrowser.open(page.as_uri())
        print(page.as_uri(), flush=True)
    status = "Erreur"
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        path = Path(temp)
        start, end = path / "start.json", path / "end.json"
        if snapshot is not None:
            start.write_bytes(snapshot)
        sim = None
        try:
            sim = Simulator(cfg, path, watch=cfg.watch)
            for day in range(len(history)+1, (len(history)+1 if cfg.watch else cfg.days)+1):
                begin = time.perf_counter()
                if not cfg.watch:
                    dashboard(folder, cfg, history, f"Jour {day} en cours")
                batch, metrics = collect(sim, actor, cfg.seed, DAY, cfg, training=learning, memory=memory, mind=mind,
                                         emotions=emotions)
                snapshot = end.read_bytes()
                world = validate(snapshot, cfg, day, memory)
                if cfg.watch:
                    return
                if mind is not None:
                    metrics.update(mind.metrics())
                if cfg.emotion_policy in ("stable", "balanced", "adaptive"):
                    alive = [p for p in world["people"] if p["alive"]]
                    metrics["mood"] = sum(p["story"]["mood"] for p in alive)/len(alive) if alive else None
                    if "bites" in world["people"][0]:
                        metrics["attack_deaths"] = sum(p["death"] == 3 for p in world["people"])
                        metrics["bites"] = sum(p["bites"] for p in world["people"])
                        metrics["bites_asleep"] = sum(p["bitesAsleep"] for p in world["people"])
                    metrics["thirst_deaths"] = sum(p["death"] == 1 for p in world["people"])
                losses = None
                if learning and world["living"]:
                    losses = optimize(model, optimizer, batch, cfg)
                    actor.load_state_dict(model.state_dict())
                count = metrics["transitions"]
                metrics.update(living=world["living"], fraction=world["living"]/cfg.population)
                row = dict(update=day, total=(history[-1]["total"] if history else 0)+count,
                           train=metrics, ppo=losses, speed=count/(time.perf_counter()-begin))
                if cfg.biography:
                    row["profiles"] = profiles(world, day, cfg.learners, metrics.pop("personal"))
                payload = dict(format="EidosLife1", settings=settings, world=snapshot, model=actor.state_dict(),
                               optimizer=optimizer.state_dict() if learning else None,
                               rng=torch.get_rng_state(), memory=memory, history=history+[row],
                               cuda_rng=torch.cuda.get_rng_state() if cfg.device=="cuda" else None)
                if mind is not None:
                    payload["mind"] = mind.save()
                if emotions is not None:
                    payload["emotions"] = emotions.save()
                if getattr(cfg, "risk_trace", False):
                    atomic(folder / f"risk-{day:04d}.pt", lambda dest: torch.save(batch["risk_trace"], dest))
                atomic(checkpoint, lambda dest: torch.save(payload, dest))
                if getattr(cfg, "risk_trace", False) and day % 10 == 0:
                    atomic(folder / f"day{day}.pt", lambda dest: shutil.copyfile(checkpoint, dest))
                if day == 5 and cfg.emotion_policy in ("stable", "balanced", "adaptive"):
                    atomic(folder / "day5.pt", lambda dest: shutil.copyfile(checkpoint, dest))
                history.append(row)
                print(f"J{day} | {world['living']}/{cfg.population} vivants | "
                      f"GRU {len(memory)}/{metrics['cohort']} | stress {metrics['stress']:.1%} | "
                      f"peur {metrics['alarm']:.1%} | critique {metrics['critical']:.1%}", flush=True)
                if not world["living"]:
                    status = "Extinction"
                    break
                end.replace(start)
            else:
                status = "Terminé"
        except KeyboardInterrupt:
            status = "Interrompu"
            print("Interruption. Seules les journées validées sont conservées.")
        finally:
            if sim:
                sim.close()
            if not cfg.watch:
                log = path / f"unity-{cfg.worker}.log"
                if log.exists():
                    shutil.copyfile(log, folder / log.name)
                dashboard(folder, cfg, history, status)


if __name__ == "__main__":
    run(arguments())