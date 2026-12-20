#!/usr/bin/env bash
# Linux twin of Tools/run_game.ps1. Builds the UnrealEditor command line for a BrokenSky
# test script, starts it, waits up to the timeout and reports the log, errors and pictures.
set -uo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(dirname "$(dirname "$script_dir")")"

test_arg=''
map='/Game/BrokenSky/Maps/L_Dev'
width=1280
height=720
timeout_seconds=240
max_fps=0
sound=0
loading_thread=0
person=0
engine="${BROKEN_SKY_ENGINE:-}"
extra=()

die() { printf '%s\n' "$1" >&2; exit 2; }

while (($# > 0)); do
    case "$1" in
        --test) test_arg="${2:-}"; shift 2 ;;
        --map) map="${2:-}"; shift 2 ;;
        --width) width="${2:-}"; shift 2 ;;
        --height) height="${2:-}"; shift 2 ;;
        --timeout) timeout_seconds="${2:-}"; shift 2 ;;
        --maxfps) max_fps="${2:-}"; shift 2 ;;
        --sound) sound=1; shift ;;
        --loading-thread) loading_thread=1; shift ;;
        --person) person=1; shift ;;
        --extra) extra+=("${2:-}"); shift 2 ;;
        --engine) engine="${2:-}"; shift 2 ;;
        *) die "run_game.sh: unknown option '$1'" ;;
    esac
done

[[ -n "$test_arg" ]] || die "run_game.sh: --test PATH is required."
if [[ "$engine" == "" ]]; then
    die "run_game.sh: set BROKEN_SKY_ENGINE or give --engine PATH to the Unreal 5.9 installation."
fi

