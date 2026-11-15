"""Prepare the Android (ONNX Runtime Web) experiment.

* Rebuilds the edge MLP as an ONNX graph of standard operators only (Sub, Div, MatMul,
  Add, Relu, Softmax) so it runs in the browser without the ai.onnx.ml domain, and
  checks it against scikit-learn and the laptop's ONNX model.
* Quantizes it to INT8 the same way as the laptop experiment.
* Writes the test features, labels and the frozen router threshold for the phone.

Run after run_all.py: uv run python experiments/export_web.py
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from edgequant import models  # noqa: E402
from edgequant.features import FEATURES  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_all import build_dataset, xy  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / os.environ.get("EDGEQUANT_OUT", "results")
WEB = ROOT / "phone" / "models"


def mlp_to_onnx(pipe, path: Path) -> Path:
    sc, mlp = pipe.named_steps["scale"], pipe.named_steps["mlp"]
    inits = [numpy_helper.from_array(sc.mean_.astype(np.float32), "mean"),
             numpy_helper.from_array(sc.scale_.astype(np.float32), "scale")]
    nodes = [helper.make_node("Sub", ["input", "mean"], ["c"]), helper.make_node("Div", ["c", "scale"], ["h0"])]
    h = "h0"
    for i, (w, b) in enumerate(zip(mlp.coefs_, mlp.intercepts_)):
        inits += [numpy_helper.from_array(w.astype(np.float32), f"W{i}"),
                  numpy_helper.from_array(b.astype(np.float32), f"B{i}")]
        nodes += [helper.make_node("MatMul", [h, f"W{i}"], [f"m{i}"]), helper.make_node("Add", [f"m{i}", f"B{i}"], [f"a{i}"])]
        last = i == len(mlp.coefs_) - 1
        if not last:
            nodes.append(helper.make_node("Relu", [f"a{i}"], [f"h{i + 1}"]))
            h = f"h{i + 1}"
    nodes.append(helper.make_node("Softmax", [f"a{len(mlp.coefs_) - 1}"], ["probabilities"], axis=1))
    graph = helper.make_graph(
        nodes, "edge_mlp",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, [None, len(FEATURES)])],
        [helper.make_tensor_value_info("probabilities", TensorProto.FLOAT, [None, mlp.n_outputs_])],
        inits)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = 8
    onnx.checker.check_model(model)
    path.parent.mkdir(parents=True, exist_ok=True)
    onnx.save(model, path)
    return path


def main() -> None:
    ds, _ = build_dataset()
    xtr, ytr = xy(ds["train"])
    xte, yte = xy(ds["test"])
    edge = models.train_edge(xtr, ytr)  # same data and seed as run_all -> same model
    p32 = mlp_to_onnx(edge, WEB / "edge_fp32.onnx")
    p8 = models.quantize_int8(p32, WEB / "edge_int8.onnx")

    s = ort.InferenceSession(str(p32), providers=["CPUExecutionProvider"])
    web_p = s.run(None, {"input": xte})[0]
    sk_p = edge.predict_proba(xte)
    lap = ort.InferenceSession(str(ROOT / "artifacts" / "edge_fp32.onnx"), providers=["CPUExecutionProvider"])
    lap_p = lap.run(None, {"input": xte})[1]
    check = {
        "max_abs_diff_vs_sklearn": float(np.abs(web_p - sk_p).max()),
        "argmax_agreement_vs_laptop_onnx": float((web_p.argmax(1) == lap_p.argmax(1)).mean()),
        "size_kb_fp32": p32.stat().st_size / 1024, "size_kb_int8": p8.stat().st_size / 1024,
    }
    assert check["argmax_agreement_vs_laptop_onnx"] == 1.0, check
    meta = json.loads((RES / "meta.json").read_text())
    (WEB / "test.json").write_text(json.dumps({
        "features": FEATURES, "x": np.round(xte, 7).tolist(), "y": yte.tolist(),
        "tau": meta["policy"]["tau"], "check": check}))
    print(json.dumps(check, indent=2))


if __name__ == "__main__":
    main()
