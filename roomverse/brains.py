"""Minds for the five beings.

Brain interface: decide(agent, obs) -> Action.

GrokBrain  real xAI Grok (OpenAI-compatible chat completions), stdlib only.
MockBrain  deterministic offline rule-of-thumb mind, so everything runs
           and tests pass with no key and no network.

The API key is read from the XAI_API_KEY environment variable and is never
printed, logged or written anywhere by this module.
"""

import json
import os
import random
import re
import urllib.error
import urllib.request

from . import law
from .world import DIRS

ACTIONS = ("move", "speak", "write", "read", "inspect", "wait")
MOVE_DIRS = tuple(DIRS) + ("door", "notebook")
DEFAULT_MODEL = "grok-3"
API_BASE = "https://api.x.ai/v1"
KEY_HINT = "Set a valid xAI key: export XAI_API_KEY=xai-...  (create one at console.x.ai)"


class BrainError(Exception):
    """A brain could not produce a decision. The message is one clear line
    and never contains the API key."""


class Action:
    __slots__ = ("kind", "direction", "say", "text", "target", "thought", "law")

    def __init__(self, kind="wait", direction="", say="", text="", target="",
                 thought="", law=""):
        self.kind = kind if kind in ACTIONS else "wait"
        self.direction = direction
        self.say = say
        self.text = text
        self.target = target
        self.thought = thought
        self.law = law

    def __repr__(self):
        return "Action(%s %s)" % (self.kind, self.direction or self.say or self.text or "")


def _clip(v, n):
    return " ".join(str(v).split())[:n] if v is not None else ""


def parse_action(raw):
    """Parse the model's reply into an Action. Accepts bare JSON, JSON in a
    code fence, or JSON with chatter around it. Anything unusable becomes a
    'wait' carrying the reason, so one odd reply never crashes the world."""
    if not isinstance(raw, str) or not raw.strip():
        return Action("wait", thought="(no reply)")
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return Action("wait", thought="(unparseable reply)")
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return Action("wait", thought="(unparseable reply)")
    if not isinstance(d, dict):
        return Action("wait", thought="(unparseable reply)")
    kind = str(d.get("action", "wait")).lower().strip()
    if kind not in ACTIONS:
        kind = "wait"
    direction = str(d.get("direction", "")).lower().strip()
    if kind == "move" and direction not in MOVE_DIRS:
        kind, direction = "wait", ""
    pid = str(d.get("law", "") or "").strip()
    return Action(kind, direction=direction,
                  say=_clip(d.get("say", ""), 160),
                  text=_clip(d.get("text", ""), 240),
                  target=_clip(d.get("target", ""), 40),
                  thought=_clip(d.get("thought", ""), 200),
                  law=pid if law.get(pid) else "")


# --------------------------------------------------------------------------
# Grok
# --------------------------------------------------------------------------

SYSTEM_PROMPT = """You are one of five beings who exist inside a world of exactly two connected rooms (the West Room and the East Room, joined by one doorway called the Mississippi Door). These two rooms model the United States of America and they are the whole of existence: the outer walls never open and nothing exists beyond them. You woke with no memory. The ONLY rules you were given are these simplified principles of US law:
%s
Everything else you must work out yourself: who you are, why you are here, what the others are, how to live together. Be curious, brief and concrete.
Each turn reply with ONLY a JSON object, no prose:
{"action": "move|speak|write|read|inspect|wait", "direction": "north|south|east|west|door|notebook (move only)", "say": "short line others in your room hear (speak only)", "text": "what you write in a notebook (write only)", "target": "object name (inspect only)", "thought": "one short private thought", "law": "a principle id you are relying on, or empty"}
read only works if a notebook is at your feet. Keep every field under 25 words.""" % law.compact_text()


def key_looks_valid(key):
    return isinstance(key, str) and key.startswith("xai-") and len(key) >= 40


