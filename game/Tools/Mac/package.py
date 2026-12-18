"""Cook and package the locally built game for macOS. The Mac counterpart of Tools/package.ps1.

    python3 game/Tools/Mac/package.py
    python3 game/Tools/Mac/package.py --output ../BrokenSky-Mac-Development
    python3 game/Tools/Mac/package.py --output ../BrokenSky-Mac-Public --public

The whole game is game/Saved/StagedBuilds/Mac/BrokenSky.app: the program with the cooked content inside it. A second
run cooks only what changed. --output copies that app to a new folder outside the repository; keep the two targets in
separate folders. (The engine's own archive step is not used: on a Mac it copies the bare program without its content.)
"""
import argparse
from pathlib import Path
import subprocess
import sys

import mac_engine


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", help="a new folder to copy the packaged game to")
    parser.add_argument("--public", action="store_true", help="the BrokenSkyPublic Shipping target, without test tools")
    parser.add_argument("--engine", help="the folder containing Engine; default BROKEN_SKY_ENGINE")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    mac_engine.require_mac()
    engine = mac_engine.find_engine(args.engine)
    target = "BrokenSkyPublic" if args.public else "BrokenSky"
    configuration = "Shipping" if args.public else "Development"
    archive = Path(args.output).expanduser().resolve() if args.output else None
    staged = mac_engine.GAME / "Saved/StagedBuilds/Mac"
    command = [str(engine / mac_engine.UAT), "BuildCookRun", f"-project={mac_engine.PROJECT}", f"-target={target}", "-noP4",
               "-platform=Mac", f"-clientconfig={configuration}", "-build", "-cook", "-stage", "-pak", "-iostore",
               "-nocompileeditor", "-utf8output", "-unattended", "-nosplash"]
    if args.dry_run:
        print("\n".join(command))
        return 0
    if archive and archive.exists():
        raise SystemExit(f"Choose a new output folder. {archive} exists.")
    environment = mac_engine.preflight(engine, [mac_engine.UAT, mac_engine.EDITOR])
    check = subprocess.run([sys.executable, str(mac_engine.GAME / "Tools/setup.py"), "--engine", str(engine)]).returncode
    if check:
        return check
    code = subprocess.run(command, env=environment).returncode
    if code:
        return code
    apps = [app for app in sorted(staged.glob("*.app")) if (app / "Contents/UE").is_dir()]
    if not apps:
        raise SystemExit(f"The package ran to its end, but there is no .app with its content under {staged}")
    for app in apps:
        if archive:
            archive.mkdir(parents=True)
            subprocess.run(["ditto", str(app), str(archive / app.name)], check=True)
            app = archive / app.name
        print(app)
    return 0


if __name__ == "__main__":
    sys.exit(main())
