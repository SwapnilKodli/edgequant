"""Model training and ONNX export.

Three regime models, deliberately different in size:

* ``edge_fp32`` - a small neural network (MLP), the default on-device model.
* ``edge_int8`` - the same network with weights quantized to 8-bit integers.
* ``central``   - a 300-tree random forest, the larger "reference" model that
  lives on the central server.

Plus an Isolation Forest anomaly detector. Training happens here only; inference
code never imports scikit-learn, just ONNX Runtime.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from onnxruntime.quantization import QuantType, quantize_dynamic
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

SEED = 7


def train_edge(x: np.ndarray, y: np.ndarray, seed: int = SEED) -> Pipeline:
    return Pipeline(
        [
            ("scale", StandardScaler()),
            ("mlp", MLPClassifier(hidden_layer_sizes=(32, 16), alpha=1e-3, max_iter=400, random_state=seed)),
        ]
    ).fit(x, y)


def train_central(x: np.ndarray, y: np.ndarray, seed: int = SEED) -> Pipeline:
    rf = RandomForestClassifier(
        n_estimators=300,
        max_depth=12,
        min_samples_leaf=20,
        class_weight="balanced_subsample",
        n_jobs=-1,
        random_state=seed,
    )
    return Pipeline([("scale", StandardScaler()), ("rf", rf)]).fit(x, y)


def train_anomaly(x: np.ndarray, seed: int = SEED) -> Pipeline:
    iso = IsolationForest(n_estimators=100, contamination=0.02, random_state=seed)
    return Pipeline([("scale", StandardScaler()), ("iso", iso)]).fit(x)


def export_onnx(model: Pipeline, n_features: int, path: Path) -> Path:
    est = model.steps[-1][1]
    options = {id(est): {"zipmap": False}} if hasattr(est, "predict_proba") else None
    target = {"": 17, "ai.onnx.ml": 3}
    onx = convert_sklearn(
        model,
        initial_types=[("input", FloatTensorType([None, n_features]))],
        options=options,
        target_opset=target,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(onx.SerializeToString())
    return path


def quantize_int8(fp32_path: Path, int8_path: Path) -> Path:
    """Dynamic INT8 quantization of the network's weight matrices."""
    quantize_dynamic(str(fp32_path), str(int8_path), weight_type=QuantType.QInt8)
    return int8_path