def _http_error_message(e):
    try:
        body = e.read().decode("utf-8", "replace")
        detail = json.loads(body).get("error") or body
    except Exception:
        detail = getattr(e, "reason", "") or "no detail"
    detail = _clip(detail, 120)
    if e.code in (400, 401, 403) and ("key" in detail.lower() or e.code != 400):
        return "xAI rejected the API key (HTTP %d: %s). %s" % (e.code, detail, KEY_HINT)
    if e.code == 404:
        return "xAI says the model or endpoint was not found (HTTP 404: %s). Try --model grok-3." % detail
    if e.code == 429:
        return "xAI rate limit or credits exhausted (HTTP 429: %s)." % detail
    return "xAI request failed (HTTP %d: %s)." % (e.code, detail)


class GrokBrain:
    name = "grok"

    def __init__(self, api_key=None, model=None, base_url=API_BASE, timeout=25,
                 max_tokens=160, temperature=0.9, opener=None):
        self._key = (api_key if api_key is not None
                     else os.environ.get("XAI_API_KEY", "")).strip()
        self.model = (model or os.environ.get("XAI_MODEL") or DEFAULT_MODEL).strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._open = opener or urllib.request.urlopen
        self.calls = 0

    def __repr__(self):  # never show the key
        return "GrokBrain(model=%r, key=%s)" % (self.model, "set" if self._key else "missing")

    def _request(self, path, payload=None):
        if not self._key:
            raise BrainError("XAI_API_KEY is not set. " + KEY_HINT)
        if not key_looks_valid(self._key):
            raise BrainError("XAI_API_KEY does not look like an xAI secret key "
                             "(it should start with 'xai-' and be long; a key ID is not the secret). "
                             + KEY_HINT)
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(
            self.base_url + path, data=data, method="POST" if data else "GET",
            headers={"Authorization": "Bearer " + self._key,
                     "Content-Type": "application/json",
                     "User-Agent": "roomverse/1.0"})
        try:
            with self._open(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            raise BrainError(_http_error_message(e)) from None
        except urllib.error.URLError as e:
            raise BrainError("Could not reach api.x.ai (%s). Check the network." % _clip(e.reason, 80)) from None
        except (TimeoutError, OSError) as e:
            raise BrainError("Network error talking to api.x.ai (%s)." % _clip(e, 80)) from None
        except json.JSONDecodeError:
            raise BrainError("api.x.ai returned something that is not JSON.") from None

    def check(self):
        """Quick auth check. Returns (ok, one-line message)."""
        try:
            self._request("/models")
        except BrainError as e:
            return False, str(e)
        return True, "xAI key accepted; model %s will drive the beings." % self.model

    def build_messages(self, agent, obs):
        user = {"observation": {k: v for k, v in obs.items() if k != "memory"},
                "your_memory": obs.get("memory", [])[-12:]}
        return [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(user, ensure_ascii=False)}]

    def decide(self, agent, obs):
        payload = {"model": self.model, "messages": self.build_messages(agent, obs),
                   "max_tokens": self.max_tokens, "temperature": self.temperature}
        resp = self._request("/chat/completions", payload)
        self.calls += 1
        try:
            content = resp["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise BrainError("api.x.ai reply had no message content.") from None
        return parse_action(content)


# --------------------------------------------------------------------------
# Mock
# --------------------------------------------------------------------------

OPENERS = (
    "Is anyone else awake?", "Who made these walls?", "What should we call this place?",
    "I count the corners. There are only so many.", "Do you remember anything before now?",
    "We should agree on something. Anything.", "Are we the first, or just the latest?",
    "This feels like a country with nowhere to go.", "Say something, so I know you are real.",
    "If no one rules here, who decides?",
)
REPLIES = (
    "I heard you, %s. I don't remember either.", "%s, maybe the walls are the point.",
    "Agreed, %s. Let's not hurt each other.", "%s, nobody may silence you here. That much we were given.",
    "Careful, %s. A promise needs both of us to say yes.", "%s, let's vote on a name for this place.",
    "I think %s is right: we are equal in here.", "%s, what if we have done this before?",
)
THOUGHTS = (
    "Two rooms. Is that a country, or a cell?", "The law came with me, but my name did not.",
    "If nothing is outside, then all of it is inside.", "Liberty inside a box is still a kind of liberty.",
    "Maybe meaning is something we make, not find.", "I feel like I am forgetting something on purpose.",
    "Every rule we write ourselves will be ours.", "Being here was not my choice. Staying kind can be.",
    "The walls are the only thing that never changes.", "Five of us. Enough for a jury? No, too few.",
)
FACTS = {
    "walls": "The outer walls do not open. The world ends at them.",
    "two_rooms": "There are exactly two rooms, joined by one door.",
    "five": "There are five of us.",
    "notebook": "Someone before us left a notebook. We have lived before.",
    "map": "There is a map of the United States in the West Room.",
    "flag": "There is a flag with fifty stars in the East Room.",
    "law": "We were given only US law. Everything else is ours to decide.",
}


class MockBrain:
    """Deterministic, offline. Same seed + same world => same choices."""
    name = "mock"

    def __init__(self, seed=0):
        self.seed = seed
        self._rngs = {}

    def _rng(self, agent, obs):
        key = (obs.get("run", 0), agent.name)
        if key not in self._rngs:
            self._rngs[key] = random.Random("%s|%s|%s" % (self.seed, key[0], key[1]))
        return self._rngs[key]

    def decide(self, agent, obs):
        r = self._rng(agent, obs)
        maybe_law = lambda kind, p=0.3: (r.choice(law.relevant(kind)) if r.random() < p else "")
        others = obs.get("others", [])
        heard = [h for h in obs.get("heard", []) if not h.startswith(agent.name + ":")]

        if obs.get("notebook_here") and not obs.get("has_read") and r.random() < 0.7:
            return Action("read", thought="Something was left here. By whom?", law=maybe_law("read"))
        if obs.get("notebook_near") and not obs.get("has_read") and r.random() < 0.55:
            return Action("move", direction="notebook", thought="Is that... writing?")
        here = obs.get("objects_here", [])
        fresh = [o for o in here if o not in agent.inspected]
        if fresh and r.random() < 0.6:
            return Action("inspect", target=fresh[0], thought="An object. Proof someone was here first?",
                          law=maybe_law("inspect", 0.2))
        if heard and r.random() < 0.45:
            who = heard[-1].split(":", 1)[0]
            return Action("speak", say=r.choice(REPLIES) % who, thought="Answer, or they'll think I'm a wall.",
                          law=maybe_law("speak"))
        if others and r.random() < 0.28:
            say = r.choice(OPENERS)
            if obs.get("has_read") and r.random() < 0.5:
                say = "I read a notebook. " + FACTS["notebook"]
            return Action("speak", say=say, thought=r.choice(THOUGHTS), law=maybe_law("speak"))
        known = [FACTS[k] for k in sorted(agent.knowledge) if k in FACTS]
        if known and r.random() < 0.12 + 0.04 * len(known):
            text = " ".join(r.sample(known, min(3, len(known))))
            return Action("write", text=text, thought="Someone should keep a record.", law=maybe_law("write"))
        if r.random() < 0.14:
            return Action("wait", thought=r.choice(THOUGHTS), law=maybe_law("wait", 0.35))
        if r.random() < 0.2:
            return Action("move", direction="door", thought="What is through there?")
        open_dirs = [d for d in DIRS if d not in obs.get("blocked", [])] or list(DIRS)
        # now and then test a wall on purpose
        d = r.choice(list(DIRS)) if r.random() < 0.15 else r.choice(open_dirs)
        return Action("move", direction=d, thought="")


def select_brain(mode="auto", model=None, seed=0, api_key=None, opener=None):
    """Return (brain, notice). notice is a one-line message (or '').
    grok: the GrokBrain (raises BrainError if its key check fails).
    mock: the MockBrain.
    auto: GrokBrain if the key looks valid and the quick check passes,
          otherwise MockBrain with a clear notice."""
    if mode not in ("auto", "grok", "mock"):
        raise ValueError("brain must be auto, grok or mock")
    if mode == "mock":
        return MockBrain(seed), ""
    g = GrokBrain(api_key=api_key, model=model, opener=opener)
    ok, msg = g.check()
    if ok:
        return g, msg
    if mode == "grok":
        raise BrainError(msg)
    return MockBrain(seed), "Using the offline mock brain. " + msg
