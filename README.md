# WinCore ARM64 Diagnostics

See when a VM uses several cores, how high its resident memory climbs and when its JIT cache fills. Explore a CSV in your browser or capture CPU and RSS from one Linux process. The viewer runs offline.

[Download v1.2.0 (ZIP)](https://github.com/douh97/WinCore-ARM64-Diagnostics/archive/refs/tags/v1.2.0.zip) · [Release notes](https://github.com/douh97/WinCore-ARM64-Diagnostics/releases/latest) · [Help test on ARM64 Linux](https://github.com/douh97/WinCore-ARM64-Diagnostics/issues/1)

![Offline dashboard showing the synthetic two-vCPU demo with sample 26 selected](docs/trace.png)

## Try the viewer without Python

Extract the ZIP and open **wcview/dashboard.html** in a browser. The built-in demo starts automatically. Pick **JIT (%)** and move the slider to sample 27. The gap marks a missing measurement. Sample 28 has a value again.

| What you want to measure | Where to start |
| --- | --- |
| CPU and RSS of a Linux program | [Capture a host CSV](#from-a-running-program-to-a-chart) |
| vCPU balance and JIT occupancy | Open [examples/vm.csv](examples/vm.csv) in the viewer or [use the CLI](#try-a-trace-in-30-seconds) |
| Your own VM telemetry | [Export the expected columns](#export-your-own-data) |

The sampler and CLI use Python 3.9+ with the standard library. If you have an ARM64 Linux machine, [try the three-second demo and share your results](https://github.com/douh97/WinCore-ARM64-Diagnostics/issues/1). A short summary is enough.

## From a running program to a chart

Download the [latest release](https://github.com/douh97/WinCore-ARM64-Diagnostics/releases/latest), extract the source archive and open a terminal in its root folder. On Linux with Python 3.9+ and procfs, run

```sh
python3 -m wcview.sample --demo --out demo.csv
```

Open **wcview/dashboard.html** in a browser. Choose **Open CSV** and select **demo.csv**. Expect 12 observations over about three seconds. The demo alternates CPU work with sleep, so the process CPU plot should rise and fall. Actual values depend on scheduling. JIT stays unavailable.

To measure a running program you own, replace 12345 with its PID before starting the capture.

```sh
python3 -m wcview.sample --pid 12345 --count 30 --interval-ms 500 --out capture.csv
```

After installation, `wcsample` replaces `python3 -m wcview.sample`. The output is a **host CSV for the viewer**. The `wcdiag` analysis command expects a VM CSV.

- Use a new filename. Existing files are preserved. An interrupted or failed run returns a nonzero exit code and can leave an empty or partial CSV.
- The sampler opens one Linux procfs process directory owned by your effective user and reads its stat counters. It checks the start time across observations. It records no PID, arguments, paths or process name in the CSV.
- CPU uses the change in user and system ticks divided by actual elapsed time. It covers all threads of one process and excludes child processes. Short intervals amplify clock rounding. Try 500–1000 ms for steadier readings.
- RSS uses the kernel's approximate resident page count at each endpoint. Short memory spikes can be missed. Process totals do not identify vCPU threads or JIT allocation.
- Choose 1–100,000 samples and 50–60,000 ms between reads. No elevated permissions are needed. If access is denied, use the self-contained demo.
- On other platforms, try **Load demo** in the viewer or use the included CSV examples.

[Report a measurement problem](https://github.com/douh97/WinCore-ARM64-Diagnostics/issues/new?template=measurement.md) with synthetic data. Reports from ARM64 Linux are particularly useful.

## Interactive viewer · 1.2.0

Open [wcview/dashboard.html](wcview/dashboard.html) from the extracted release in a browser. Start with **Load demo** or choose **Open CSV** to inspect your own data. Select a metric and tap a sample or use the arrow keys on the slider. No server, third-party scripts or network connection required.

If installed from a wheel, run `wcdiag --dashboard viewer.html` to create the same standalone page. This command refuses to overwrite an existing file.

The viewer accepts plain numeric CSV with no quoted fields, up to 8 MiB and 100,000 samples. It supports the VM format below and a viewer-only [host example](examples/host.csv) with this header

```csv
process_cpu_pct,rss_mib,jit_used_mib,jit_capacity_mib
250,100,12,24
```

In host mode, 250% means 2.5 busy cores across the process. The CPU mean gives every observation equal weight. In VM mode, the CPU card sums vCPU utilization and weights it by duration. Both charts space samples equally by index. The RSS card shows the largest sampled value. JIT coverage counts observations with data. Missing JIT measurements break the line. An invalid import keeps the previous trace visible and displays an error.

The HTML page does not persist data. Keep your CSV private. The built-in viewer demo and bundled CSV files are synthetic. Optional browser checks use Playwright with Chromium. Run `python3 tests/viewer_check.py` with Playwright's browser installed or set CHROMIUM to a local executable path.

## Try a trace in 30 seconds

From the repository root, run

```sh
python3 wcdiag.py examples/vm.csv --rss-limit 512
python3 wcdiag.py examples/vm.csv --rss-limit 512 --json
```

The [synthetic example](examples/vm.csv) covers half a second. Its two vCPUs average 40% and 56%, equivalent to 0.96 busy cores. The JIT cache reaches 90% for 300 ms. The final 100 ms have no JIT data, so coverage is 400 ms. Compare with the [expected JSON](examples/expected.json).

For a real measurement on Linux, run

```sh
python3 examples/linux_demo.py | python3 wcdiag.py -
```

The demo alternates computation and sleep. It records thread CPU time divided by elapsed time, capped at 100% for clock skew, and approximate process RSS from /proc/self/statm. The single CPU column represents the demo thread. No guest or JIT runs in this example.

## Export your own data

Convert your measurements to UTF-8 CSV using this exact header pattern. Native emulator logs need a separate exporter.

```csv
duration_ms,rss_mib,jit_used_mib,jit_capacity_mib,cpu0_pct,cpu1_pct
100,400,40,100,100,0
300,512,,,20,80
```

| Field | Meaning |
| --- | --- |
| duration_ms | Elapsed milliseconds for a non-overlapping interval |
| rss_mib | Host process resident memory in MiB, sampled for that interval |
| jit_used_mib, jit_capacity_mib | Used and total cache in MiB. Leave both empty if unavailable |
| cpuN_pct | Interval utilization from 0 to 100 for each vCPU, numbered consecutively from 0 |

Use 1–256 CPU columns with a fixed mapping per file. Use decimal points and finite values up to 10¹². Duration, capacity and the optional RSS limit must be at least 0.000001. RSS and cache use must be nonnegative and cache use cannot exceed capacity. Invalid input exits with status 2. File input accepts a UTF-8 BOM.

## Interpret the results

- CPU means weight each interval by duration. Busy cores sum the unrounded means divided by 100.
- cpu_gap_ge50pp_ms counts time with at least 50 percentage points between the busiest and least busy CPU. A serial workload can cause this even on a healthy system.
- rss_peak_mib reports the largest observed RSS. rss_at_limit_ms sums intervals at or above the supplied limit. This measures host memory, not guest free RAM.
- jit_peak_pct and jit_ge90_ms use each interval's capacity. Missing observations contribute no time to jit_covered_ms. Unavailable metrics appear as null in JSON.

Threshold durations are estimates that treat each sample as representative of its interval. These signals alone cannot establish contention, eviction or a cause of slowdown. The analyzer reads one row at a time and sends no telemetry.

## Install and contribute

Optionally run `python3 -m pip install .` to install the `wcdiag` command. Run `python3 -m unittest discover -s tests -v` before submitting a change. Include a small synthetic trace and expected results with bug reports. Keep private logs, identifiers and credentials out of issues and pull requests.

## Release 1.0.0

Initial CSV schema, duration-weighted summaries, text and JSON output, Linux measurement example and regression tests. Released under the [MIT License](LICENSE).
