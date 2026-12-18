"""Build the game's meshes and textures ahead of play on macOS, so the game does not stop to build each one when it
first shows.

    python3 game/Tools/Mac/prebuild.py             every package of the project
    python3 game/Tools/Mac/play.py --prebuild      the same, then the game

The engine builds a mesh or a texture the first time it is loaded and keeps the result in its cache. In the game that
first load holds a frame for seconds; here it is done with no window open. Close the game first: the two would share
memory. A second run finds the cache filled and only loads the packages. The engine's commandlet takes the whole
project or nothing: the names it is given are dropped when it fills the cache.
"""
import argparse
import subprocess
import sys
import time

import mac_engine

COMMANDLET = "Engine/Binaries/Mac/UnrealEditor-Cmd"
LOG = mac_engine.GAME / "Saved/Logs/prebuild.log"
LOADING = "LogDerivedDataCacheCommandlet: Display: Loading ("


def command_for(engine):
    return [str(engine / COMMANDLET), str(mac_engine.PROJECT), "-run=DerivedDataCache", "-fill", "-ProjectOnly",
            "-unattended", "-nosplash", "-nosound", "-stdout"]


def run(engine, more=()):
    """Fill the cache and return the commandlet's exit code. Its lines go to Saved/Logs/prebuild.log.

    The output is a file and not a pipe: the engine starts helpers that outlive it and would hold a pipe open.
    """
    mac_engine.preflight(engine, [COMMANDLET])
    LOG.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    built = shown = 0
    with open(LOG, "w", encoding="utf-8") as out, open(LOG, encoding="utf-8", errors="replace") as lines:
        process = subprocess.Popen(command_for(engine) + list(more), stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        while True:
            ended = process.poll() is not None
            for line in lines:
                if LOADING in line:
                    built += 1
                elif "packages to load" in line or "Error:" in line:
                    print(line.rstrip()[:300], flush=True)
            if ended:
                break
            if built >= shown + 250:
                shown = built
                print(f"{built} packages loaded, {int(time.monotonic() - started)} s", flush=True)
            time.sleep(2)
    print(f"Prebuild ended with code {process.returncode}: {built} packages loaded in {int(time.monotonic() - started)} s. Log: {LOG}")
    return process.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", help="the folder containing Engine; default BROKEN_SKY_ENGINE")
    parser.add_argument("--dry-run", action="store_true", help="print the command and stop")
    parser.add_argument("more", nargs="*", help="after --, further switches for the engine")
    args = parser.parse_args()
    mac_engine.require_mac()
    engine = mac_engine.find_engine(args.engine)
    if args.dry_run:
        print("\n".join(command_for(engine) + args.more))
        return 0
    return run(engine, args.more)


if __name__ == "__main__":
    sys.exit(main())
