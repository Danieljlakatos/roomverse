#!/data/data/com.termux/files/usr/bin/bash
#
# Roomverse installer for Termux (Android, no root). Works on any box with python3.
#
#   1. (unless --no-upgrade) refreshes Termux packages with the SAFE dpkg
#      options --force-confdef --force-confold (never the "new conffile" option).
#   2. ensures python is installed (3.8+).
#   3. VERIFIES every project file exists and compiles before anything uses it.
#   4. (unless --no-test) runs the offline test suite.
#
# Usage:
#   bash install.sh               # full install
#   bash install.sh --no-upgrade  # skip pkg update/upgrade
#   bash install.sh --no-test     # skip the tests
#
# Pure Python standard library: no pip deps. Network is only used by the
# optional live Grok brain (needs XAI_API_KEY).

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

DO_UPGRADE=1
DO_TEST=1
for arg in "$@"; do
  case "$arg" in
    --no-upgrade) DO_UPGRADE=0 ;;
    --no-test)    DO_TEST=0 ;;
    -h|--help)    grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (try --help)"; exit 2 ;;
  esac
done

say() { printf '\n\033[1;95m==>\033[0m %s\n' "$*"; }
ok()  { printf '    \033[92mok\033[0m %s\n' "$*"; }
die() { printf '\n\033[91mERROR:\033[0m %s\n' "$*" >&2; exit 1; }

IN_TERMUX=0
if [ -n "${PREFIX:-}" ] && printf '%s' "${PREFIX:-}" | grep -q 'com.termux'; then
  IN_TERMUX=1
elif command -v pkg >/dev/null 2>&1; then
  IN_TERMUX=1
fi
if [ "$IN_TERMUX" -eq 1 ]; then
  say "Termux detected."
else
  say "Not Termux (no 'pkg'). Treating this as a generic machine with python3."
  DO_UPGRADE=0
fi

if [ "$DO_UPGRADE" -eq 1 ]; then
  say "Refreshing Termux packages (safe conffile mode: confdef + confold)."
  pkg update -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold
  pkg upgrade -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold
  ok "packages refreshed"
else
  say "Skipping pkg update/upgrade."
fi

if ! command -v python3 >/dev/null 2>&1 && ! command -v python >/dev/null 2>&1; then
  if [ "$IN_TERMUX" -eq 1 ]; then
    say "Installing python."
    pkg install -y python -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold
  else
    die "python is not installed and this is not Termux; install Python 3 first."
  fi
fi
PY="$(command -v python3 || command -v python)"
[ -n "$PY" ] || die "no python interpreter found"
"$PY" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] >= (3, 8) else 1)' \
  || die "Python 3.8+ required"
ok "python: $PY ($("$PY" -c 'import sys;print("%d.%d"%sys.version_info[:2])'))"

say "Verifying project files."
REQUIRED=(
  roomverse/__init__.py roomverse/__main__.py roomverse/world.py roomverse/agents.py
  roomverse/brains.py roomverse/law.py roomverse/notebook.py roomverse/sim.py roomverse/cli.py
  tests/helpers.py tests/test_world.py tests/test_law.py tests/test_brains.py
  tests/test_sim.py tests/test_cli.py
)
missing=0
for f in "${REQUIRED[@]}"; do
  if [ -s "$SCRIPT_DIR/$f" ]; then ok "found $f"; else printf '    \033[91mMISSING\033[0m %s\n' "$f"; missing=1; fi
done
[ "$missing" -eq 0 ] || die "required files are missing; aborting."

say "Byte-compiling and importing."
( cd "$SCRIPT_DIR" && "$PY" -m py_compile roomverse/*.py tests/*.py ) || die "a source file failed to compile"
( cd "$SCRIPT_DIR" && "$PY" -c "import roomverse.cli, roomverse; print('    import ok: roomverse', roomverse.__version__)" ) \
  || die "package import failed"
mkdir -p "$SCRIPT_DIR/state" "$SCRIPT_DIR/scratch"

if [ "$DO_TEST" -eq 1 ]; then
  say "Running the offline test suite."
  ( cd "$SCRIPT_DIR" && XAI_API_KEY= "$PY" -m unittest discover -s tests ) \
    || die "tests failed; do NOT consider the install good."
  ok "all tests passed"
else
  say "Skipping tests (--no-test)."
fi

say "Roomverse is installed and verified."
cat <<EOF

  cd "$SCRIPT_DIR"
  $PY -m roomverse              # menu
  $PY -m roomverse --demo       # short offline demo (3 worlds)
  $PY -m roomverse --run        # live, resets every 30 minutes
  ./run.sh --run                # same thing

  Real Grok minds: export XAI_API_KEY=xai-...  then  $PY -m roomverse --run --brain grok
EOF
