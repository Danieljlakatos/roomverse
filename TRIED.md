# TRIED.md: dead ends and why

## 1. Daniel's xAI keys were rejected (Dec 13, 2026)
- Key 1 (secure field): 36 characters; api.x.ai answered
  `invalid-argument: Incorrect API key provided`. Real secrets start with
  `xai-` and are much longer.
- Key 2 (pasted in chat): starts with `xai` plus a short hex ID, the shape of a key **ID**
  from the console list, not the secret (the secret is shown only once at
  creation).
- Result: built the Brain interface so nothing depends on a key. GrokBrain
  checks the key's shape locally first (no wasted network call, key never
  echoed), and `--brain auto` falls back to MockBrain with a one-line reason.
- Checked against the real endpoint with an obviously fake `xai-000...` key:
  HTTP 400 "Incorrect API key provided" came back and was turned into the
  one-line message. So the network path and error parsing work; a successful
  live call still needs a valid key.

## 2. Event helper argument clash
- `Simulation._emit(self, kind, **kw)` crashed with
  `TypeError: got multiple values for argument 'kind'` because action events
  carry their own `kind` field (move/speak/...).
- Fix: renamed the parameter to `etype`. Caught by the first demo run.

## 3. Shell scripts written from a template mangled `${...}`
- Generating install.sh through a templating step tried to expand
  `${BASH_SOURCE[0]}` itself. Rewrote with a placeholder swap and checked
  both scripts with `bash -n` and a real run.

## 4. Design choice: how "by chance" is chance
- If the notebook were visible across the whole room, an LLM would walk
  straight to it every time and continuity would be near-certain, which
  breaks the idea. So a notebook is only noticed from the same or a touching
  cell, and reading needs it at your feet. The mock brain reads it only about
  70% of the time when standing on it.
- Measured with the demo across seeds 1-12: 10 of 12 sessions had at least
  one discovery, 2 had none. A test asserts discovery happens sometimes, never always.
