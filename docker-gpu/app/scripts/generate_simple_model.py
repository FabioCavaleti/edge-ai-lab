# Build a simple MatMul ONNX model for the docker-gpu chapter.
import argparse
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper

parser = argparse.ArgumentParser(description="")
parser.add_argument("--output", type=str, default="./models/tiny_matmul.onnx")
args = parser.parse_args()
output_path = Path(args.output)
output_path.parent.mkdir(parents=True, exist_ok=True)

rng = np.random.default_rng(seed=42)
W = rng.random((256, 256)).astype(np.float32)
graph = helper.make_graph(
    nodes=[helper.make_node("MatMul", ["input", "W"], ["output"])],
    name="tiny_matmul",
    inputs=[helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 256, 256])],
    outputs=[helper.make_tensor_value_info("output", TensorProto.FLOAT, [1, 256, 256])],
    initializer=[helper.make_tensor("W", TensorProto.FLOAT, W.shape, W.flatten())],
)
model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
model.ir_version = 12  # Cap for onnxruntime-gpu from Ultralytics.
onnx.checker.check_model(model)
onnx.save(model, str(output_path))
print("saved tiny_matmul.onnx")
