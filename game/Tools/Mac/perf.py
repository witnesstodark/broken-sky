"""Measure the game's speed and memory on macOS and keep the result, so one change can be compared with the last.

    python3 game/Tools/Mac/perf.py --label baseline
    python3 game/Tools/Mac/perf.py --label "fewer shadows" --app ../BrokenSky-Mac-Development/Mac/BrokenSky.app
    python3 game/Tools/Mac/perf.py --history            the runs so far, one line each

It runs a test script that holds BSPerf lines (default Tools/Tests/l4_cost_low.txt: seven views of the valley on the
Low preset) through Tools/Mac/run_game.py, and meanwhile reads the game's memory and the Mac's swap every few seconds.
Each run adds a line to game/Saved/Perf/history.csv. Speed means little while the Mac swaps: read the swap column too.
"""
import argparse
import csv
import datetime
import re
import statistics
import subprocess
import sys
import threading
import time

import mac_engine

HISTORY = mac_engine.GAME / "Saved/Perf/history.csv"
FIELDS = ["when", "label", "commit", "build", "test", "size", "views", "median_fps", "worst_view_fps", "p95_ms", "game_ms", "render_ms",
          "gpu_ms", "peak_memory_gb", "swap_start_gb", "swap_peak_gb", "seconds", "ended_well"]
PERF = re.compile(r"BSPerf frames=(\d+) median_ms=([\d.]+) p95_ms=([\d.]+) worst_ms=([\d.]+) median_fps=([\d.]+) \| "
                  r"game_ms=([\d.]+) render_ms=([\d.]+) gpu_ms=([\d.]+)")
SIZES = {"K": 1 / 1048576, "M": 1 / 1024, "G": 1.0, "T": 1024.0}


def swap_gb():
    said = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    found = re.search(r"used = ([\d.]+)M", said)
    return float(found.group(1)) / 1024 if found else 0.0


def memory_gb(word):
    """The game's memory as Activity Monitor counts it (top's MEM), which a process's resident size is not while it swaps."""
    pids = subprocess.run(["pgrep", "-f", word], capture_output=True, text=True).stdout.split()
    most = 0.0
    for pid in pids:
        said = subprocess.run(["top", "-l", "1", "-pid", pid, "-stats", "mem"], capture_output=True, text=True).stdout
        found = re.findall(r"^([\d.]+)([KMGT])", said, re.MULTILINE)
        if found:
            most = max(most, float(found[-1][0]) * SIZES[found[-1][1]])
    return most


def watch(word, peaks, stop):
    while not stop.wait(4):
        peaks["memory"] = max(peaks["memory"], memory_gb(word))
        peaks["swap"] = max(peaks["swap"], swap_gb())


def show_history():
    if not HISTORY.is_file():
        print(f"No runs yet ({HISTORY}).")
        return 0
    with open(HISTORY, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    print(f"{'when':16} {'label':24} {'build':7} {'size':9} {'fps':>6} {'worst':>6} {'game':>6} {'render':>6} {'gpu':>6} {'mem GB':>6} {'swap GB':>7}")
    for row in rows:
        print(f"{row['when'][:16]:16} {row['label'][:24]:24} {row['build']:7} {row.get('size', ''):9} {row['median_fps']:>6} {row['worst_view_fps']:>6} "
              f"{row['game_ms']:>6} {row['render_ms']:>6} {row['gpu_ms']:>6} {row['peak_memory_gb']:>6} {row['swap_peak_gb']:>7}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", default="", help="a few words on what this run tries")
    parser.add_argument("--test", default="Tools/Tests/l4_cost_low.txt", help="a test script with BSPerf lines")
    parser.add_argument("--map", default="/Game/BrokenSky/Maps/L_Zone")
    parser.add_argument("--app", help="a packaged BrokenSky.app to measure in place of the editor's game")
    parser.add_argument("--timeout-seconds", type=int, default=1500)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--extra", action="append", default=[], metavar="-SWITCH", help="passed on to run_game.py")
    parser.add_argument("--history", action="store_true", help="print the runs so far and stop")
    args = parser.parse_args()
    mac_engine.require_mac()
    if args.history:
        return show_history()

    here = mac_engine.GAME / "Tools/Mac"
    command = [sys.executable, str(here / "run_game.py"), "--test", args.test, "--map", args.map,
               "--timeout-seconds", str(args.timeout_seconds), "--width", str(args.width), "--height", str(args.height)] + [f"--extra={e}" for e in args.extra]
    word = "BrokenSky.uproject"
    if args.app:
        command += ["--app", args.app]
        word = "Contents/MacOS/BrokenSky"
    peaks = {"memory": 0.0, "swap": swap_gb()}
    swap_start = peaks["swap"]
    stop = threading.Event()
    watcher = threading.Thread(target=watch, args=(word, peaks, stop), daemon=True)
    started = time.monotonic()
    watcher.start()
    ran = subprocess.run(command, capture_output=True, text=True)
    stop.set()
    watcher.join()

    # A packaged game writes each line to its log twice (the file and the standard output): one of each is kept.
    views = [tuple(float(n) for n in groups) for groups in dict.fromkeys(found.groups() for found in PERF.finditer(ran.stdout))]
    print(ran.stdout[ran.stdout.rfind("---"):].strip())
    if not views:
        print("No BSPerf line in the run: nothing is written to the history.")
        return 1
    for number, view in enumerate(views, 1):
        print(f"view {number}: {view[4]:6.1f} fps  median {view[1]:6.1f} ms  p95 {view[2]:6.1f} ms  game {view[5]:5.1f}  render {view[6]:5.1f}  gpu {view[7]:5.1f}")
    commit = subprocess.run(["git", "-C", str(mac_engine.GAME), "describe", "--always", "--dirty"], capture_output=True, text=True).stdout.strip()
    row = {
        "when": datetime.datetime.now().isoformat(timespec="seconds"), "label": args.label, "commit": commit,
        "build": "package" if args.app else "editor", "test": args.test, "size": f"{args.width}x{args.height}", "views": len(views),
        "median_fps": round(statistics.median(v[4] for v in views), 1), "worst_view_fps": round(min(v[4] for v in views), 1),
        "p95_ms": round(statistics.median(v[2] for v in views), 1), "game_ms": round(statistics.median(v[5] for v in views), 1),
        "render_ms": round(statistics.median(v[6] for v in views), 1), "gpu_ms": round(statistics.median(v[7] for v in views), 1),
        "peak_memory_gb": round(peaks["memory"], 1), "swap_start_gb": round(swap_start, 1), "swap_peak_gb": round(peaks["swap"], 1),
        "seconds": round(time.monotonic() - started), "ended_well": int(ran.returncode == 0),
    }
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    new = not HISTORY.is_file()
    with open(HISTORY, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        writer.writerow(row)
    print(f"median of the views: {row['median_fps']} fps (worst view {row['worst_view_fps']}); the game's memory peaked at "
          f"{row['peak_memory_gb']} GB; swap {row['swap_start_gb']} GB at the start, {row['swap_peak_gb']} GB at most.")
    show_history()
    return 0


if __name__ == "__main__":
    sys.exit(main())