project="$root/BrokenSky.uproject"
if [[ "$test_arg" == /* ]]; then
    test_path="$test_arg"
else
    test_path="$root/$test_arg"
fi
[[ -f "$test_path" ]] || die "run_game.sh: No test script at $test_path"

# Parse the '#!' header of the first 60 lines of the test script.
head_line=0
while IFS= read -r line; do
    head_line=$((head_line + 1))
    [[ "$line" == '#!'* ]] || continue
    if [[ "$line" =~ ^#![[:space:]]*-Person[[:space:]]*$ ]]; then
        person=1
    elif [[ "$line" =~ ^#![[:space:]]*-Extra[[:space:]]+(-[^[:space:]]+)[[:space:]]*$ ]]; then
        already=0
        for e in "${extra[@]}"; do
            if [[ "$e" == "${BASH_REMATCH[1]}" ]]; then
                already=1
                break
            fi
        done
        (( already == 0 )) && extra+=("${BASH_REMATCH[1]}")
    else
        printf '%s\n' "$test_path, line $head_line: '$line' is neither '#! -Person' nor '#! -Extra -<switch>'. The test is not started." >&2
        exit 2
    fi
done < <(head -n 60 "$test_path")

# Count unique save slots among the extras.
slot_count=0
slot=''
seen_slots=()
for e in "${extra[@]}"; do
    if [[ "$e" == -BSSaveSlot=* ]]; then
        dup=0
        for s in "${seen_slots[@]}"; do
            if [[ "$s" == "$e" ]]; then
                dup=1
                break
            fi
        done
        if (( dup == 0 )); then
            seen_slots+=("$e")
            slot_count=$((slot_count + 1))
            slot="$e"
        fi
    fi
done

if (( slot_count > 1 )); then
    printf '%s\n' "$test_path is given two save slots. The test is not started." >&2
    exit 2
fi

if (( person == 1 )) && { (( slot_count != 1 )) || [[ "$slot" != -BSSaveSlot=Test* ]]; }; then
    printf '%s\n' "$test_path is started as a person and has no save slot of its own (-BSSaveSlot=Test_...): it would play on the player's saved hero. The test is not started." >&2
    exit 2
fi

test_name="$(basename "$test_path" .txt)"
log="$root/Saved/Logs/game-test-$test_name.log"
mkdir -p "$root/Saved/Logs" "$root/Saved/Tests"
rm -f "$log"
started_file=$(mktemp)

args=("$project" "$map" -game -windowed "-ResX=$width" "-ResY=$height" -nosplash -unattended "-BSTest=$test_path" "-abslog=$log")
if (( person == 1 )); then
    args=()
    for item in "$project" "$map" -game -windowed "-ResX=$width" "-ResY=$height" -nosplash "-BSTest=$test_path" "-abslog=$log"; do
        [[ "$item" == -unattended ]] && continue
        [[ "$item" == -BSTest=* ]] && continue
        args+=("$item")
    done
fi
args+=(-Multiprocess -MultiprocessSaveConfig)
if (( sound == 0 )); then args+=(-nosound); fi
if (( loading_thread == 0 )) && (( person == 0 )); then args+=(-NoLoadingScreen); fi

exec_cmds=()
if (( max_fps > 0 )); then exec_cmds+=("t.MaxFPS $max_fps"); fi
if (( person == 1 )); then exec_cmds+=("BSTest $test_path"); fi
for item in "${extra[@]}"; do
    if [[ "$item" == -ExecCmds=* ]]; then
        text="${item#-ExecCmds=}"
        text="${text%\"}"
        text="${text#\"}"
        exec_cmds+=("$text")
    else
        args+=("$item")
    fi
done
if (( ${#exec_cmds[@]} > 0 )); then
    joined=$(IFS=,; echo "${exec_cmds[*]}")
    args+=("-ExecCmds=$joined")
fi

[[ -x "$engine/Engine/Binaries/Linux/UnrealEditor" ]] || die "run_game.sh: no UnrealEditor at $engine/Engine/Binaries/Linux/UnrealEditor"
started=$SECONDS
"$engine/Engine/Binaries/Linux/UnrealEditor" "${args[@]}" & pid=$!
quit_by_itself=true
while kill -0 "$pid" 2>/dev/null; do
    if (( SECONDS - started >= timeout_seconds )); then
        kill -9 "$pid" 2>/dev/null
        quit_by_itself=false
        break
    fi
    sleep 1
done
wait "$pid" 2>/dev/null
seconds=$((SECONDS - started))
if [ -f "$log" ]; then
  cp "$log" "$root/Saved/Logs/game-test.log"
  sed -E 's/^\[[^]]*\]\[[^]]*\]//' "$log" | grep 'LogBrokenSky'
fi

mapfile -t errors < <(grep -E "Error:|Couldn't spawn Pawn|SpawnActor failed because of collision at the spawn location .* for \[BSHeroCharacter\]" "$log" 2>/dev/null | grep -v 'LogBrokenSky: Display')

wants_quit=false
if grep -Eq '^[[:space:]]*[0-9.]+[[:space:]]+quit[[:space:]]*$' "$test_path"; then
  wants_quit=true
fi
reached_end=true
if [ "$wants_quit" = true ]; then
  if grep -Eq 'BSTest [0-9.]+: quit' "$log" 2>/dev/null; then
    reached_end=true
  else
    reached_end=false
  fi
fi

mapfile -t shots < <(find "$root/Saved/Tests" -name '*.png' -newer "$started_file")

echo '---'
printf 'quit by itself: %s   script ran to its end: %s   seconds: %s   error lines: %s   pictures: %s\n' "$quit_by_itself" "$reached_end" "$seconds" "${#errors[@]}" "${#shots[@]}"
if [ "${#errors[@]}" -gt 0 ]; then
  printf '%s\n' "${errors[@]:0:10}" | cut -c1-220
fi
for shot in "${shots[@]}"; do
  echo "$shot"
done

rm -f "$started_file"

if [ "$quit_by_itself" != true ] || [ "$reached_end" != true ] || [ "${#errors[@]}" -gt 0 ]; then
  exit 1
else
  exit 0
fi
