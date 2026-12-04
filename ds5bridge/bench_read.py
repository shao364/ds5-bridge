"""Benchmark the HID read path."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hid_backend import DualSenseDevice, enumerate_hid_devices  # noqa: E402
from protocol import parse_input_report  # noqa: E402

target = [d for d in enumerate_hid_devices() if d.is_dualsense][0]
dev = DualSenseDevice(target).open()

# 1) raw read_report loop
n = 0
t0 = time.time()
while time.time() - t0 < 1.0:
    raw = dev.read_report(timeout_ms=100)
    if raw:
        n += 1
print(f"read_report          : {n} reports in 1s")

# 2) read + parse
n = 0
t0 = time.time()
while time.time() - t0 < 1.0:
    raw = dev.read_report(timeout_ms=100)
    if raw:
        parse_input_report(raw)
        n += 1
print(f"read_report + parse  : {n} reports in 1s")

# 3) measure the cost of a single read_report call
t0 = time.perf_counter()
for _ in range(200):
    dev.read_report(timeout_ms=100)
dt = (time.perf_counter() - t0) / 200
print(f"avg read_report cost : {dt * 1000:.3f} ms")

dev.close()
