"""Run a test script in the game on macOS and report on it. The Mac counterpart of Tools/run_game.ps1.

    python3 game/Tools/Mac/run_game.py --test Tools/Tests/smoke.txt
    python3 game/Tools/Mac/run_game.py --test Tools/Tests/some_zone_test.txt --map /Game/BrokenSky/Maps/L_Zone

It follows the Windows launcher rule for rule: the '#!' lines at a script's head, the save slot a person's test
must have, the same command line, and the same reading of the log. One thing is missing: -WindowPictures, whose
pictures of the window are taken with Windows' own calls (Tools/UI/grab_window.ps1).
"""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import mac_engine

SPAWN_FAULT = re.compile(r"Couldn't spawn Pawn|SpawnActor failed because of collision at the spawn location .* for \[BSHeroCharacter\]")


def read_log(path):
    if not path.is_file():
        return []
    raw = path.read_bytes()
    encoding = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return raw.decode(encoding, errors="replace").splitlines()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test", required=True, help="the script, from game/ or with its full path")
    parser.add_argument("--map", default="/Game/BrokenSky/Maps/L_Dev")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    parser.add_argument("--timeout-seconds", type=int, default=240)
    parser.add_argument("--max-fps", type=int, default=0)
    parser.add_argument("--sound", action="store_true")
    parser.add_argument("--loading-thread", action="store_true")
    parser.add_argument("--person", action="store_true")
    parser.add_argument("--extra", action="append", default=[], metavar="-SWITCH",
                        help="one more switch for the game, as --extra=-Switch; may be given several times")
    parser.add_argument("--app", help="a packaged BrokenSky.app (Tools/Mac/package.py) to run in place of the editor's game")
    parser.add_argument("--engine", help="the folder containing Engine; default BROKEN_SKY_ENGINE")
    parser.add_argument("--dry-run", action="store_true", help="print the command and stop")
    args = parser.parse_args()
    mac_engine.require_mac()

    root = mac_engine.GAME
    test = Path(args.test) if Path(args.test).is_absolute() else root / args.test
    if not test.is_file():
        raise SystemExit(f"No test script at {test}")
    script = test.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    person, extra = args.person, list(args.extra)
    for number, line in enumerate(script[:60], 1):
        if not line.startswith("#!"):
            continue
        switch = re.fullmatch(r"#!\s*-Extra\s+(-\S+)\s*", line)
        if re.fullmatch(r"#!\s*-Person\s*", line):
            person = True
        elif switch:
            if switch.group(1).lower() not in (e.lower() for e in extra):
                extra.append(switch.group(1))
        else:
            raise SystemExit(f"{test}, line {number}: '{line}' is neither '#! -Person' nor '#! -Extra -<switch>'. The test is not started.")
    slots = sorted({e.lower(): e for e in extra if e.lower().startswith("-bssaveslot=")}.values())
    if len(slots) > 1:
        raise SystemExit(f"{test} is given two save slots ({', '.join(slots)}). The test is not started.")
    if person and (len(slots) != 1 or not slots[0].lower().startswith("-bssaveslot=test")):
        raise SystemExit(f"{test} is started as a person and has no save slot of its own (-BSSaveSlot=Test_...): "
                         "it would play on the player's saved hero. The test is not started.")

    logs, pictures = root / "Saved/Logs", root / "Saved/Tests"
    log = logs / f"game-test-{test.stem}.log"
    given = test
    if args.app:
        # A packaged Mac game is sandboxed: it reads and writes only inside its container. The script is copied in,
        # and the log and the pictures are looked for there.
        identifier = subprocess.run(["/usr/libexec/PlistBuddy", "-c", "Print :CFBundleIdentifier", str(Path(args.app).expanduser() / "Contents/Info.plist")],
                                    capture_output=True, text=True).stdout.strip()
        box = Path.home() / "Library/Containers" / identifier / "Data"
        if not identifier or not box.is_dir():
            raise SystemExit(f"No container for {args.app} yet. Open the packaged game once by hand, then run this again.")
        logs, pictures = box / "Library/Logs/BrokenSky", box / "Library/Application Support/Epic/BrokenSky/Saved/Tests"
        log = logs / f"game-test-{test.stem}.log"
        given = box / "tmp" / test.name
        if not args.dry_run:
            given.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(test, given)
    command = ([args.map] if args.app else [str(mac_engine.PROJECT), args.map, "-game"]) + ["-windowed", f"-ResX={args.width}", f"-ResY={args.height}", "-nosplash"]
    if not person:
        command += ["-unattended", f"-BSTest={given}"]
    command += [f"-abslog={log}", "-Multiprocess", "-MultiprocessSaveConfig"]
    if not args.sound:
        command.append("-nosound")
    if not args.loading_thread and not person:
        command.append("-NoLoadingScreen")
    console = []
    if args.max_fps > 0:
        console.append(f"t.MaxFPS {args.max_fps}")
    if person:
        console.append(f"BSTest {given}")
    for item in extra:
        words = re.fullmatch(r'-ExecCmds="?(.*?)"?', item, re.IGNORECASE)
        if words:
            console.append(words.group(1))
        else:
            command.append(item)
    if console:
        command.append(f"-ExecCmds={','.join(console)}")

    if args.app:
        programs = sorted((Path(args.app).expanduser() / "Contents/MacOS").glob("*"))
        if not programs:
            raise SystemExit(f"No packaged game at {args.app}")
        command.insert(0, str(programs[0]))
    else:
        engine = mac_engine.find_engine(args.engine)
        command.insert(0, str(engine / mac_engine.EDITOR))
    if args.dry_run:
        print("\n".join(command))
        return 0
    if not args.app:
        mac_engine.preflight(engine, [mac_engine.EDITOR])
    logs.mkdir(parents=True, exist_ok=True)
    pictures.mkdir(parents=True, exist_ok=True)
    log.unlink(missing_ok=True)
    started = time.time()

    process = subprocess.Popen(command)
    try:
        process.wait(args.timeout_seconds)
        quit_by_itself = True
    except subprocess.TimeoutExpired:
        quit_by_itself = False
        process.kill()
        process.wait()

    lines = read_log(log)
    if log.is_file():
        (root / "Saved/Logs").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(log, root / "Saved/Logs/game-test.log")
    ours = [re.sub(r"^\[[^\]]+\]\[[^\]]+\]", "", line) for line in lines if "LogBrokenSky" in line]
    errors = [line for line in lines if ("Error:" in line and "LogBrokenSky: Display" not in line) or SPAWN_FAULT.search(line)]
    shots = sorted(p for p in pictures.glob("*.png") if p.stat().st_mtime >= started - 1)
    wants_quit = any(re.fullmatch(r"\s*[0-9.]+\s+quit\s*", line) for line in script)
    reached_end = not wants_quit or any(re.search(r"BSTest [0-9.]+: quit", line) for line in lines)

    print("\n".join(ours))
    print("---")
    print(f"quit by itself: {quit_by_itself}   script ran to its end: {reached_end}   seconds: {round(time.time() - started)}"
          f"   error lines: {len(errors)}   pictures: {len(shots)}")
    for line in errors[:10]:
        print(line[:220])
    for shot in shots:
        print(shot)
    return int(not quit_by_itself or not reached_end or bool(errors))


if __name__ == "__main__":
    sys.exit(main())
