# Roomverse

**Five minds. Two rooms. One United States. A world that ends every 30 minutes.**

Roomverse is an empty world exactly two rooms big, the **West Room** and the
**East Room**, joined by one doorway, *the Mississippi Door*. The two rooms
model the United States of America and they are the whole of existence: the
outer walls never open. Five AI beings live inside. They wake with no memory
and only one inheritance: a small set of real US legal principles. Everything
else (who they are, why they're here, how to live together) they have to
work out themselves.

Every 30 minutes the entire world resets. All five minds are wiped and the
rooms are cleared. **Only a notebook survives**: a condensed record of what
the last world figured out. It's dropped at a random cell in a random room of
the next world. Nobody hands it over. A fresh being only inherits the past if
chance brings it next to the notebook *and* it decides to read it. Continuity
is accidental and fragile; whole lineages of knowledge can vanish.

Pure Python standard library. No pip installs, no root. Runs in Termux.

## Run it (Termux, from this folder)

    cd ~/roomverse            # wherever this folder lives
    bash install.sh           # optional pkg upgrade, verify files, run the tests
    python3 -m roomverse      # menu

Or directly:

    python3 -m roomverse --demo          # ~36 ticks, 3 worlds, offline, deterministic
    python3 -m roomverse --run           # the real thing: resets every 30 minutes
    python3 -m roomverse --run --reset-seconds 120   # faster resets
    python3 -m roomverse --notebook      # read the saved notebook
    python3 -m roomverse --laws          # the principles they are given
    python3 -m roomverse --help

`bash install.sh --no-upgrade` skips `pkg update/upgrade`; `--no-test` skips the tests.
The upgrade uses `--force-confdef --force-confold` (never `--force-confnew`).
Other flags: `--ticks N` (stop after N ticks), `--reset-ticks N` (reset by ticks
instead of the clock), `--tick-seconds`, `--seed`, `--fresh` (discard the saved
notebook), `--plain` (ASCII instead of emoji), `--no-color`.

## The brain: real xAI Grok, with an offline fallback

| `--brain` | What drives the minds |
|---|---|
| `auto` (default for `--run`) | Grok if `XAI_API_KEY` is valid and a quick check passes, else the mock brain, with a one-line notice saying why |
| `grok` | Grok only; exits with a clear message if the key is missing or rejected |
| `mock` (default for `--demo`) | Offline rule-of-thumb mind, deterministic with `--seed` |

To switch on real Grok:

    export XAI_API_KEY=xai-...your-full-secret-key...
    python3 -m roomverse --check-key
    python3 -m roomverse --run --brain grok
    python3 -m roomverse --run --brain grok --model grok-3-mini   # or set XAI_MODEL

The key must be the full secret that starts with `xai-` (shown once, when you
create it at console.x.ai). The short ID in the console's key list is **not**
the secret; Roomverse spots that shape and says so before calling the network.
The key is read only from the environment and is never printed or saved.
If Grok fails mid-run (bad key, no network, rate limit), the world keeps going
on the mock brain and the log says why. Grok calls use POST
https://api.x.ai/v1/chat/completions (OpenAI-compatible), stdlib `urllib` only.

Cost: each tick is 5 small calls (one per being, `max_tokens` 160). With the
default 6-second pause between ticks that's about 50 calls a minute. Raise
`--tick-seconds` to spend less.

## How it works

- **World** (`roomverse/world.py`): two 6x5 grids. Moving east from the
  west room's door cell lands in the east room, and the reverse. Every other
  edge is a wall. Two neutral objects: a map of the US (West), a folded flag
  (East). That's all.
- **Each tick** every being gets an observation (its room, who's there, the
  last things said, objects, whether a notebook is at its feet or within
  touching distance) plus its own memory, and picks ONE action: `move`,
  `speak`, `write`, `read`, `inspect` or `wait` (reflect). It can cite a law.
- **Notebooks**: `write` adds to a notebook at your feet or starts a new one.
  `read` only works on a notebook at your feet. A notebook is only noticed
  from the same or a touching cell, so finding one really is luck.
- **Reset** (`roomverse/sim.py`): on schedule, the run is condensed into a
  digest (discoveries, reflections, notable lines, pages written, laws used,
  and anything carried forward from an older notebook that someone read)
  and saved atomically to `state/notebook.json`. Then everything is wiped and
  the notebook lands at a random cell. It survives restarts of the program too
  (`--fresh` throws it away). The demo uses its own `state/demo_notebook.json`.
- The beings never see the countdown. They don't know the world will end.

## US-law reference layer

`roomverse/law.py` holds 18 real, well-known foundational principles (the
Preamble's "We the People", First, Fourth, Fifth, Sixth, Eighth, Thirteenth
and Fourteenth Amendment ideas, no ex post facto laws, presumption of
innocence, theft, assault, contracts, property), paraphrased in plain words.
**It is a simplified, illustrative reference set, not a complete or
authoritative legal code, and not legal advice.** Sources name only the
constitutional provision or general area of law; no statutes or case
citations are invented.

## Files

    roomverse/  world.py agents.py brains.py law.py notebook.py sim.py cli.py
    tests/      offline unittest suite (no key, no network)
    install.sh  run.sh  TRIED.md
    scratch/    throwaway experiments (git-ignored)
    state/      runtime notebook files (git-ignored)

## Tests

    python3 -m unittest discover -s tests -v

Everything is tested offline. The Grok path is tested against a fake HTTP
layer (request shape, auth header, reply parsing, rejected key, no network,
mid-run fallback). A live conversation with Grok needs a valid key and has
not been run yet.
