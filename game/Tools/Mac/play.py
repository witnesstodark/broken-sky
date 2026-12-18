"""Open the editor, or play the standalone game with uncooked content, on macOS.

    python3 game/Tools/Mac/play.py                 the standalone game on the small development map
    python3 game/Tools/Mac/play.py --zone          the standalone game in the full valley
    python3 game/Tools/Mac/play.py --editor        the editor
    python3 game/Tools/Mac/play.py --packaged --zone   the packaged game (Tools/Mac/package.py): half the memory, the way to play
    python3 game/Tools/Mac/play.py --zone --fps        with the frame rate counter in the corner
    python3 game/Tools/Mac/play.py --zone --prebuild   build meshes and textures first (Tools/Mac/prebuild.py), then play
"""
import argparse
import subprocess
import sys

import mac_engine
import prebuild


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--zone", action="store_true", help="the full valley, L_Zone, in place of L_Dev")
    parser.add_argument("--editor", action="store_true", help="open the editor and do not start the game")
    parser.add_argument("--packaged", action="store_true",
                        help="the packaged game under Saved/StagedBuilds in place of the editor's game with uncooked content")
    parser.add_argument("--fps", action="store_true", help="show the engine's frame rate counter (the game hides the engine's on-screen lines otherwise)")
    parser.add_argument("--prebuild", action="store_true", help="build meshes and textures before the game starts, so it does not stop for them")
    parser.add_argument("--engine", help="the folder containing Engine; default BROKEN_SKY_ENGINE")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("more", nargs="*", help="after --, further switches for the engine")
    args = parser.parse_args()
    mac_engine.require_mac()
    engine = mac_engine.find_engine(args.engine)
    place = "/Game/BrokenSky/Maps/L_Zone" if args.zone else "/Game/BrokenSky/Maps/L_Dev"
    if args.packaged:
        program = mac_engine.GAME / "Saved/StagedBuilds/Mac/BrokenSky.app/Contents/MacOS/BrokenSky"
        if not program.is_file() and not args.dry_run:
            raise SystemExit("There is no packaged game yet. Run python3 game/Tools/Mac/package.py first.")
        command = [str(program), place, "-windowed"]
    else:
        command = [str(engine / mac_engine.EDITOR), str(mac_engine.PROJECT)]
        if not args.editor:
            command += [place, "-game", "-windowed"]
    if args.fps and (args.packaged or not args.editor):
        # -BSScreenMessages keeps the engine's own on-screen lines, which the game switches off and 'stat fps' is one of.
        command += ["-BSScreenMessages", "-ExecCmds=stat fps"]
    command += args.more
    if args.dry_run:
        print("\n".join(command))
        return 0
    if args.packaged:
        return subprocess.run(command).returncode
    mac_engine.preflight(engine, [mac_engine.EDITOR])
    if args.prebuild and not args.editor:
        code = prebuild.run(engine)
        if code:
            print("The prebuild did not end well; the game is started all the same.")
    return subprocess.run(command).returncode


if __name__ == "__main__":
    sys.exit(main())
