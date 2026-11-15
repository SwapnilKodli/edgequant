# EdgeQuant

Adaptive, resource-aware edge inference for quantitative market analytics.

EdgeQuant is the Edge AI subsystem built on top of QRP (the Quantitative Research
Platform). QRP is the central research engine. EdgeQuant asks one question:

> Can adaptive, resource-aware edge inference reduce computation and communication
> in market analytics while keeping regime-classification quality acceptable?

## What it does

1. Downloads daily data for five ETFs (SPY, QQQ, IWM, GLD, TLT), 2007–2025, and validates it.
2. Builds 14 backward-looking features (no feature at day *t* uses data after *t*).
3. Labels the market regime of the **next 10 days**: stable, high volatility,
   trending up, trending down or sideways. Thresholds come from training data only.
4. Splits by time (train ≤ 2017, validation 2018–2020, test 2021–2025), purging the
   10-day label window plus a 5-day embargo at each boundary.
5. Trains three regime models and exports them to ONNX:
   * `edge_fp32`: a small neural network (MLP), the on-device default;
   * `edge_int8`: the same network quantized to 8-bit;
   * `central_rf`: a 300-tree random forest on the central server.

   It also trains an Isolation Forest anomaly detector.
6. Replays the test period through four architectures under four conditions.

| Architecture | Behaviour |
|---|---|
| A. Centralized | Every row is sent to the server (random forest and anomaly model). Gives no result while offline. |
| B. Edge-only | Everything runs on the device (FP32 network and anomaly model). Results sync later. |
| C. Fixed hybrid | Regime on the device, anomaly detection on the server, by a fixed rule. |
| D. Adaptive (proposed) | Picks FP32 or INT8 based on CPU, memory and latency. Escalates low-confidence rows to the server when online, and queues them when offline. Runs the anomaly model only when a cheap screen trips. |

Conditions: `normal`, `cpu_stress` (real background load on every core),
`mem_constrained` (simulated 256 MB available), `network_outage` (link down for 50 of
every 200 steps).

## Measured vs simulated

| Measured on this machine | Simulated |
|---|---|
| ONNX Runtime inference latency, CPU stress, peak memory, model size, accuracy and F1 | Network round trip (60 ms median, seeded jitter), the outage schedule, the memory budget |

Simulated values are stored in separate fields (`network_ms` vs `compute_ms`) and are
never mixed into a measured number without being labelled.

## Run

```bash
uv sync
uv run pytest
uv run python experiments/run_all.py
uv run python experiments/build_dashboard.py
uv run python experiments/build_ppt.py
```

**Windows without the Visual C++ Redistributable.** ONNX Runtime needs
`MSVCP140_1.dll`. Either install Microsoft's VC++ Redistributable (x64) or, inside
this project only:

```bash
uv pip install msvc-runtime
cp .venv/msvcp140*.dll .venv/vcruntime140*.dll .venv/Lib/site-packages/onnxruntime/capi/
```

ONNX Runtime is pinned to 1.20.1.

Results are written to `results/` (`summary.csv`, `runs.csv`, `meta.json`,
`decision_log.json`). Nothing in that folder is hand-edited.

## Limits

* Regimes are approximations from price history, not objective market states.
* The strategy check is a simple regime filter with 5 bps costs. It is not evidence
  that any strategy is profitable.
* Laptop results are not phone results. The Android run (ONNX Runtime Web in the
  phone's browser, laptop as the central server over Wi-Fi) is reported separately.
