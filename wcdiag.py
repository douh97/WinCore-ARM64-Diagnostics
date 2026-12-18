"""Summarize VM sample intervals without collecting or forwarding raw logs."""
import argparse
import csv
import json
import math
import sys

VERSION = "1.2.0"
HEADER = "duration_ms,rss_mib,jit_used_mib,jit_capacity_mib"


def number(value, lower=0, upper=1e12):
    x = float(value)
    if not lower <= x <= upper:
        raise ValueError
    return x


def analyze(stream, rss_limit=None):
    rows = csv.reader(stream, strict=True)
    header = next(rows, [])
    n = len(header) - 4
    if not 1 <= n <= 256 or header != HEADER.split(",") + [
        f"cpu{i}_pct" for i in range(n)
    ]:
        raise ValueError("expected v1 CSV header with 1 to 256 ordered CPUs")
    if rss_limit is not None:
        rss_limit = number(rss_limit, 1e-6)
    busy = [0.0] * n
    elapsed = peak = uneven = over = covered = high = 0.0
    peak_jit = None
    samples = 0
    for row in rows:
        try:
            if len(row) != len(header):
                raise ValueError
            dt = number(row[0], 1e-6)
            rss = number(row[1])
            cpu = [number(v, 0, 100) for v in row[4:]]
            if row[2:4] != ["", ""]:
                capacity = number(row[3], 1e-6)
                pct = 100 * (number(row[2], 0, capacity) / capacity)
                peak_jit = max(peak_jit or 0, pct)
                covered += dt
                if pct >= 90:
                    high += dt
        except ValueError:
            raise ValueError(f"invalid sample ending on line {rows.line_num}") from None
        samples += 1
        elapsed += dt
        peak = max(peak, rss)
        if rss_limit is not None and rss >= rss_limit:
            over += dt
        if max(cpu) - min(cpu) >= 50:
            uneven += dt
        for i, value in enumerate(cpu):
            busy[i] += dt * value
    if not samples or not math.isfinite(elapsed):
        raise ValueError("expected at least one valid interval")
    return dict(
        samples=samples, duration_ms=elapsed,
        cpu_mean_pct=[round(x / elapsed, 3) for x in busy],
        busy_cores=round(sum(busy) / elapsed / 100, 4),
        cpu_gap_ge50pp_ms=uneven, rss_peak_mib=peak,
        rss_limit_mib=rss_limit, rss_at_limit_ms=over if rss_limit else None,
        jit_covered_ms=covered, jit_peak_pct=None if not covered else round(peak_jit, 3),
        jit_ge90_ms=high if covered else None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", help="v1 CSV file or - for stdin")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--rss-limit", type=float, metavar="MiB")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--dashboard", metavar="NEW.html", help="write standalone CSV viewer")
    args = parser.parse_args()
    if args.dashboard:
        if args.csv or args.json or args.rss_limit is not None:
            parser.error("--dashboard takes only an output path")
        from importlib.resources import files
        try:
            data = files("wcview").joinpath("dashboard.html").read_bytes()
            with open(args.dashboard, "xb") as out:
                out.write(data)
        except OSError:
            parser.error("cannot create dashboard. Choose a new writable path")
        return
    if args.csv is None:
        parser.error("provide a CSV path, - or --dashboard NEW.html")
    try:
        if args.csv == "-":
            result = analyze(sys.stdin, args.rss_limit)
        else:
            with open(args.csv, encoding="utf-8-sig", newline="") as stream:
                result = analyze(stream, args.rss_limit)
    except (OSError, ValueError, csv.Error):
        parser.error("cannot read input or invalid data/limit. Check the README schema.")
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    else:
        for key, value in result.items():
            print(f"{key:22} {'n/a' if value is None else value}")


if __name__ == "__main__":
    main()
