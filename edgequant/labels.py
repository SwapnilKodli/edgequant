"""Market-regime labels for the next ``H`` trading days.

The label at row t describes days t+1..t+H, so it is a *forecast target*. Two
rules keep that honest:

1. Thresholds (what counts as "high volatility") are fitted on training rows only.
2. :mod:`edgequant.splits` purges the last ``H`` rows before each split boundary,
   so no training label looks into validation or test data.

A regime is an approximation built from price history, not an objective state.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

H = 10
REGIMES = ["STABLE", "HIGH_VOL", "TREND_UP", "TREND_DOWN", "SIDEWAYS"]
STABLE, HIGH_VOL, TREND_UP, TREND_DOWN, SIDEWAYS = range(5)


@dataclass(frozen=True)
class Thresholds:
    vol_high: float  # forward volatility above this -> HIGH_VOL
    vol_low: float  # at or below this, with no trend -> STABLE
    trend_k: float = 1.0  # |drift t-stat| above this -> TREND_UP / TREND_DOWN


def forward_stats(close: pd.Series, horizon: int = H) -> pd.DataFrame:
    """Forward log return and forward daily volatility over the next ``horizon`` days."""
    logc = np.log(close)
    ret1 = logc.diff()
    fwd_ret = logc.shift(-horizon) - logc
    fwd_vol = ret1.rolling(horizon).std().shift(-horizon)
    return pd.DataFrame({"fwd_ret": fwd_ret, "fwd_vol": fwd_vol}, index=close.index)


def fit_thresholds(train_fwd: pd.DataFrame) -> Thresholds:
    """Fit volatility cut-offs on training rows only."""
    fv = train_fwd["fwd_vol"].dropna()
    return Thresholds(vol_high=float(fv.quantile(0.80)), vol_low=float(fv.quantile(0.35)))


def assign(fwd: pd.DataFrame, th: Thresholds, horizon: int = H) -> pd.Series:
    """Map forward statistics to a regime id; rows without a full window get NaN."""
    z = fwd["fwd_ret"] / (fwd["fwd_vol"] * np.sqrt(horizon))
    lab = np.full(len(fwd), SIDEWAYS, dtype=float)
    lab[(fwd["fwd_vol"] <= th.vol_low).to_numpy() & (z.abs() <= th.trend_k).to_numpy()] = STABLE
    lab[(z < -th.trend_k).to_numpy()] = TREND_DOWN
    lab[(z > th.trend_k).to_numpy()] = TREND_UP
    lab[(fwd["fwd_vol"] > th.vol_high).to_numpy()] = HIGH_VOL
    lab[fwd[["fwd_ret", "fwd_vol"]].isna().any(axis=1).to_numpy()] = np.nan
    return pd.Series(lab, index=fwd.index, name="regime")
