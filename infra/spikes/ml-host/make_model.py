"""Write a dummy ONNX model of about 150 MB for the T-INF-005 hosting spike.

Stands in for the planned INT8 CodeBERT (ML_ARCHITECTURE): one MatMul with a seeded random
float32 weight of 768 x 48_828 values (150.0 MB = 143 MiB). It carries no real weights or data.

Usage: python make_model.py <output.onnx>
"""

import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

HIDDEN = 768
OUTPUTS = 48_828  # 768 * 48_828 * 4 bytes ≈ 150 MB
SEED = 20261217


def build() -> onnx.ModelProto:
    rng = np.random.default_rng(SEED)
    weight = rng.standard_normal((HIDDEN, OUTPUTS), dtype=np.float32)
    graph = helper.make_graph(
        nodes=[helper.make_node("MatMul", ["input", "weight"], ["output"])],
        name="spike_dummy",
        inputs=[helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, HIDDEN])],
        outputs=[helper.make_tensor_value_info("output", TensorProto.FLOAT, [1, OUTPUTS])],
        initializer=[numpy_helper.from_array(weight, name="weight")],
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 21)])
    model.ir_version = 10
    onnx.checker.check_model(model)
    return model


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    onnx.save_model(build(), out)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
