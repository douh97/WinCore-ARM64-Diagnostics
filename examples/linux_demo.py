"""Measure this Linux thread only. No VM or JIT is involved."""
import os
import time
from pathlib import Path

print("duration_ms,rss_mib,jit_used_mib,jit_capacity_mib,cpu0_pct")
pagesize = os.sysconf("SC_PAGE_SIZE")
for i in range(8):
    start = time.monotonic_ns()
    cpu = time.thread_time_ns()
    data = bytearray((i + 1) * 1024 * 1024)
    if i % 2:
        time.sleep(0.05)
    else:
        while time.monotonic_ns() - start < 50_000_000:
            sum(range(500))
    used = time.thread_time_ns() - cpu
    duration = time.monotonic_ns() - start
    pages = int(Path("/proc/self/statm").read_text().split()[1])
    print(f"{duration/1e6:.3f},{pages*pagesize/2**20:.3f},,,{min(100,100*used/duration):.3f}")
