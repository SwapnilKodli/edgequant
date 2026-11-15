"""End-to-end experiment: data -> features -> labels -> models -> ONNX -> A/B/C/D replay.

Run:  uv run python experiments/run_all.py
Writes everything under results/ (summary, per-run metrics, decision log, model card).
Nothing in results/ is hand-edited; delete the folder and rerun to reproduce.
"""

from __future__ import annotations

import json
import multiprocessing as mp
import os
import platform
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd
import psutil
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from edgequant import data, labels, models, splits  # noqa: E402
from edgequant.features import FEATURES, build_features  # noqa: E402
from edgequant.runtime import Condition, Models, NetworkSim, OnnxModel, Policy, Runner  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / os.environ.get("EDGEQUANT_OUT", "results")
MODELS_DIR = ROOT / "artifacts"
ARCHS = ["A_centralized", "B_edge_only", "C_fixed_hybrid", "D_adaptive"]
# Ablations: the adaptive router with one rule switched off (EDGEQUANT_ABLATIONS=1).
ABLATIONS = {"D_no_gate": {"gate_anomaly": False}, "D_no_int8": {"allow_int8": False},
             "D_no_escalation": {"allow_escalation": False}}
if os.environ.get("EDGEQUANT_ABLATIONS") == "1":
    ARCHS = ARCHS + list(ABLATIONS)
REPEATS = int(os.environ.get("EDGEQUANT_REPEATS", "3"))
COST_BPS = 5.0


def _burn(stop: mp.synchronize.Event) -> None:  # type: ignore[name-defined]
    x = 0
    while not stop.is_set():
        x = (x * 31 + 7) % 1_000_003


def build_dataset() -> tuple[dict[str, pd.DataFrame], dict[str, labels.Thresholds]]:
    raw = data.download(cache_dir=ROOT / "data" / "raw")
    parts: dict[str, list[pd.DataFrame]] = {"train": [], "val": [], "test": []}
    ths = {}
    for t, ohlcv in raw.items():
        feats = build_features(ohlcv)
        fwd = labels.forward_stats(ohlcv["Close"]).reindex(feats.index)
        nxt = np.log(ohlcv["Close"]).diff().shift(-1).reindex(feats.index)  # next-day return, for the strategy only
        df = feats.join(fwd)
        df["next_ret"] = nxt
        df["ticker"] = t
        sp = splits.split(df)
        th = labels.fit_thresholds(sp["train"][["fwd_ret", "fwd_vol"]])
        ths[t] = th
        for k, part in sp.items():
            part = part.copy()
            part["regime"] = labels.assign(part[["fwd_ret", "fwd_vol"]], th)
            parts[k].append(part.dropna(subset=["regime"]))
    out = {k: pd.concat(v).sort_index(kind="stable") for k, v in parts.items()}
    out["test"] = out["test"].reset_index().sort_values(["Date", "ticker"]).set_index("Date")
    return out, ths


