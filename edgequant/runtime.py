"""Edge runtime: ONNX inference, resource monitoring, network model, offline queue
and the four inference architectures compared in the experiment.

What is measured and what is simulated is kept apart in every record:

* ``compute_ms`` is wall-clock time of real ONNX Runtime inference on this machine.
* ``network_ms`` is a *simulated* round trip to the central server (seeded jitter),
  because the laptop experiment has no real WAN. It is reported separately.
* Memory pressure in the ``mem_constrained`` condition is a simulated budget;
  CPU pressure in ``cpu_stress`` is real load from busy background processes.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import onnxruntime as ort
import psutil

# Payload sizes for the communication-volume metric.
FEATURE_BYTES_PER_VALUE = 4  # float32
RESULT_BYTES = 16  # regime id + confidence + timestamp + flags, packed


class OnnxModel:
    """An ONNX model plus its on-disk size, timed on every call."""

    def __init__(self, path: Path, threads: int = 1) -> None:
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        self.path = path
        self.name = path.stem
        self.size_bytes = path.stat().st_size
        self.session = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        self.outputs = [o.name for o in self.session.get_outputs()]

    def run(self, x: np.ndarray) -> tuple[list[np.ndarray], float]:
        t0 = time.perf_counter()
        out = self.session.run(None, {self.input: x.astype(np.float32, copy=False)})
        return out, (time.perf_counter() - t0) * 1000.0

    def proba(self, x: np.ndarray) -> tuple[np.ndarray, float]:
        out, ms = self.run(x)
        return np.asarray(out[1]), ms

    def anomaly_score(self, x: np.ndarray) -> tuple[float, float]:
        """Isolation Forest via ONNX: outputs are (label, score); label -1 means anomaly."""
        out, ms = self.run(x)
        return float(np.asarray(out[1]).ravel()[0]), ms


@dataclass
class NetworkSim:
    """Simulated link to the central server. Outages follow a fixed schedule."""

    rtt_ms: float = 60.0
    jitter_sigma: float = 0.35
    outage_every: int = 0  # 0 = never down
    outage_len: int = 0
    seed: int = 0
    rng: np.random.Generator = field(init=False)

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(self.seed)

    def up(self, step: int) -> bool:
        if not self.outage_every:
            return True
        return (step % self.outage_every) >= self.outage_len

    def round_trip(self) -> float:
        return float(self.rtt_ms * self.rng.lognormal(0.0, self.jitter_sigma))


@dataclass
class Condition:
    name: str
    cpu_busy_procs: int = 0  # real background CPU load
    simulated_mem_avail_mb: float | None = None  # None = read the real value
    network: NetworkSim = field(default_factory=NetworkSim)


class ResourceMonitor:
    """Reads system CPU and memory every ``poll_every`` calls and caches the reading.

    Polling is not free (a system-memory read costs milliseconds on Windows), so the
    router pays for it: :meth:`sample` returns the time it spent, and the adaptive
    architecture adds that time to its measured latency.
    """

    def __init__(self, simulated_mem_avail_mb: float | None = None, poll_every: int = 50) -> None:
        self.sim_mem = simulated_mem_avail_mb
        self.poll_every = poll_every
        self.proc = psutil.Process()
        psutil.cpu_percent(interval=None)
        self.peak_rss_mb = 0.0
        self.calls = 0
        self.cached = (0.0, float("inf"))

    def sample(self) -> tuple[float, float, float]:
        """Return (cpu %, available MB, milliseconds spent polling on this call)."""
        self.calls += 1
        if (self.calls - 1) % self.poll_every:
            return (*self.cached, 0.0)
        t0 = time.perf_counter()
        cpu = psutil.cpu_percent(interval=None)
        mem = self.sim_mem if self.sim_mem is not None else psutil.virtual_memory().available / 2**20
        self.cached = (cpu, mem)
        return cpu, mem, (time.perf_counter() - t0) * 1000.0

    def record_rss(self) -> None:
        self.peak_rss_mb = max(self.peak_rss_mb, self.proc.memory_info().rss / 2**20)


@dataclass
class Policy:
    """Adaptive-router settings. Fitted on validation data, then frozen for test."""

    tau: float = 0.5  # escalate when edge confidence is below this
    cpu_high: float = 85.0  # % system CPU that counts as pressure
    mem_low_mb: float = 512.0  # available memory below this counts as pressure
    latency_budget_ms: float = 5.0  # a slower-than-budget edge call counts as pressure
    zscore_alert: float = 4.0  # edge anomaly pre-screen threshold
    # Ablation switches: each turns off one rule of the adaptive router.
    gate_anomaly: bool = True  # False = run the anomaly model on every input
    allow_int8: bool = True  # False = never switch to the INT8 model
    allow_escalation: bool = True  # False = never send low-confidence inputs to the server


@dataclass
class Models:
    edge_fp32: OnnxModel
    edge_int8: OnnxModel
    central: OnnxModel
    anomaly: OnnxModel


@dataclass
class Record:
    step: int
    pred: int | None  # None = no regime result was available
    conf: float
    model: str
    where: str  # "edge", "central" or "none"
    compute_ms: float
    network_ms: float
    bytes_sent: int
    net_up: bool
    pressure: bool
    escalated: bool
    queued: bool
    anomaly_run: bool
    anomaly_flag: bool
    reason: str


def zscore_screen(x_raw: np.ndarray, vol20_idx: int, ret_idx: int, volz_idx: int, thr: float) -> bool:
    """Cheap anomaly pre-screen: a daily return or volume far outside its recent range."""
    vol = max(float(x_raw[0, vol20_idx]), 1e-6)
    return abs(float(x_raw[0, ret_idx]) / vol) > thr or abs(float(x_raw[0, volz_idx])) > thr


class Runner:
    """Replays the test stream through one architecture under one condition."""

    def __init__(self, models: Models, policy: Policy, cond: Condition, idx: dict[str, int]) -> None:
        self.m, self.p, self.c, self.idx = models, policy, cond, idx
        self.monitor = ResourceMonitor(cond.simulated_mem_avail_mb)
        self.queue: deque[int] = deque()
        self.synced_bytes = 0
        self.n_features = len(idx)
        self.last_edge_ms = 0.0

    # -- helpers -------------------------------------------------------------
    def _feat_bytes(self) -> int:
        return self.n_features * FEATURE_BYTES_PER_VALUE

    def _screen(self, x: np.ndarray) -> bool:
        i = self.idx
        return zscore_screen(x, i["vol20"], i["ret1"], i["volume_z"], self.p.zscore_alert)

    def _flush(self, up: bool) -> int:
        """Send queued items once the link is back; returns bytes sent now.

        The queue holds payload sizes: a compact result (``RESULT_BYTES``) for routine
        output, or result plus features for an input queued for central audit.
        """
        if not up or not self.queue:
            return 0
        sent = sum(self.queue)
        self.queue.clear()
        self.synced_bytes += sent
        return sent

    # -- architectures -------------------------------------------------------
    def step_centralized(self, s: int, x: np.ndarray) -> Record:
        up = self.c.network.up(s)
        if not up:
            return Record(s, None, 0.0, "-", "none", 0.0, 0.0, 0, up, False, False, False, False, False, "network down: no result")
        p, ms = self.m.central.proba(x)
        a, ams = self.m.anomaly.anomaly_score(x)
        net = self.c.network.round_trip()
        return Record(s, int(p.argmax()), float(p.max()), self.m.central.name, "central", ms + ams, net,
                      self._feat_bytes() + RESULT_BYTES, up, False, False, False, True, a < 0, "all inference central")

    def step_edge_only(self, s: int, x: np.ndarray) -> Record:
        up = self.c.network.up(s)
        p, ms = self.m.edge_fp32.proba(x)
        a, ams = self.m.anomaly.anomaly_score(x)
        self.queue.append(RESULT_BYTES)
        sent = self._flush(up)
        return Record(s, int(p.argmax()), float(p.max()), self.m.edge_fp32.name, "edge", ms + ams, 0.0, sent,
                      up, False, False, not up, True, a < 0, "all inference on device")

    def step_fixed_hybrid(self, s: int, x: np.ndarray) -> Record:
        up = self.c.network.up(s)
        p, ms = self.m.edge_fp32.proba(x)
        if up:
            a, ams = self.m.anomaly.anomaly_score(x)
            net = self.c.network.round_trip()
            return Record(s, int(p.argmax()), float(p.max()), self.m.edge_fp32.name, "edge", ms + ams, net,
                          self._feat_bytes() + RESULT_BYTES, up, False, False, False, True, a < 0,
                          "fixed rule: regime on device, anomaly central")
        return Record(s, int(p.argmax()), float(p.max()), self.m.edge_fp32.name, "edge", ms, 0.0, 0, up,
                      False, False, False, False, False, "fixed rule: anomaly skipped (network down)")

    def step_adaptive(self, s: int, x: np.ndarray) -> Record:
        up = self.c.network.up(s)
        cpu, mem, poll_ms = self.monitor.sample()
        why = []
        if cpu > self.p.cpu_high:
            why.append(f"CPU {cpu:.0f}%")
        if mem < self.p.mem_low_mb:
            why.append(f"memory {mem:.0f} MB")
        if self.last_edge_ms > self.p.latency_budget_ms:
            why.append(f"last call {self.last_edge_ms:.1f} ms")
        pressure = bool(why)
        model = self.m.edge_int8 if pressure and self.p.allow_int8 else self.m.edge_fp32
        p, ms = model.proba(x)
        self.last_edge_ms = ms
        ms += poll_ms  # the router's own monitoring cost counts against it
        conf = float(p.max())
        pred, where, net, sent, esc, queued = int(p.argmax()), "edge", 0.0, 0, False, False
        reason = f"pressure ({', '.join(why)}) -> {'INT8' if self.p.allow_int8 else 'FP32 (INT8 off)'}" if pressure else "normal -> FP32"
        if conf < self.p.tau and self.p.allow_escalation:
            if up:
                pc, cms = self.m.central.proba(x)
                ms += cms
                net = self.c.network.round_trip()
                sent = self._feat_bytes() + RESULT_BYTES
                pred, conf, where, esc = int(pc.argmax()), float(pc.max()), "central", True
                reason += f"; confidence {float(p.max()):.2f} < {self.p.tau:.2f} -> central"
            else:
                self.queue.append(self._feat_bytes())  # features for later central audit
                queued = True
                reason += "; low confidence but offline -> keep local, queue for audit"
        if where == "edge":
            self.queue.append(RESULT_BYTES)  # every edge result is reported, as in B
        sent += self._flush(up)
        flag = self._screen(x)
        a_run, a_flag = False, False
        if flag or pred == 1 or not self.p.gate_anomaly:  # 1 = HIGH_VOL
            a, ams = self.m.anomaly.anomaly_score(x)
            ms += ams
            a_run, a_flag = True, a < 0
            reason += "; screen tripped -> anomaly model"
        return Record(s, pred, conf, model.name if where == "edge" else self.m.central.name, where, ms, net,
                      sent, up, pressure, esc, queued, a_run, a_flag, reason)

    def run(self, arch: str, x_all: np.ndarray) -> list[Record]:
        """Replay every row of ``x_all`` (raw features; scaling lives inside the ONNX graphs)."""
        fn = {
            "A_centralized": self.step_centralized,
            "B_edge_only": self.step_edge_only,
            "C_fixed_hybrid": self.step_fixed_hybrid,
        }.get(arch, self.step_adaptive)  # D_adaptive and its ablations
        out = []
        for s in range(len(x_all)):
            out.append(fn(s, x_all[s : s + 1]))
            if s % 200 == 0:
                self.monitor.record_rss()  # same memory sampling for every architecture, untimed
        self.monitor.record_rss()
        tail = self._flush(True)  # end of replay: everything left syncs
        if out and tail:
            out[-1].bytes_sent += tail
        return out
