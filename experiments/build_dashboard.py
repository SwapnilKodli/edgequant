"""Build results/dashboard.html from the files run_all.py wrote. No numbers are typed by hand."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / os.environ.get("EDGEQUANT_OUT", "results")


def main() -> None:
    meta = json.loads((RES / "meta.json").read_text())
    summary = pd.read_csv(RES / "summary.csv").to_dict(orient="records")
    log = json.loads((RES / "decision_log.json").read_text())
    dev_csv = ROOT / "results_phone" / "summary.csv"
    phone = pd.read_csv(dev_csv).to_dict(orient="records") if dev_csv.exists() else []
    payload = json.dumps({"meta": meta, "summary": summary, "log": log, "phone": phone})
    html = (Path(__file__).with_name("dashboard_template.html")).read_text(encoding="utf-8")
    (RES / "dashboard.html").write_text(html.replace("/*__DATA__*/null", payload), encoding="utf-8")
    print("wrote", RES / "dashboard.html")


if __name__ == "__main__":
    main()
