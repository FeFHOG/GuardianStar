#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""台阶识别单帧推理（独立进程，运行完即退出以释放内存）

用法：python3 stairs_worker.py <model.onnx> <frame.rgb> <width> <height>
输出：一行整数 terrain（0=无台阶，1..5=检测到的地形类别）
"""
import sys

import numpy as np
import onnxruntime as ort


def main():
    model, frame_path = sys.argv[1], sys.argv[2]
    w, h = int(sys.argv[3]), int(sys.argv[4])
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1
    so.inter_op_num_threads = 1
    so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    so.log_severity_level = 3
    try:
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")
    except Exception:
        pass
    sess = ort.InferenceSession(model, sess_options=so, providers=["CPUExecutionProvider"])
    raw = np.fromfile(frame_path, dtype=np.uint8)
    rgb = raw.reshape(h, w, 3)
    try:
        import cv2
        img = cv2.resize(rgb, (1280, 720), interpolation=cv2.INTER_LINEAR)
    except Exception:
        from PIL import Image
        img = np.asarray(Image.fromarray(rgb).resize((1280, 720), Image.BILINEAR))
    out = sess.run(None, {"image": img[None, :, :, :]})
    terrain = int(out[1][0]) if len(out) > 1 and len(out[1]) else 0
    print(terrain, flush=True)


if __name__ == "__main__":
    main()
