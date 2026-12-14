"""Terminal front end. Narrow, colorful output that reads well in Termux."""

import argparse
import os
import sys
import time

from . import __version__, law, notebook as nb
from .brains import DEFAULT_MODEL, BrainError, MockBrain, GrokBrain, select_brain
from .sim import Simulation
from .world import DOOR_NAME

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE_DIR = os.path.join(HERE, "state")
REAL_NOTEBOOK = os.path.join(STATE_DIR, "notebook.json")
DEMO_NOTEBOOK = os.path.join(STATE_DIR, "demo_notebook.json")
DEMO_SEED, DEMO_TICKS, DEMO_RESET_TICKS = 7, 36, 12


class Painter:
    CODES = {"dim": "2", "bold": "1", "red": "91", "green": "92", "yellow": "93",
             "blue": "94", "magenta": "95", "cyan": "96"}

    def __init__(self, color=True, plain=False, out=None):
        self.out = out or sys.stdout
        self.color = color
        self.plain = plain

    def c(self, text, *styles):
        if not self.color or not styles:
            return text
        return "\033[%sm%s\033[0m" % (";".join(self.CODES[s] for s in styles), text)

    def icon(self, fancy, ascii_):
        return ascii_ if self.plain else fancy

    def line(self, text=""):
        print(text, file=self.out)
        try:
            self.out.flush()
        except Exception:
            pass


