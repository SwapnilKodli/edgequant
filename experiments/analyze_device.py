"""Summarise ONNX Runtime Web runs (Android phone and laptop browser) into a table.

Run: uv run python experiments/analyze_device.py
Reads results_phone/*.json, writes results_phone/summary.csv and paper/tables/device.tex.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results_phone"
NAMES = {"edge_fp32": "Edge FP32", "edge_int8": "Edge INT8", "A_centralized": "A: Centralized (network call)",
         "D_adaptive": "D: Adaptive", "D_adaptive_outage": "D: Adaptive, outage"}


def device_label(ua: str, f: Path) -> str:
    if "laptop_browser" in f.name:
        return "Laptop browser"
    return "Android phone" if "Android" in ua else f.stem


def main() -> None:
    y = np.array(json.loads((ROOT / "phone" / "models" / "test.json").read_text())["y"])
    rows = []
    for f in sorted(RES.glob("*.json")):
        d = json.loads(f.read_text())
        dev = device_label(d["device"]["ua"], f)
        for r in d["runs"]:
            idx = np.array(r["rows"])
            lat = np.array(r["lat"])
            # Browsers coarsen performance.now() (~0.1 ms), so a single sub-millisecond call
            # can read as 0. Report the per-inference mean over the whole run as well.
            wall_per_row = r["wall_ms"] / len(idx)
            rows.append({
                "device": dev, "run": r["name"], "rep": r["rep"], "n": len(idx),
                "macro_f1": f1_score(y[idx], np.array(r["pred"]), average="macro"),
                "per_row_ms": wall_per_row,
                "lat_p50": float(np.median(lat)), "lat_p95": float(np.percentile(lat, 95)), "lat_mean": float(lat.mean()),
                "server_p50": float(np.median(r["server_ms"])) if "server_ms" in r else np.nan,
                "escalated": float(np.mean(r["escalated"])) if "escalated" in r else np.nan,
                "queued": float(np.mean(r["queued"])) if "queued" in r else np.nan,
                "cores": d["device"]["cores"], "ua": d["device"]["ua"],
            })
    df = pd.DataFrame(rows)
    num = ["macro_f1", "n", "per_row_ms", "lat_p50", "lat_p95", "lat_mean", "server_p50", "escalated", "queued"]
    sm = df.groupby(["device", "run"], sort=False)[num].agg(["mean", "std"])
    sm.columns = [f"{a}_{b}" for a, b in sm.columns]
    sm = sm.reset_index()
    sm.to_csv(RES / "summary.csv", index=False)

    def pm(r, c, fmt):
        s = r[f"{c}_std"]
        return format(r[f"{c}_mean"], fmt) + ("" if pd.isna(s) or s == 0 else f"$\\pm${format(s, fmt)}")

    body = []
    for dev in sm.device.unique():
        for _, r in sm[sm.device == dev].iterrows():
            esc = "--" if pd.isna(r["escalated_mean"]) else f"{100 * r['escalated_mean']:.1f}"
            body.append(f"{dev} & {NAMES.get(r['run'], r['run'])} & {r['n_mean']:.0f} & {r['macro_f1_mean']:.3f} & "
                        f"{pm(r, 'per_row_ms', '.3f')} & {pm(r, 'lat_p95', '.2f')} & {esc}" + r" \\")
        body.append(r"\midrule")
    body = body[:-1]
    tex = "\n".join([
        r"\begin{table*}[t]", r"\centering",
        r"\caption{ONNX Runtime Web (WebAssembly, single thread) on a real Android phone and in a laptop browser. "
        r"Centralized and escalated calls use a real Wi-Fi round trip to the laptop server; the outage schedule is simulated. "
        r"Time per inference = total run time / rows (browser timers are too coarse for single sub-ms calls); p95 from per-call timers. Centralized uses every 10th test row, so its macro-F1 is on a smaller sample. Mean$\pm$sd over runs.}",
        r"\label{tab:device}", r"\begin{tabular}{llrrrrr}", r"\toprule",
        r"Device & Configuration & Rows & Macro-F1 & ms / inference & p95 (ms) & Escalated (\%) \\", r"\midrule",
        *body, r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""])
    (ROOT / "paper" / "tables").mkdir(parents=True, exist_ok=True)
    (ROOT / "paper" / "tables" / "device.tex").write_text(tex)
    print(sm[["device", "run", "n_mean", "macro_f1_mean", "per_row_ms_mean", "lat_p50_mean", "lat_p95_mean", "server_p50_mean", "escalated_mean", "queued_mean"]].to_string())


if __name__ == "__main__":
    main()
