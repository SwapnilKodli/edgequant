"""Market-data ingestion: download, CSV loading and validation.

Every dataset passes through :func:`validate_ohlcv`, whichever source it came from,
so a CSV upload and a provider download are held to the same rules.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

REQUIRED = ["Open", "High", "Low", "Close", "Volume"]

# Broad ETFs rather than single stocks: an ETF that still trades today does not
# carry the survivorship bias of picking companies that happened to survive.
DEFAULT_TICKERS = ["SPY", "QQQ", "IWM", "GLD", "TLT"]
DEFAULT_START = "2007-01-01"
DEFAULT_END = "2025-12-31"


class DataValidationError(ValueError):
    """Raised when a dataset cannot be used, with a message saying why."""


def validate_ohlcv(df: pd.DataFrame, name: str = "dataset") -> pd.DataFrame:
    """Return a cleaned copy of ``df`` or raise :class:`DataValidationError`.

    Cleaning is limited to what cannot change a result: sorting by time, dropping
    exact duplicate timestamps (keeping the first) and dropping rows whose close
    is missing. Anything else that looks wrong is an error, not a repair.
    """
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise DataValidationError(f"{name}: missing columns {missing}")
    if not isinstance(df.index, pd.DatetimeIndex):
        raise DataValidationError(f"{name}: index must be dates")
    out = df[REQUIRED].copy()
    if out.index.tz is not None:
        out.index = out.index.tz_localize(None)
    out.index = out.index.normalize()
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="first")]
    out = out.dropna(subset=["Close"])
    if len(out) < 300:
        raise DataValidationError(f"{name}: only {len(out)} rows; at least 300 are needed")
    prices = out[["Open", "High", "Low", "Close"]]
    if (prices <= 0).any().any():
        raise DataValidationError(f"{name}: non-positive prices found")
    if (out["High"] < out["Low"]).any():
        raise DataValidationError(f"{name}: High below Low on some rows")
    if (out["Volume"] < 0).any():
        raise DataValidationError(f"{name}: negative volume")
    out["Volume"] = out["Volume"].fillna(0.0)
    return out


def load_csv(path: str | Path) -> pd.DataFrame:
    """Load an OHLCV CSV with a ``Date`` column and validate it."""
    path = Path(path)
    df = pd.read_csv(path)
    if "Date" not in df.columns:
        raise DataValidationError(f"{path.name}: needs a 'Date' column")
    df["Date"] = pd.to_datetime(df["Date"], utc=True).dt.tz_localize(None)
    return validate_ohlcv(df.set_index("Date"), path.name)


def download(
    tickers: list[str] | None = None,
    start: str = DEFAULT_START,
    end: str = DEFAULT_END,
    cache_dir: str | Path = "data/raw",
) -> dict[str, pd.DataFrame]:
    """Fetch adjusted daily OHLCV from Yahoo Finance, caching each ticker as CSV.

    A cached file is reused, so the experiment reads identical data on every run.
    """
    import yfinance as yf

    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    out: dict[str, pd.DataFrame] = {}
    for t in tickers or DEFAULT_TICKERS:
        f = cache / f"{t}.csv"
        if not f.exists():
            hist = yf.Ticker(t).history(start=start, end=end, auto_adjust=True)
            if hist.empty:
                raise DataValidationError(f"{t}: provider returned no data")
            hist.index.name = "Date"
            hist[REQUIRED].to_csv(f)
        out[t] = load_csv(f)
    return out