def _fmt_left(sim):
    s = sim.seconds_left()
    if s is None:
        return "reset in %d ticks" % sim.ticks_left()
    return "reset in %02d:%02d" % (int(s) // 60, int(s) % 60)


def render_header(p, sim):
    bar = p.icon("━━", "==")
    p.line(p.c("%s RUN %d %s %s %s tick %d" % (bar, sim.run, bar, _fmt_left(sim), bar, sim.tick_in_run),
               "bold", "cyan"))
    for room in ("West Room", "East Room"):
        names = ["%s(%d,%d)" % (a.name, a.pos[1], a.pos[2]) for a in sim.agents if a.pos[0] == room]
        p.line(p.c("  %s: " % room, "dim") + (" ".join(names) or p.c("empty", "dim")))


def render_event(p, ev):
    t = ev["type"]
    if t == "run_start":
        p.line()
        p.line(p.c(p.icon("✦✦✦", "***") + " WORLD #%d BEGINS " % ev["run"] + p.icon("✦✦✦", "***"),
                   "bold", "magenta"))
        p.line("  Five new minds wake with nothing: " + ", ".join(ev["agents"]))
        if ev["notebook"]:
            r, x, y = ev["notebook"]
            p.line(p.c("  (Unseen by them, a notebook from world #%s lies in the %s at %d,%d.)"
                       % (ev["notebook_from"], r, x, y), "dim"))
        else:
            p.line(p.c("  No notebook exists. Nothing came before, as far as anyone can know.", "dim"))
    elif t == "action":
        a, k = ev["agent"], ev["kind"]
        th = (p.c("  ~ " + ev["thought"], "dim")) if ev.get("thought") else ""
        if k == "move":
            if ev["outcome"] == "crossed":
                p.line("  %s %s passes through %s into the %s" % (p.icon("🚪", ">>"), p.c(a, "bold"), DOOR_NAME, ev["to"][0]) + th)
            elif ev["outcome"] == "wall":
                p.line("  %s %s pushes the %s wall. It does not move." % (p.icon("🧱", "##"), p.c(a, "bold"), ev["direction"]) + th)
            elif th:
                where = {"door": "heads for the door", "stay": "stands still"}.get(
                    ev["direction"], "walks " + ev["direction"])
                p.line("  %s %s %s" % (p.icon("·", "."), a, where) + th)
        elif k == "speak":
            p.line("  %s %s: %s" % (p.icon("💬", "\""), p.c(a, "bold"), p.c('"%s"' % ev["say"], "yellow")))
        elif k == "write":
            what = "starts a new notebook" if ev["created"] else "writes in the notebook"
            p.line("  %s %s %s: %s" % (p.icon("✍", "w"), p.c(a, "bold"), what, p.c(ev["text"], "green")))
        elif k == "read":
            if not ev["found"]:
                p.line("  %s %s gropes for a notebook that isn't there." % (p.icon("✋", "?"), a))
            elif not ev.get("inherited"):
                p.line("  %s %s reads a notebook written in this world." % (p.icon("📖", "r"), p.c(a, "bold")))
            else:
                p.line("  %s %s reads:" % (p.icon("📖", "r"), p.c(a, "bold")))
                for ln in ev["lines"][1:4]:
                    p.line(p.c("      | " + ln, "green"))
        elif k == "inspect":
            p.line("  %s %s inspects the %s: %s" % (p.icon("🔍", "i"), p.c(a, "bold"), ev["target"], ev["description"]))
        elif k == "wait" and ev.get("thought"):
            p.line("  %s %s reflects" % (p.icon("🌀", "~"), p.c(a, "bold")) + th)
    elif t == "law":
        p.line("  %s %s invokes %s (%s)" % (p.icon("⚖", "L"), ev["agent"], p.c(ev["name"], "blue"), ev["source"]))
    elif t == "discovery":
        p.line(p.c("  %s DISCOVERY by %s: %s" % (p.icon("★", "*"), ev["agent"], ev["text"]), "cyan"))
    elif t == "notebook_found":
        p.line(p.c("  %s NOTEBOOK DISCOVERED! %s found the notebook from world #%s by chance."
                   % (p.icon("📓", "!!"), ev["agent"], ev["from_run"]), "bold", "green"))
    elif t == "brain_fallback":
        p.line(p.c("  ! Grok brain failed: %s" % ev["message"], "red"))
        p.line(p.c("  ! Switched to the offline mock brain for the rest of this session.", "red"))
    elif t == "reset":
        d = ev["digest"]
        p.line()
        p.line(p.c(p.icon("⟲⟲⟲", "<<<") + " RESET. World #%d is erased. Every mind is wiped." % ev["run"], "bold", "red"))
        p.line("  Only a notebook survives: %d discoveries, %d lines, %d laws, %d pages, %d carried forward."
               % (len(d["discoveries"]), len(d["lines"]), len(d["laws_invoked"]), len(d["pages"]), len(d["carried"])))


def run_session(sim, painter, ticks=None, delay=0.0, header_every=1):
    """Tick until ticks are done (or forever if None). Ctrl-C stops cleanly."""
    for ev in sim.events:
        render_event(painter, ev)
    n = 0
    try:
        while ticks is None or n < ticks:
            render_header(painter, sim) if n % header_every == 0 else None
            for ev in sim.tick():
                render_event(painter, ev)
            n += 1
            if delay > 0 and (ticks is None or n < ticks):
                time.sleep(delay)
    except KeyboardInterrupt:
        painter.line()
        painter.line("Stopped. The last saved notebook is kept for next time.")
    return n


def build_parser():
    ap = argparse.ArgumentParser(
        prog="python3 -m roomverse",
        description="Five minds in a two-room United States. Every reset wipes them; a notebook may survive.")
    m = ap.add_mutually_exclusive_group()
    m.add_argument("--demo", action="store_true", help="short self-contained run (mock brain, deterministic)")
    m.add_argument("--run", action="store_true", help="the real continuous loop with 30-minute resets")
    m.add_argument("--check-key", action="store_true", help="test XAI_API_KEY against xAI and exit")
    m.add_argument("--notebook", action="store_true", help="print the saved notebook and exit")
    m.add_argument("--laws", action="store_true", help="list the US-law reference principles and exit")
    ap.add_argument("--brain", choices=("auto", "grok", "mock"), default=None,
                    help="what drives the minds (default: auto for --run, mock for --demo)")
    ap.add_argument("--model", default=None, help="xAI model (default: $XAI_MODEL or %s)" % DEFAULT_MODEL)
    ap.add_argument("--reset-seconds", type=float, default=1800, help="wall-clock seconds between resets (default 1800)")
    ap.add_argument("--reset-ticks", type=int, default=None, help="reset every N ticks instead of by clock")
    ap.add_argument("--ticks", type=int, default=None, help="stop after N ticks")
    ap.add_argument("--tick-seconds", type=float, default=None, help="pause between ticks (run default: 3 mock, 6 grok)")
    ap.add_argument("--seed", type=int, default=None, help="random seed (reproducible worlds)")
    ap.add_argument("--fresh", action="store_true", help="--run: discard the saved notebook first")
    ap.add_argument("--no-color", action="store_true", help="no ANSI colors")
    ap.add_argument("--plain", action="store_true", help="ASCII markers instead of emoji")
    ap.add_argument("--version", action="version", version="roomverse " + __version__)
    return ap


def _check_args(ap, a):
    if a.reset_seconds <= 0:
        ap.error("--reset-seconds must be > 0")
    for name in ("reset_ticks", "ticks"):
        v = getattr(a, name)
        if v is not None and v < 1:
            ap.error("--%s must be >= 1" % name.replace("_", "-"))
    if a.tick_seconds is not None and a.tick_seconds < 0:
        ap.error("--tick-seconds must be >= 0")


def cmd_demo(a, p):
    if os.path.exists(DEMO_NOTEBOOK):
        os.remove(DEMO_NOTEBOOK)   # demo always starts from nothing
    seed = DEMO_SEED if a.seed is None else a.seed
    brain, notice = select_brain(a.brain or "mock", model=a.model, seed=seed)
    if notice:
        p.line(p.c(notice, "yellow"))
    sim = Simulation(brain, seed=seed, reset_ticks=a.reset_ticks or DEMO_RESET_TICKS,
                     state_path=DEMO_NOTEBOOK)
    p.line(p.c("ROOMVERSE demo: %s brain, seed %d, reset every %d ticks."
               % (sim.brain.name, seed, sim.reset_ticks), "bold"))
    run_session(sim, p, ticks=a.ticks or DEMO_TICKS, delay=a.tick_seconds or 0.0)
    p.line()
    p.line("Demo over. %d resets happened. Real mode: python3 -m roomverse --run" % (sim.run - 1))
    return 0


def cmd_run(a, p):
    if a.fresh and os.path.exists(REAL_NOTEBOOK):
        os.remove(REAL_NOTEBOOK)
    try:
        brain, notice = select_brain(a.brain or "auto", model=a.model,
                                     seed=a.seed if a.seed is not None else 0)
    except BrainError as e:
        p.line(p.c("Grok brain unavailable: %s" % e, "red"))
        p.line("Run with --brain auto (falls back to the mock brain) or --brain mock.")
        return 2
    if notice:
        p.line(p.c(notice, "yellow"))
    try:
        sim = Simulation(brain, seed=a.seed, reset_seconds=a.reset_seconds,
                         reset_ticks=a.reset_ticks, state_path=REAL_NOTEBOOK)
    except ValueError as e:
        p.line(p.c(str(e), "red"))
        p.line("Fix or delete it, or start over with --fresh.")
        return 2
    delay = a.tick_seconds if a.tick_seconds is not None else (6.0 if isinstance(brain, GrokBrain) else 3.0)
    every = ("every %d ticks" % a.reset_ticks) if a.reset_ticks else ("every %g min" % (a.reset_seconds / 60))
    p.line(p.c("ROOMVERSE live: %s brain, world resets %s. Ctrl-C to stop." % (brain.name, every), "bold"))
    run_session(sim, p, ticks=a.ticks, delay=delay)
    return 0


def cmd_notebook(p, path=None):
    path = path or REAL_NOTEBOOK
    try:
        d = nb.load(path)
    except ValueError as e:
        p.line(str(e))
        return 2
    if not d:
        p.line("No notebook saved yet. One appears after the first reset of --run.")
        return 0
    p.line(p.c("Notebook from world #%s (%s)" % (d["from_run"], d["written_at"]), "bold"))
    for k in ("discoveries", "conclusions", "lines", "pages", "laws_invoked", "carried"):
        if d.get(k):
            p.line(p.c(k.replace("_", " ") + ":", "cyan"))
            for item in d[k]:
                p.line("  - " + item)
    return 0


def cmd_laws(p):
    p.line(p.c(law.DISCLAIMER, "yellow"))
    for pr in law.PRINCIPLES:
        p.line(p.c("%s" % pr.name, "bold") + p.c("  [%s] %s" % (pr.id, pr.source), "dim"))
        p.line("  " + pr.summary)
    return 0


def cmd_check_key(a, p):
    ok, msg = GrokBrain(model=a.model).check()
    p.line(p.c(msg, "green" if ok else "red"))
    return 0 if ok else 1


def menu(a, p):
    p.line(p.c("ROOMVERSE " + __version__, "bold", "magenta") + "  five minds, two rooms, one notebook")
    opts = (("1", "Demo (offline, about 36 ticks)"), ("2", "Live run (30-minute resets)"),
            ("3", "Check my xAI key"), ("4", "Read the saved notebook"),
            ("5", "The US-law principles they're given"), ("q", "Quit"))
    while True:
        p.line()
        for k, label in opts:
            p.line("  %s) %s" % (k, label))
        try:
            choice = input("> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            p.line()
            return 0
        if choice == "1":
            cmd_demo(a, p)
        elif choice == "2":
            return cmd_run(a, p)
        elif choice == "3":
            cmd_check_key(a, p)
        elif choice == "4":
            cmd_notebook(p)
        elif choice == "5":
            cmd_laws(p)
        elif choice in ("q", "quit", "exit"):
            return 0
        else:
            p.line("Pick 1-5 or q.")


def main(argv=None, out=None):
    ap = build_parser()
    a = ap.parse_args(argv)
    _check_args(ap, a)
    out = out or sys.stdout
    color = not a.no_color and hasattr(out, "isatty") and out.isatty() and not os.environ.get("NO_COLOR")
    p = Painter(color=color, plain=a.plain, out=out)
    if a.demo:
        return cmd_demo(a, p)
    if a.run:
        return cmd_run(a, p)
    if a.check_key:
        return cmd_check_key(a, p)
    if a.notebook:
        return cmd_notebook(p)
    if a.laws:
        return cmd_laws(p)
    if not sys.stdin.isatty():
        ap.print_help(out)
        return 0
    return menu(a, p)
