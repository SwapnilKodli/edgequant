"""Feature engineering. Every feature at row t uses only data up to and including t.

The same function produces training features and inference features, so the two
cannot drift apart. ``tests/test_features.py`` proves the no-look-ahead property
by changing future prices and checking past features do not move.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURES = [
    "ret1",
    "vol10",
    "vol20",
    "vol_ratio",
    "mom20",
    "mom60",
    "ema20_gap",
    "ema50_gap",
    "rsi14",
    "macd_hist",
    "bb_pctb",
    "volume_z",
    "drawdown60",
    "range10",
]

WARMUP = 70  # longest lookback (60) plus slack for EMAs to settle


def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return (100 - 100 / (1 + rs)).fillna(100.0) / 100.0


def build_features(ohlcv: pd.DataFrame) -> pd.DataFrame:
    """Return the feature table for one instrument; warm-up rows are dropped."""
    c, h, lo, v = ohlcv["Close"], ohlcv["High"], ohlcv["Low"], ohlcv["Volume"]
    logc = np.log(c)
    ret1 = logc.diff()
    f = pd.DataFrame(index=ohlcv.index)
    f["ret1"] = ret1
    f["vol10"] = ret1.rolling(10).std()
    f["vol20"] = ret1.rolling(20).std()
    f["vol_ratio"] = f["vol10"] / ret1.rolling(60).std()
    f["mom20"] = logc - logc.shift(20)
    f["mom60"] = logc - logc.shift(60)
    f["ema20_gap"] = c / c.ewm(span=20, adjust=False).mean() - 1
    f["ema50_gap"] = c / c.ewm(span=50, adjust=False).mean() - 1
    f["rsi14"] = _rsi(c)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    f["macd_hist"] = (macd - macd.ewm(span=9, adjust=False).mean()) / c
    mid, sd = c.rolling(20).mean(), c.rolling(20).std()
    f["bb_pctb"] = (c - (mid - 2 * sd)) / (4 * sd)
    logv = np.log1p(v)
    f["volume_z"] = ((logv - logv.rolling(20).mean()) / logv.rolling(20).std()).fillna(0.0)
    f["drawdown60"] = c / c.rolling(60).max() - 1
    f["range10"] = ((h - lo) / c).rolling(10).mean()
    f = f.replace([np.inf, -np.inf], np.nan)
    return f.iloc[WARMUP:].dropna()
