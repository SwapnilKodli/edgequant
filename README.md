# EdgeQuant

Adaptive, resource-aware edge inference for quantitative market analytics.

EdgeQuant is the Edge AI subsystem built on top of QRP (the Quantitative Research
Platform). QRP is the central research engine. EdgeQuant asks one question:

> Can adaptive, resource-aware edge inference reduce computation and communication
> in market analytics while keeping regime-classification quality acceptable?

## Results at a glance

The checked-in laptop experiment under CPU stress reports the following means across runs ([results](results_paper/summary.csv)). End-to-end latency includes simulated networking.

| Architecture | Macro F1 (covered) | Mean p95 latency | Bytes per inference |
|---|---:|---:|---:|
| Centralized | 0.301 | 112.01 ms | 72.00 |
| Edge-only | 0.297 | 6.06 ms | 16.00 |
| Adaptive | 0.297 | 3.47 ms | 16.07 |

The adaptive approach reduces latency and communication under this condition with a modest difference in classification quality. Absolute F1 scores are low; these results do not demonstrate profitable trading or production readiness. The [Android experiment](results_phone/summary.csv) is separate; its centralized run uses a smaller sample.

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

## Publication boundaries

Review market-data redistribution terms and academic publication rights before public release. Preserve reproducible download instructions and permitted aggregate results; inspect all branches and historical commits for sensitive material.

## Limits

* Regimes are approximations from price history, not objective market states.
* The strategy check is a simple regime filter with 5 bps costs. It is not evidence
  that any strategy is profitable.
* Laptop results are not phone results. The Android run (ONNX Runtime Web in the
  phone's browser, laptop as the central server over Wi-Fi) is reported separately.

## Android experiment (ONNX Runtime Web)

```bash
uv run python experiments/export_web.py          # browser-safe models + test data -> phone/models/
mkdir -p phone/ort && for f in ort.min.js ort-wasm-simd-threaded.wasm ort-wasm-simd-threaded.mjs; do
  curl -sfL -o phone/ort/$f https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/$f; done
uv run python experiments/phone_server.py        # laptop = central server, loopback only
adb reverse tcp:8000 tcp:8000                    # phone reaches it over wireless debugging
# On the phone, open http://localhost:8000/index.html in Chrome and press Start.
uv run python experiments/analyze_device.py      # -> results_phone/summary.csv, paper/tables/device.tex
```

## Paper

`paper/edgequant.tex` (IEEE conference format) with `paper/refs.bib`. Tables in
`paper/tables/` are generated by `EDGEQUANT_OUT=results_paper uv run python
experiments/build_paper_tables.py` and `experiments/analyze_device.py`. Compile in
Overleaf or with pdflatex + bibtex.
