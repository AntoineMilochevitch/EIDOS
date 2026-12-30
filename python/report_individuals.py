"""Assemble the offline comparison without any requests to a dashboard server."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT/"docs/mesures"


def render():
    report = json.loads((FOLDER/"individus.json").read_bytes())
    report["unity"] = {}
    report["experiment"] = json.loads((FOLDER/"individus-experience.json").read_bytes())
    for run,session in report["sessions"].items():
        if session.get("excluded"):
            continue
        name = run.removeprefix("plan95")
        data = json.loads((FOLDER/f"individus-{name}.json").read_bytes())
        people = sorted(r["person"] for r in report["profiles"] if r["day"]==10 and r["run"]==run)
        if data["people"]!=people or data["day"]!=10 or data["session"]!=run:
            raise ValueError(f"Instantanés différents pour {run}")
        report["unity"][run] = data["summary"]
    if not report["unity"]:
        raise ValueError("Aucune population comparable")
    page = Path(__file__).with_name("individuals.html").read_text(encoding="utf-8")
    page = page.replace("__EIDOS_DATA__",json.dumps(report,allow_nan=False).replace("<",r"\u003c"))
    (FOLDER/"individus.html").write_text(page,encoding="utf-8")


if __name__=="__main__":
    render()