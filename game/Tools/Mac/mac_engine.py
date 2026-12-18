"""What the Mac scripts share: where the engine is, which Xcode builds it, and how a tool is run.

The Windows scripts (Tools/build.ps1, run_game.ps1, package.ps1) are not touched by anything here.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

GAME = Path(__file__).resolve().parents[2]
PROJECT = GAME / "BrokenSky.uproject"
EDITOR = "Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
BUILD = "Engine/Build/BatchFiles/Mac/Build.sh"
UAT = "Engine/Build/BatchFiles/RunUAT.sh"


def wanted_version():
    return json.loads(PROJECT.read_text(encoding="utf-8-sig"))["EngineAssociation"]


def find_engine(given=None):
    """The folder that contains Engine: the one given, BROKEN_SKY_ENGINE, or the launcher's usual place."""
    engine = given or os.getenv("BROKEN_SKY_ENGINE")
    if not engine:
        usual = Path("/Users/Shared/Epic Games") / f"UE_{wanted_version()}"
        if usual.is_dir():
            engine = str(usual)
    if not engine:
        raise SystemExit(f"Set BROKEN_SKY_ENGINE to the folder containing Engine (Unreal {wanted_version()}).")
    return Path(engine).expanduser()


def numbers(version):
    return tuple(int(n) for n in re.findall(r"\d+", version)[:3])


def xcode_environment(engine):
    """The environment for a build, and what is wrong with the Xcode it would use.

    BROKEN_SKY_XCODE names another Xcode.app than the selected one, so the engine's Xcode can stand beside a newer
    one. The limits are the engine's own (Engine/Config/Apple/Apple_SDK.json).
    """
    environment = dict(os.environ)
    faults = []
    other = os.getenv("BROKEN_SKY_XCODE")
    if other:
        developer = Path(other).expanduser() / "Contents/Developer"
        if not developer.is_dir():
            return environment, [f"BROKEN_SKY_XCODE: no Xcode at {other}"]
        environment["DEVELOPER_DIR"] = str(developer)
    try:
        said = subprocess.run(["xcodebuild", "-version"], env=environment, check=True, capture_output=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        return environment, ["Xcode is missing. Install it and run 'sudo xcodebuild -license accept'."]
    found = re.search(r"Xcode\s+([\d.]+)", said)
    limits = engine / "Engine/Config/Apple/Apple_SDK.json"
    if found and limits.is_file():
        sdk = json.loads(limits.read_text(encoding="utf-8-sig"))
        lowest, highest = sdk.get("MinVersion"), sdk.get("MaxVersion")
        have = numbers(found.group(1))
        if (lowest and have < numbers(lowest)) or (highest and have > numbers(highest)):
            faults.append(f"Xcode {found.group(1)} is outside what this engine builds with ({lowest} to {highest}). "
                          "Put a fitting Xcode beside it and set BROKEN_SKY_XCODE to that Xcode.app.")
    return environment, faults


def preflight(engine, names):
    """Stop with every fault at once when the engine, its version or Xcode does not fit."""
    faults = [f"Missing engine file {engine / name}" for name in names if not (engine / name).is_file()]
    version = engine / "Engine/Build/Build.version"
    if version.is_file():
        info = json.loads(version.read_text(encoding="utf-8-sig"))
        have = f"{info['MajorVersion']}.{info['MinorVersion']}"
        if have != wanted_version():
            faults.append(f"The engine at {engine} is {have}; BrokenSky.uproject needs {wanted_version()}.")
    environment, more = xcode_environment(engine)
    faults += more
    if faults:
        raise SystemExit("\n".join(faults))
    return environment


def require_mac():
    if sys.platform != "darwin":
        raise SystemExit("This script is for macOS. On Windows use the .ps1 script of the same name in game/Tools.")
