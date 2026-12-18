# Build and play on macOS (experimental)

The game is built and tested on Windows. See the [Windows guide](BUILDING.md) for the supported path. This page and the scripts in `game/Tools/Mac` are a first step towards a Mac build. On 18 December 2026 the game was built, packaged and played with them on one Mac: an M1 Pro with 16 GB, macOS 27.2, Unreal 5.9.0 and Xcode 27.3. Nothing else has been tried, so please report what you find.

1. **Install the tools.** Use an Apple silicon Mac, Unreal Engine 5.9 from the Epic Games Launcher, an Xcode that this engine accepts, Git with Git LFS and Python 3.11 or later. The engine compiles its shaders with Xcode's Metal Toolchain, which Xcode does not bring by itself: `xcodebuild -downloadComponent MetalToolchain`. The engine's release notes name the Xcode it wants. If your Mac's Xcode is newer than that, put the older one beside it, for example as `/Applications/Xcode-26.1.1.app`, and name it for the scripts.

   ```sh
   export BROKEN_SKY_XCODE=/Applications/Xcode-26.1.1.app
   ```

2. **Clone and download the large files.** This is the same as on Windows.

   ```sh
   git lfs install
   git clone <the clone URL> broken-sky
   cd broken-sky
   python3 game/Tools/get_assets.py
   ```

3. **Build the editor target.** The scripts find the engine in `/Users/Shared/Epic Games/UE_5.9`. Set `BROKEN_SKY_ENGINE` if yours is elsewhere. Each script stops before it starts when the engine's version or Xcode does not fit, and says which.

   ```sh
   python3 game/Tools/setup.py --engine "/Users/Shared/Epic Games/UE_5.9"
   python3 game/Tools/Mac/build.py
   ```

4. **Package and play.** The packaged game is the one to play: on a Mac with 16 GB the valley took 6 GB in it and 12 GB in the editor's game, which left the Mac swapping at one frame in fifteen seconds. Packaging took 13 to 20 minutes. Any name and password pass the login: there is no server.

   ```sh
   python3 game/Tools/Mac/package.py
   python3 game/Tools/Mac/play.py --packaged --zone
   python3 game/Tools/Mac/play.py --packaged --zone --fps
   ```

5. **Work on it in the editor's game.** No packaging between changes, at twice the memory. Build the meshes and textures once first (18 minutes here), or the game stops for seconds at each one it meets.

   ```sh
   python3 game/Tools/Mac/prebuild.py
   python3 game/Tools/Mac/play.py
   python3 game/Tools/Mac/play.py --zone
   python3 game/Tools/Mac/play.py --editor
   ```

6. **Test and measure.** Close the game first. The test launcher follows `run_game.ps1` and prints the same last line; `--app` runs a test in the packaged game. `perf.py` runs a test that holds `BSPerf` lines (seven views of the valley on the Low preset unless told otherwise), reads the game's memory and the Mac's swap meanwhile, and adds a line to `game/Saved/Perf/history.csv`, so a change can be compared with the run before it.

   ```sh
   python3 game/Tools/Mac/run_game.py --test Tools/Tests/smoke.txt
   python3 game/Tools/Mac/perf.py --label "what this run tries" --app game/Saved/StagedBuilds/Mac/BrokenSky.app
   python3 game/Tools/Mac/perf.py --history
   ```

   A setting can be tried without packaging again: `--extra="-ExecCmds=r.Some.Setting 1"`. The tests `mac_gpu_views`, `mac_gpu_kinds` and `mac_gpu_settings` in `game/Tools/Tests` show where the graphics card's time goes in the slowest view, by pass, by kind of thing and by engine setting.

## What differs from Windows

- **Graphics on M1.** The engine gives Nanite and virtual shadow maps to M2 and later only. On an M1 it draws each Nanite mesh as its fallback mesh and the sun's shadows as ordinary shadow maps, so the picture differs from the Windows one. The scenery's meshes have no lower levels of detail, so far views are costly there; [MacEngine.ini](../game/Config/Mac/MacEngine.ini) has what is done about it and the measurements.
- **The packaged game is sandboxed.** It reads and writes only inside `~/Library/Containers/com.YourCompany.BrokenSky/Data`: its log, its saves and its tests' pictures are there, and `run_game.py --app` copies a test script in.
- **No frame rate counter by the console.** The game switches the engine's on-screen lines off, `stat fps` among them. `play.py --fps` starts it with them on.
- **Windows-only measurements.** A few tools read Windows itself: the key watch, the thread cycle counts and the double-click time. On a Mac they return their fallback values, so tests that depend on them may not pass.
- **Not ported.** Pictures of the window (`-WindowPictures`), the online runner in `game/Tools/Online` and `game/Tools/Loc/loc.py` have no Mac version yet.
