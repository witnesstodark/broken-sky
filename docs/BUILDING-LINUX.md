# Build and play on Linux (experimental)

The C++ builds with Unreal Engine 5.9 for Linux, and the scripts in [`game/Tools/Linux/`](../game/Tools/Linux) are the Linux counterparts of the PowerShell ones. The author tests on Windows, so please report what you find. The steps are those of the [Windows guide](BUILDING.md), with these changes.

## You need

A Linux build of Unreal Engine 5.9 (the folder that contains `Engine`), the C++ toolchain it asks for, Git with Git LFS and Python 3.11 or newer. PowerShell is not needed. The editor plugins listed in [BrokenSky.uproject](../game/BrokenSky.uproject) ship with the engine; check that your build has them.

## Steps

```sh
git lfs install
git clone <clone URL> broken-sky && cd broken-sky
python3 game/Tools/get_assets.py                 # about 4.3 GB, keep 15 GB free
export BROKEN_SKY_ENGINE=/path/to/UE_5.9         # the folder that contains Engine
python3 game/Tools/setup.py                      # add --dev for the test level only
game/Tools/Linux/build.sh                        # builds BrokenSkyEditor for Linux
```

`build.sh --dry-run` prints the build command. Then open `game/BrokenSky.uproject` in the editor and press Play on `Content/BrokenSky/Maps/L_Zone`, or start the game window directly:

```sh
"$BROKEN_SKY_ENGINE/Engine/Binaries/Linux/UnrealEditor" game/BrokenSky.uproject -game
```

The first start compiles shaders and takes a while.

## Run a test

```sh
game/Tools/Linux/run_game.sh --test Tools/Tests/smoke.txt
```

`run_game.sh` follows `run_game.ps1` and prints the same last line. Its options are written in lower case: `--map`, `--timeout`, `--width`, `--height`, `--maxfps`, `--sound`, `--loading-thread`, `--extra`. Check the exit code, `script ran to its end: True` and every picture under `game/Saved/Tests/`. A script for the main zone needs `--map /Game/BrokenSky/Maps/L_Zone`.

## What differs from Windows

- `run_game.sh` does not take window pictures (`-WindowPictures`) and has no `--person` mode.
- Three Windows-only helpers do nothing on Linux: the stuck-key watch (`BSKeyWatch`), the tick work-time figures and the camera "lose window" cheat. The game builds and runs without them.
- The online runner in `game/Tools/Online` and `loc.py` are not ported.
- The dedicated server needs an engine built from source, as in [server/README.md](../server/README.md).
