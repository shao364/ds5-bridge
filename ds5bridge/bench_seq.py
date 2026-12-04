"""Is the report rate limited by us or by the controller?  Check seq gaps."""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from hid_backend import DualSenseDevice, enumerate_hid_devices  # noqa: E402
from protocol import FEAT_SENSOR_ENABLE, FEAT_SENSOR_LEN  # noqa: E402

target = [d for d in enumerate_hid_devices() if d.is_dualsense][0]


def measure(dev, seconds=2.0, label=""):
    n = 0
    seqs = []
    t0 = time.time()
    while time.time() - t0 < seconds:
        raw = dev.read_report(timeout_ms=200)
        if raw and raw[0] == 0x01:
            n += 1
            seqs.append(raw[7])
    gaps = sum(1 for a, b in zip(seqs, seqs[1:]) if (b - a) & 0xFF not in (1,))
    span = (seqs[-1] - seqs[0]) & 0xFF if seqs else 0
    print(f"{label}: {n} reports in {seconds}s = {n/seconds:.0f}/s   "
          f"seq span={span}  seq_gaps={gaps}")
    return n


dev = DualSenseDevice(target).open()
try:
    measure(dev, 2.0, "sensors OFF")
    sensor = bytearray(FEAT_SENSOR_LEN)
    sensor[0] = FEAT_SENSOR_ENABLE
    sensor[1] = 0x02
    dev.set_feature(bytes(sensor))
    time.sleep(0.5)
    measure(dev, 2.0, "sensors ON ")
    measure(dev, 2.0, "sensors ON (2)")
finally:
    dev.close()
