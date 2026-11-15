"""Chronological train / validation / test splits with purging and embargo.

Random or shuffled splits are not offered. Labels look ``H`` days ahead, so the
last ``H + EMBARGO`` rows before each boundary are removed: otherwise a training
label would be computed from prices inside the validation or test period.
"""

from __future__ import annotations

import pandas as pd

from edgequant.labels import H

TRAIN_END = "2017-12-31"
VAL_END = "2020-12-31"
EMBARGO = 5


def split(df: pd.DataFrame, horizon: int = H, embargo: int = EMBARGO) -> dict[str, pd.DataFrame]:
    """Split one instrument's rows by date, purging rows whose label crosses a boundary."""
    gap = horizon + embargo
    train = df[df.index <= TRAIN_END]
    val = df[(df.index > TRAIN_END) & (df.index <= VAL_END)]
    test = df[df.index > VAL_END]
    return {
        "train": train.iloc[:-gap] if len(train) > gap else train.iloc[:0],
        "val": val.iloc[:-gap] if len(val) > gap else val.iloc[:0],
        "test": test,
    }
