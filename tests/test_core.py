"""Tests for the leakage-sensitive parts: data validation, features, labels, splits,
ONNX parity, INT8 inference and adaptive-routing rules."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from edgequant import data, labels, models, splits
from edgequant.features import FEATURES, build_features
from edgequant.runtime import Condition, Models, NetworkSim, OnnxModel, Policy, Runner


def synthetic(n: int = 900, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2014-01-01", periods=n)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
    high = close * (1 + rng.uniform(0, 0.01, n))
    low = close * (1 - rng.uniform(0, 0.01, n))
    return pd.DataFrame({"Open": close, "High": high, "Low": low, "Close": close,
                         "Volume": rng.integers(1_000, 5_000, n).astype(float)}, index=idx)


# -- data ---------------------------------------------------------------------
def test_validation_rejects_missing_columns():
    with pytest.raises(data.DataValidationError, match="missing columns"):
        data.validate_ohlcv(synthetic().drop(columns=["Volume"]))


def test_validation_rejects_non_positive_price():
    df = synthetic()
    df.iloc[10, df.columns.get_loc("Close")] = 0.0
    with pytest.raises(data.DataValidationError, match="non-positive"):
        data.validate_ohlcv(df)


def test_validation_drops_duplicates_and_sorts():
    df = synthetic()
    messy = pd.concat([df.iloc[::-1], df.iloc[:5]])
    out = data.validate_ohlcv(messy)
    assert out.index.is_monotonic_increasing and not out.index.duplicated().any()


def test_load_csv_roundtrip(tmp_path: Path):
    df = synthetic()
    df.index.name = "Date"
    f = tmp_path / "x.csv"
    df.to_csv(f)
    assert len(data.load_csv(f)) == len(df)


# -- features -----------------------------------------------------------------
def test_features_do_not_look_ahead():
    df = synthetic()
    base = build_features(df)
    shocked = df.copy()
    shocked.iloc[600:, :4] *= 3.0  # change only the future
    after = build_features(shocked)
    cut = df.index[599]
    pd.testing.assert_frame_equal(base.loc[:cut], after.loc[:cut])


def test_features_have_no_nans_and_expected_columns():
    f = build_features(synthetic())
    assert list(f.columns) == FEATURES and not f.isna().any().any()


# -- labels and splits ---------------------------------------------------------
def test_forward_stats_use_only_the_next_window():
    close = synthetic()["Close"]
    fwd = labels.forward_stats(close, horizon=10)
    t = 100
    r = np.log(close).diff()
    assert fwd["fwd_ret"].iloc[t] == pytest.approx(np.log(close.iloc[t + 10] / close.iloc[t]))
    assert fwd["fwd_vol"].iloc[t] == pytest.approx(r.iloc[t + 1 : t + 11].std())
    assert fwd["fwd_ret"].iloc[-10:].isna().all()


def test_labels_cover_all_rows_with_a_full_window():
    close = synthetic()["Close"]
    fwd = labels.forward_stats(close)
    lab = labels.assign(fwd, labels.fit_thresholds(fwd))
    assert lab.iloc[:-labels.H].notna().all() and lab.iloc[-labels.H:].isna().all()
    assert set(lab.dropna().unique()) <= set(range(5))


def test_split_purges_rows_whose_label_crosses_the_boundary():
    idx = pd.bdate_range("2015-01-01", "2022-12-31")
    df = pd.DataFrame({"v": range(len(idx))}, index=idx)
    sp = splits.split(df)
    gap = labels.H + splits.EMBARGO
    last_train = sp["train"].index.max()
    first_val = df[df.index > splits.TRAIN_END].index.min()
    assert len(df.loc[last_train:first_val]) - 2 >= gap - 1
    assert sp["train"].index.max() < sp["val"].index.min() < sp["test"].index.min()


# -- models and runtime ----------------------------------------------------------
@pytest.fixture(scope="module")
def trained(tmp_path_factory) -> tuple[Models, np.ndarray, object]:
    rng = np.random.default_rng(1)
    x = rng.normal(size=(1500, len(FEATURES))).astype(np.float32)
    y = (x[:, 0] > 0).astype(int) + 2 * (x[:, 1] > 1).astype(int)
    d = tmp_path_factory.mktemp("m")
    edge = models.train_edge(x, y)
    p32 = models.export_onnx(edge, len(FEATURES), d / "edge_fp32.onnx")
    p8 = models.quantize_int8(p32, d / "edge_int8.onnx")
    pc = models.export_onnx(models.train_central(x, y), len(FEATURES), d / "central_rf.onnx")
    pa = models.export_onnx(models.train_anomaly(x), len(FEATURES), d / "anomaly_iforest.onnx")
    return Models(OnnxModel(p32), OnnxModel(p8), OnnxModel(pc), OnnxModel(pa)), x, edge


def test_onnx_matches_sklearn(trained):
    m, x, edge = trained
    p, _ = m.edge_fp32.proba(x[:200])
    np.testing.assert_allclose(p, edge.predict_proba(x[:200]), atol=1e-4)


def test_int8_is_smaller_and_returns_valid_probabilities(trained):
    m, x, _ = trained
    p, _ = m.edge_int8.proba(x[:50])
    assert np.allclose(p.sum(1), 1.0, atol=1e-3)
    assert m.edge_int8.size_bytes < m.edge_fp32.size_bytes


def _runner(m: Models, **kw) -> Runner:
    cond = kw.pop("cond", Condition("t"))
    return Runner(m, Policy(**kw), cond, {f: i for i, f in enumerate(FEATURES)})


def test_low_confidence_escalates_when_online(trained):
    m, x, _ = trained
    rec = _runner(m, tau=1.01, cpu_high=101.0).step_adaptive(0, x[:1])
    assert rec.escalated and rec.where == "central" and rec.bytes_sent > 0 and rec.network_ms > 0


def test_low_confidence_stays_local_and_queues_when_offline(trained):
    m, x, _ = trained
    cond = Condition("off", network=NetworkSim(outage_every=10, outage_len=10))
    r = _runner(m, tau=1.01, cpu_high=101.0, cond=cond)
    rec = r.step_adaptive(0, x[:1])
    assert rec.where == "edge" and rec.queued and rec.pred is not None and rec.bytes_sent == 0


def test_memory_pressure_selects_int8(trained):
    m, x, _ = trained
    cond = Condition("mem", simulated_mem_avail_mb=100.0)
    rec = _runner(m, tau=0.0, cpu_high=101.0, mem_low_mb=512.0, cond=cond).step_adaptive(0, x[:1])
    assert rec.pressure and "int8" in rec.model


def test_centralized_has_no_result_when_offline(trained):
    m, x, _ = trained
    cond = Condition("off", network=NetworkSim(outage_every=10, outage_len=10))
    assert _runner(m, cond=cond).step_centralized(0, x[:1]).pred is None


def test_edge_only_sends_compact_results_not_features(trained):
    from edgequant.runtime import RESULT_BYTES

    m, x, _ = trained
    recs = _runner(m).run("B_edge_only", x[:20])
    assert sum(r.bytes_sent for r in recs) == 20 * RESULT_BYTES


def test_adaptive_reports_every_edge_result_like_edge_only(trained):
    from edgequant.runtime import RESULT_BYTES

    m, x, _ = trained
    recs = _runner(m, tau=0.0, cpu_high=101.0).run("D_adaptive", x[:20])
    assert sum(r.bytes_sent for r in recs) == 20 * RESULT_BYTES


def test_queued_results_sync_when_link_returns(trained):
    m, x, _ = trained
    cond = Condition("off", network=NetworkSim(outage_every=4, outage_len=2))
    recs = _runner(m, cond=cond).run("B_edge_only", x[:8])
    assert all(r.pred is not None for r in recs)
    assert sum(r.bytes_sent for r in recs) > 0