def xy(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    return df[FEATURES].to_numpy(np.float32), df["regime"].to_numpy(int)


def bench(m: OnnxModel, x: np.ndarray, n: int = 2000) -> dict[str, float]:
    for i in range(50):
        m.run(x[i : i + 1])
    t = np.array([m.run(x[i % len(x) : i % len(x) + 1])[1] for i in range(n)])
    return {"p50_ms": float(np.median(t)), "p95_ms": float(np.percentile(t, 95)), "mean_ms": float(t.mean())}


def cls_metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    return {"accuracy": float(accuracy_score(y, p)), "macro_f1": float(f1_score(y, p, average="macro"))}


def fit_policy(mods: Models, x_val: np.ndarray, y_val: np.ndarray) -> tuple[Policy, list[dict]]:
    pe = np.vstack([mods.edge_fp32.proba(x_val[i : i + 1])[0] for i in range(len(x_val))])
    pc = np.vstack([mods.central.proba(x_val[i : i + 1])[0] for i in range(len(x_val))])
    conf = pe.max(1)
    grid = []
    for tau in np.round(np.arange(0.20, 0.81, 0.05), 2):
        esc = conf < tau
        pred = np.where(esc, pc.argmax(1), pe.argmax(1))
        f1 = f1_score(y_val, pred, average="macro")
        grid.append({"tau": float(tau), "val_macro_f1": float(f1), "escalation_rate": float(esc.mean()),
                     "objective": float(f1 - 0.10 * esc.mean())})
    best = max(grid, key=lambda g: g["objective"])
    lat = bench(mods.edge_fp32, x_val, 500)["p50_ms"]
    return Policy(tau=best["tau"], latency_budget_ms=max(3 * lat, 1.0)), grid


def summarize(recs, y: np.ndarray, wall_s: float, peak_mb: float) -> dict[str, float]:
    pred = np.array([-1 if r.pred is None else r.pred for r in recs])
    cov = pred >= 0
    e2e = np.array([r.compute_ms + r.network_ms for r in recs if r.pred is not None] or [0.0])
    comp = np.array([r.compute_ms for r in recs if r.pred is not None] or [0.0])
    n = len(recs)
    return {
        "coverage": float(cov.mean()),
        "accuracy_covered": float(accuracy_score(y[cov], pred[cov])) if cov.any() else 0.0,
        "macro_f1_covered": float(f1_score(y[cov], pred[cov], average="macro")) if cov.any() else 0.0,
        "accuracy_all": float((pred == y).mean()),
        "latency_p50_ms": float(np.median(e2e)),
        "latency_p95_ms": float(np.percentile(e2e, 95)),
        "latency_mean_ms": float(e2e.mean()),
        "compute_p50_ms": float(np.median(comp)),
        "compute_mean_ms": float(comp.mean()),
        "kb_sent": sum(r.bytes_sent for r in recs) / 1024,
        "bytes_per_inference": sum(r.bytes_sent for r in recs) / n,
        "central_share": float(np.mean([r.where == "central" for r in recs])),
        "escalation_rate": float(np.mean([r.escalated for r in recs])),
        "int8_share": float(np.mean(["int8" in r.model for r in recs])),
        "anomaly_run_share": float(np.mean([r.anomaly_run for r in recs])),
        "anomaly_flags": int(sum(r.anomaly_flag for r in recs)),
        "throughput_per_s": n / wall_s,
        "peak_rss_mb": peak_mb,
    }


def strategy(test: pd.DataFrame, recs) -> dict[str, float]:
    """Long-only regime filter: hold unless HIGH_VOL or TREND_DOWN is predicted. 5 bps per switch."""
    df = test[["ticker", "next_ret"]].copy()
    df["pred"] = [r.pred for r in recs]
    rets = []
    for _, g in df.groupby("ticker", sort=False):
        pos = g["pred"].map(lambda p: np.nan if p is None else float(p not in (1, 3))).ffill().fillna(1.0)
        cost = pos.diff().abs().fillna(0.0) * COST_BPS / 1e4
        rets.append((pos * g["next_ret"] - cost).rename(g["ticker"].iloc[0]))
    port = pd.concat(rets, axis=1).groupby(level=0).mean().mean(axis=1).fillna(0.0)
    return _perf(port)


def buy_hold(test: pd.DataFrame) -> dict[str, float]:
    port = test.reset_index().pivot_table(index="Date", columns="ticker", values="next_ret").mean(axis=1).fillna(0.0)
    return _perf(port)


def _perf(r: pd.Series) -> dict[str, float]:
    eq = np.exp(r.cumsum())
    return {
        "total_return": float(eq.iloc[-1] - 1),
        "sharpe": float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0,
        "max_drawdown": float((eq / eq.cummax() - 1).min()),
        "volatility": float(r.std() * np.sqrt(252)),
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    t0 = time.time()
    ds, ths = build_dataset()
    xtr, ytr = xy(ds["train"])
    xva, yva = xy(ds["val"])
    xte, yte = xy(ds["test"])
    print(f"rows train={len(xtr)} val={len(xva)} test={len(xte)}")

    edge = models.train_edge(xtr, ytr)
    central = models.train_central(xtr, ytr)
    anom = models.train_anomaly(xtr)
    nf = len(FEATURES)
    p32 = models.export_onnx(edge, nf, MODELS_DIR / "edge_fp32.onnx")
    p8 = models.quantize_int8(p32, MODELS_DIR / "edge_int8.onnx")
    pc = models.export_onnx(central, nf, MODELS_DIR / "central_rf.onnx")
    pa = models.export_onnx(anom, nf, MODELS_DIR / "anomaly_iforest.onnx")
    mods = Models(OnnxModel(p32), OnnxModel(p8), OnnxModel(pc), OnnxModel(pa))

    # Offline model quality on the test set (RQ2) and single-row latency, real hardware.
    model_card = {}
    majority = np.bincount(ytr).argmax()
    model_card["majority_baseline"] = cls_metrics(yte, np.full_like(yte, majority))
    for m in (mods.edge_fp32, mods.edge_int8, mods.central):
        pred = np.vstack([m.proba(xte[i : i + 1])[0] for i in range(len(xte))]).argmax(1)
        model_card[m.name] = {**cls_metrics(yte, pred), "size_kb": m.size_bytes / 1024, **bench(m, xte),
                              "confusion": confusion_matrix(yte, pred, labels=range(5)).tolist()}
    model_card[mods.anomaly.name] = {"size_kb": mods.anomaly.size_bytes / 1024, **bench(mods.anomaly, xte)}
    sk_pred = edge.predict(xte)
    model_card["sklearn_vs_onnx_fp32_agreement"] = float(
        (sk_pred == np.vstack([mods.edge_fp32.proba(xte[i : i + 1])[0] for i in range(len(xte))]).argmax(1)).mean())

    policy, grid = fit_policy(mods, xva, yva)
    print("policy", policy)

    conditions = [
        Condition("normal"),
        Condition("cpu_stress", cpu_busy_procs=psutil.cpu_count(logical=True) or 4),
        Condition("mem_constrained", simulated_mem_avail_mb=256.0),
        Condition("network_outage", network=NetworkSim(outage_every=200, outage_len=50)),
    ]
    idx = {f: i for i, f in enumerate(FEATURES)}
    runs, decision_log = [], []
    for cond in conditions:
        stop, procs = mp.Event(), []
        for _ in range(cond.cpu_busy_procs):
            pr = mp.Process(target=_burn, args=(stop,), daemon=True)
            pr.start()
            procs.append(pr)
        time.sleep(1.0 if procs else 0.0)
        try:
            for rep in range(REPEATS):
                for arch in ARCHS:
                    cond.network = NetworkSim(cond.network.rtt_ms, cond.network.jitter_sigma,
                                              cond.network.outage_every, cond.network.outage_len, seed=rep)
                    runner = Runner(mods, replace(policy, **ABLATIONS.get(arch, {})), cond, idx)
                    s = time.perf_counter()
                    recs = runner.run(arch, xte)
                    wall = time.perf_counter() - s
                    row = {"condition": cond.name, "arch": arch, "repeat": rep,
                           **summarize(recs, yte, wall, runner.monitor.peak_rss_mb)}
                    if rep == 0:
                        row.update({f"strat_{k}": v for k, v in strategy(ds["test"], recs).items()})
                        if arch == "D_adaptive":
                            for r in recs[:400]:
                                decision_log.append({"condition": cond.name, **asdict(r)})
                    runs.append(row)
                    print(f"{time.strftime('%H:%M:%S')} {cond.name:16s} {arch:15s} rep{rep} wall={wall:.0f}s f1={row['macro_f1_covered']:.3f} "
                          f"cov={row['coverage']:.2f} p50={row['latency_p50_ms']:.2f}ms kb={row['kb_sent']:.0f}")
        finally:
            stop.set()
            for pr in procs:
                pr.join(timeout=5)

    df = pd.DataFrame(runs)
    df.to_csv(OUT / "runs.csv", index=False)
    num = df.drop(columns=["repeat"]).groupby(["condition", "arch"]).agg(["mean", "std"])
    num.columns = [f"{a}_{b}" for a, b in num.columns]
    num.reset_index().to_csv(OUT / "summary.csv", index=False)
    meta = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "runtime_s": time.time() - t0,
        "machine": {"platform": platform.platform(), "processor": platform.processor(),
                    "logical_cpus": psutil.cpu_count(), "ram_gb": psutil.virtual_memory().total / 2**30,
                    "python": sys.version.split()[0]},
        "measured_vs_simulated": {
            "measured": ["compute latency (ONNX Runtime wall clock)", "CPU stress (real background processes)",
                         "peak process memory", "model sizes", "classification metrics"],
            "simulated": ["network round trip (60 ms median, lognormal jitter)",
                          "network outages (fixed schedule: 50 of every 200 steps)",
                          "memory pressure (available memory fixed at 256 MB)"],
        },
        "data": {"tickers": data.DEFAULT_TICKERS, "source": "Yahoo Finance daily, adjusted",
                 "train_end": splits.TRAIN_END, "val_end": splits.VAL_END, "horizon_days": labels.H,
                 "embargo_days": splits.EMBARGO, "rows": {k: len(v) for k, v in ds.items()},
                 "test_label_share": {labels.REGIMES[i]: float((yte == i).mean()) for i in range(5)}},
        "thresholds": {t: asdict(th) for t, th in ths.items()},
        "policy": asdict(policy),
        "tau_grid_validation": grid,
        "models": model_card,
        "buy_and_hold": buy_hold(ds["test"]),
        "repeats": REPEATS,
        "seed": models.SEED,
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2))
    (OUT / "decision_log.json").write_text(json.dumps(decision_log))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main()
