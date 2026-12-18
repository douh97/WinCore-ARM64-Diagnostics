"""Record aggregate CPU and sampled RSS for one same-user Linux process."""
import argparse
import csv
import os
import sys
import time

HEADER = ("process_cpu_pct", "rss_mib", "jit_used_mib", "jit_capacity_mib")


def parse_stat(raw):
    # The comm field can contain spaces, closing parentheses and newlines.
    end = raw.rfind(b")")
    fields = raw[end + 1:].split()
    if end < 0 or len(fields) < 22 or fields[0] in (b"Z", b"X", b"x"):
        raise ValueError("process exited or stat data incomplete")
    # Linux fields 14, 15, 22 and 24, with field 3 at index zero.
    ticks = int(fields[11]) + int(fields[12])
    start, pages = int(fields[19]), int(fields[21])
    if min(ticks, start, pages) < 0:
        raise ValueError("invalid counters")
    return ticks, start, pages


def snapshot(directory):
    if os.fstat(directory).st_uid != os.geteuid():
        raise PermissionError("different process owner")
    with os.fdopen(os.open("stat", os.O_RDONLY, dir_fd=directory), "rb") as stream:
        raw = stream.read()
        stamp = time.monotonic_ns()
    return (stamp, *parse_stat(raw))


def interval(before, after, hz, page_bytes):
    t0, ticks0, start0, _ = before
    t1, ticks1, start1, pages = after
    if start0 != start1 or ticks1 < ticks0 or t1 <= t0:
        raise ValueError("discontinuous sample")
    cpu = 100 * (ticks1 - ticks0) * 1e9 / ((t1 - t0) * hz)
    return (f"{cpu:.3f}", f"{pages * page_bytes / 2**20:.3f}", "", "")


def record(pid, count, seconds, demo, output):
    hz, size = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
    directory = os.open(f"/proc/{pid}", os.O_RDONLY | os.O_DIRECTORY)
    try:
        previous = snapshot(directory)
        writer = csv.writer(output, lineterminator="\n")
        for i in range(count):
            if demo and i % 2 == 0:
                until = time.monotonic() + seconds
                while time.monotonic() < until:
                    sum(range(500))
            else:
                time.sleep(seconds)
            current = snapshot(directory)
            row = interval(previous, current, hz, size)
            if not i:
                writer.writerow(HEADER)
            writer.writerow(row)
            output.flush()
            previous = current
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pid", type=int, help="PID of a process you own")
    source.add_argument("--demo", action="store_true", help="measure this sampler during alternating CPU work and sleep")
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--interval-ms", type=int, default=250)
    parser.add_argument("--out", required=True, help="new CSV path")
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("sampling requires Linux with procfs")
    if not args.demo and not 1 <= args.pid <= 2147483647:
        parser.error("expected a positive PID up to 2147483647")
    if not 1 <= args.count <= 100000 or not 50 <= args.interval_ms <= 60000:
        parser.error("count must be 1..100000 and interval 50..60000 ms")
    try:
        with open(args.out, "x", encoding="ascii", newline="") as output:
            record(os.getpid() if args.demo else args.pid, args.count,
                   args.interval_ms / 1000, args.demo, output)
    except FileExistsError:
        parser.error("output already exists. Choose a new filename")
    except (OSError, ValueError, KeyboardInterrupt):
        parser.error("capture failed or interrupted. Check process, ownership, procfs and output path. Output may be partial or empty")


if __name__ == "__main__":
    main()
