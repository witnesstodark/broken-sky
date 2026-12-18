"""Build the editor target on macOS from any working directory. The Mac counterpart of Tools/build.ps1.

    python3 game/Tools/Mac/build.py
    python3 game/Tools/Mac/build.py --dry-run     print the command and stop
"""
import argparse
import subprocess
import sys

import mac_engine


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", help="the folder containing Engine; default BROKEN_SKY_ENGINE")
    parser.add_argument("--target", default="BrokenSkyEditor")
    parser.add_argument("--configuration", default="Development")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    mac_engine.require_mac()
    engine = mac_engine.find_engine(args.engine)
    command = [str(engine / mac_engine.BUILD), args.target, "Mac", args.configuration,
               f"-Project={mac_engine.PROJECT}", "-WaitMutex"]
    if args.dry_run:
        print("\n".join(command))
        return 0
    environment = mac_engine.preflight(engine, [mac_engine.BUILD])
    return subprocess.run(command, env=environment).returncode


if __name__ == "__main__":
    sys.exit(main())
