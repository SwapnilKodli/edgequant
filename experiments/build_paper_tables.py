"""Write LaTeX tables for the paper from results_paper/ (no hand-typed numbers).

Run: EDGEQUANT_OUT=results_paper uv run python experiments/build_paper_tables.py
Output: paper/tables/*.tex, included by paper/edgequant.tex.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / os.environ.get("EDGEQUANT_OUT", "results_paper")
OUT = ROOT / "paper" / "tables"
NAMES = {"A_centralized": "A: Centralized", "B_edge_only": "B: Edge-only", "C_fixed_hybrid": "C: Fixed hybrid",
         "D_adaptive": "D: Adaptive", "D_no_gate": "D w/o anomaly gate", "D_no_int8": "D w/o INT8 switch",
         "D_no_escalation": "D w/o escalation"}
CONDS = {"normal": "Normal", "cpu_stress": "CPU stress", "mem_constrained": "Memory constrained",
         "network_outage": "Network outage"}
MAIN = ["A_centralized", "B_edge_only", "C_fixed_hybrid", "D_adaptive"]
ABL = ["D_adaptive", "D_no_gate", "D_no_int8", "D_no_escalation"]


def pm(r: pd.Series, col: str, fmt: str) -> str:
    sd = r.get(f"{col}_std")
    m = format(r[f"{col}_mean"], fmt)
    return m if pd.isna(sd) or sd == 0 else f"{m}$\\pm${format(sd, fmt)}"


def arch_table(sm: pd.DataFrame, archs: list[str], cond: str, label: str, caption: str) -> str:
    d = sm[(sm.condition == cond) & sm.arch.isin(archs)].set_index("arch").loc[[a for a in archs if a in set(sm.arch)]]
    rows = []
    for a, r in d.iterrows():
        rows.append(" & ".join([
            NAMES[a], pm(r, "macro_f1_covered", ".3f"), f"{100 * r['coverage_mean']:.1f}",
            pm(r, "latency_p50_ms", ".2f"), pm(r, "latency_mean_ms", ".2f"), f"{r['kb_sent_mean']:.0f}",
            f"{100 * r['int8_share_mean']:.1f}", f"{100 * r['anomaly_run_share_mean']:.1f}", f"{r['anomaly_flags_mean']:.0f}",
        ]) + r" \\")
    return "\n".join([
        r"\begin{table*}[t]", r"\centering", rf"\caption{{{caption}}}", rf"\label{{{label}}}",
        r"\begin{tabular}{lrrrrrrrr}", r"\toprule",
        r"Architecture & Macro-F1 & Cov.\,(\%) & Lat.\ p50 (ms) & Lat.\ mean (ms) & Sent (KB) & INT8 (\%) & Anom.\ runs (\%) & Anom.\ flags \\",
        r"\midrule", *rows, r"\bottomrule", r"\end{tabular}", r"\end{table*}", ""])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((RES / "meta.json").read_text())
    sm = pd.read_csv(RES / "summary.csv")

    for cond, title in CONDS.items():
        (OUT / f"main_{cond}.tex").write_text(arch_table(
            sm, MAIN, cond, f"tab:main_{cond}",
            f"Architectures under the {title.lower()} condition (test period 2021--2025, mean$\\pm$sd over "
            f"{meta['repeats']} runs). Latency is measured compute plus simulated network delay."))
    (OUT / "ablation.tex").write_text(arch_table(
        sm, ABL, "normal", "tab:ablation",
        "Ablation of the adaptive router under the normal condition: each row switches off one rule."))
    (OUT / "ablation_mem.tex").write_text(arch_table(
        sm, ABL, "mem_constrained", "tab:ablation_mem",
        "Ablation of the adaptive router under the (simulated) memory-constrained condition."))

    mc = meta["models"]
    rows = [("Majority baseline", mc["majority_baseline"], None)] + [
        (n, mc[k], mc[k]) for k, n in [("edge_fp32", "Edge MLP (FP32)"), ("edge_int8", "Edge MLP (INT8)"),
                                       ("central_rf", "Central random forest")]]
    body = []
    for n, x, b in rows:
        body.append(f"{n} & {x['accuracy']:.3f} & {x['macro_f1']:.3f} & "
                    + (f"{b['size_kb']:.1f} & {b['p50_ms'] * 1000:.0f} & {b['p95_ms'] * 1000:.0f}" if b else "-- & -- & --")
                    + r" \\")
    a = mc["anomaly_iforest"]
    body.append(f"Isolation Forest (anomaly) & -- & -- & {a['size_kb']:.1f} & {a['p50_ms'] * 1000:.0f} & {a['p95_ms'] * 1000:.0f}" + r" \\")
    (OUT / "models.tex").write_text("\n".join([
        r"\begin{table}[t]", r"\centering",
        r"\caption{Models on the test set. Latency is single-row ONNX Runtime inference on the laptop CPU, in microseconds.}",
        r"\label{tab:models}", r"\resizebox{\columnwidth}{!}{\begin{tabular}{lrrrrr}", r"\toprule",
        r"Model & Acc. & Macro-F1 & Size (KB) & p50 ($\mu$s) & p95 ($\mu$s) \\", r"\midrule",
        *body, r"\bottomrule", r"\end{tabular}}", r"\end{table}", ""]))

    d = sm[sm.condition == "normal"].set_index("arch").loc[MAIN]
    bh = meta["buy_and_hold"]
    body = [f"{NAMES[k]} & {100 * r['strat_total_return_mean']:.1f} & {r['strat_sharpe_mean']:.2f} & "
            f"{100 * r['strat_max_drawdown_mean']:.1f}" + r" \\" for k, r in d.iterrows()]
    body.append(f"Buy and hold & {100 * bh['total_return']:.1f} & {bh['sharpe']:.2f} & {100 * bh['max_drawdown']:.1f}" + r" \\")
    (OUT / "strategy.tex").write_text("\n".join([
        r"\begin{table}[t]", r"\centering",
        r"\caption{Downstream regime-filter strategy (long-only, 5\,bp per switch), test period 2021--2025, first run.}",
        r"\label{tab:strategy}", r"\begin{tabular}{lrrr}", r"\toprule",
        r"Predictions from & Return (\%) & Sharpe & Max DD (\%) \\", r"\midrule", *body,
        r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]))

    rows = meta["data"]["rows"]
    share = meta["data"]["test_label_share"]
    macros = {
        "nTrain": rows["train"], "nVal": rows["val"], "nTest": rows["test"], "tauSel": f"{meta['policy']['tau']:.2f}",
        "latBudget": f"{meta['policy']['latency_budget_ms']:.2f}", "repeats": meta["repeats"],
        "cpus": meta["machine"]["logical_cpus"], "ramGB": f"{meta['machine']['ram_gb']:.0f}",
        "pyver": meta["machine"]["python"],
        "shareSideways": f"{100 * share['SIDEWAYS']:.1f}", "shareHighVol": f"{100 * share['HIGH_VOL']:.1f}",
        "shareUp": f"{100 * share['TREND_UP']:.1f}", "shareDown": f"{100 * share['TREND_DOWN']:.1f}",
        "shareStable": f"{100 * share['STABLE']:.1f}",
    }
    (OUT / "macros.tex").write_text("\n".join(rf"\newcommand{{\{k}}}{{{v}}}" for k, v in macros.items()) + "\n")
    print("wrote tables to", OUT)


if __name__ == "__main__":
    main()
