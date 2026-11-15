"""Paper figures: system architecture and latency comparison.

Run: EDGEQUANT_OUT=results_paper uv run python experiments/build_figures.py
Writes paper/figures/{architecture,latency}.pdf (for LaTeX) and .png (preview).
Latency numbers are read from results_paper/summary.csv and results_phone/summary.csv.
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / os.environ.get("EDGEQUANT_OUT", "results_paper")
FIG = ROOT / "paper" / "figures"
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.titlesize": 8.5, "pdf.fonttype": 42})
EDGE, CENT, DATA = "#dbe7f5", "#fbe9cf", "#eeeeee"


def box(ax, x, y, w, h, text, color, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.02",
                                fc=color, ec="#333333", lw=0.7))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=6.6,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, a, b, text="", dashed=False, offset=(0, 0.02)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, lw=0.7, color="#333333",
                                 linestyle="--" if dashed else "-"))
    if text:
        ax.text((a[0] + b[0]) / 2 + offset[0], (a[1] + b[1]) / 2 + offset[1], text, ha="center",
                va="bottom", fontsize=6.3, style="italic")


def architecture() -> None:
    fig, ax = plt.subplots(figsize=(7.0, 3.1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Device side
    ax.add_patch(FancyBboxPatch((0.01, 0.04), 0.58, 0.90, boxstyle="round,pad=0.005,rounding_size=0.02",
                                fc="white", ec="#2f5597", lw=1.0, ls="--"))
    ax.text(0.03, 0.905, "Edge device (laptop / Android phone)", fontsize=7.5, fontweight="bold", color="#2f5597")
    box(ax, 0.03, 0.66, 0.15, 0.16, "Market data\n(daily OHLCV,\n5 ETFs)", DATA)
    box(ax, 0.22, 0.66, 0.15, 0.16, "Feature builder\n14 features,\npast data only", DATA)
    box(ax, 0.405, 0.62, 0.17, 0.24, "Adaptive router\nchecks CPU, memory,\nlatency, network\nlogs each reason", EDGE)
    box(ax, 0.03, 0.36, 0.16, 0.16, "Edge MLP FP32\n5.7 KB", EDGE)
    box(ax, 0.22, 0.36, 0.16, 0.16, "Edge MLP INT8\n5.0 KB\n(under pressure)", EDGE)
    box(ax, 0.405, 0.36, 0.17, 0.16, "Anomaly screen\n(z-score > 4)\nthen Isolation Forest", EDGE)
    box(ax, 0.10, 0.08, 0.40, 0.13, "Offline queue: results and\nlow-confidence inputs held until online", EDGE)
    arrow(ax, (0.18, 0.74), (0.22, 0.74))
    arrow(ax, (0.37, 0.74), (0.41, 0.74))
    arrow(ax, (0.45, 0.62), (0.13, 0.52), "normal")
    arrow(ax, (0.47, 0.62), (0.31, 0.52), "pressure", offset=(0.02, 0.0))
    arrow(ax, (0.49, 0.62), (0.49, 0.52))
    arrow(ax, (0.30, 0.36), (0.30, 0.21), "offline", offset=(0.035, -0.02))

    # Central side
    ax.add_patch(FancyBboxPatch((0.64, 0.04), 0.35, 0.90, boxstyle="round,pad=0.005,rounding_size=0.02",
                                fc="white", ec="#b06d00", lw=1.0, ls="--"))
    ax.text(0.66, 0.905, "Central server (QRP platform)", fontsize=7.5, fontweight="bold", color="#b06d00")
    box(ax, 0.67, 0.62, 0.29, 0.20, "Central random forest\n300 trees, 8.9 MB\n(reference model)", CENT)
    box(ax, 0.67, 0.36, 0.29, 0.18, "Training and ONNX export\nFP32 / INT8 / RF / IForest", CENT)
    box(ax, 0.67, 0.08, 0.29, 0.20, "Audit record and\nexperiment results\n(measured vs simulated)", CENT)
    arrow(ax, (0.575, 0.78), (0.67, 0.78), "low conf.", offset=(0.0, 0.01))
    arrow(ax, (0.67, 0.68), (0.575, 0.68), "answer", offset=(0.0, -0.065))
    arrow(ax, (0.67, 0.44), (0.575, 0.44), "models", dashed=True, offset=(0.0, 0.005))
    arrow(ax, (0.50, 0.145), (0.67, 0.17), "sync", offset=(0.0, 0.005))
    fig.savefig(FIG / "architecture.pdf", bbox_inches="tight")
    fig.savefig(FIG / "architecture.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def latency() -> None:
    sm = pd.read_csv(RES / "summary.csv")
    dev = pd.read_csv(ROOT / "results_phone" / "summary.csv")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.0, 2.5), gridspec_kw={"width_ratios": [1.25, 1]})

    order = [("A_centralized", "A: Centralized"), ("C_fixed_hybrid", "C: Fixed hybrid"), ("B_edge_only", "B: Edge-only"),
             ("D_no_gate", "D w/o anomaly gate"), ("D_adaptive", "D: Adaptive")]
    d = sm[sm.condition == "normal"].set_index("arch")
    y = range(len(order))
    mean = [d.loc[k, "latency_mean_ms_mean"] for k, _ in order]
    sd = [d.loc[k, "latency_mean_ms_std"] for k, _ in order]
    p50 = [d.loc[k, "latency_p50_ms_mean"] for k, _ in order]
    colors = ["#c98a2b", "#c98a2b", "#5b8fd0", "#5b8fd0", "#2f5597"]
    a1.barh(list(y), mean, xerr=sd, color=colors, height=0.6, error_kw={"lw": 0.6, "capsize": 1.5}, label="mean")
    a1.scatter(p50, list(y), marker="|", s=90, color="black", zorder=3, label="median")
    a1.set_xscale("log")
    a1.set_yticks(list(y), [n for _, n in order])
    a1.set_xlabel("End-to-end latency per input (ms, log scale)")
    a1.set_title("(a) Laptop replay, normal condition")
    for yi, m in zip(y, mean):
        a1.text(m * 1.35, yi, f"{m:.2f}", va="center", fontsize=6.5)
    a1.set_xlim(0.02, 400)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    a1.legend(handles=[Patch(color="#999999", label="mean"),
                       Line2D([], [], color="black", marker="|", ls="", markersize=9, label="median")],
              loc="upper right", fontsize=6.5, frameon=False)
    a1.grid(axis="x", which="major", lw=0.3, alpha=0.5)

    ph = dev[dev.device == "Android phone"].set_index("run")
    lb = dev[dev.device == "Laptop browser"].set_index("run")
    runs = [("edge_fp32", "Edge FP32"), ("edge_int8", "Edge INT8"), ("D_adaptive", "D: Adaptive"),
            ("A_centralized", "A: Centralized\n(Wi-Fi round trip)")]
    y2 = range(len(runs))
    h = 0.38
    a2.barh([v + h / 2 for v in y2], [ph.loc[k, "per_row_ms_mean"] for k, _ in runs], height=h, color="#2f5597", label="Android phone")
    a2.barh([v - h / 2 for v in y2], [lb.loc[k, "per_row_ms_mean"] for k, _ in runs], height=h, color="#9fb7dc", label="Laptop browser")
    for v, (k, _) in zip(y2, runs):
        x = ph.loc[k, "per_row_ms_mean"]
        a2.text(x * 1.35, v + h / 2, f"{x:.3f}" if x < 1 else f"{x:.1f}", va="center", fontsize=6.5)
    a2.set_xscale("log")
    a2.set_yticks(list(y2), [n for _, n in runs])
    a2.set_xlabel("Time per inference (ms, log scale)")
    a2.set_title("(b) ONNX Runtime Web, real devices")
    a2.set_xlim(0.01, 200)
    a2.legend(loc="lower right", fontsize=6.5, frameon=False)
    a2.grid(axis="x", which="major", lw=0.3, alpha=0.5)
    fig.tight_layout(w_pad=1.5)
    fig.savefig(FIG / "latency.pdf", bbox_inches="tight")
    fig.savefig(FIG / "latency.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    architecture()
    latency()
    print("wrote", sorted(p.name for p in FIG.iterdir()))
