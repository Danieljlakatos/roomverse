"""The simulation: ticks the world, applies actions, resets it on schedule.

Every reset_seconds of wall-clock time (or every reset_ticks ticks, for
demos and tests) the whole world is wiped. Only a condensed notebook
survives; it is saved to disk and dropped at a random cell of a random room
in the next world. Fresh beings only learn from it if chance brings one
next to it AND it chooses to read it.
"""

import random
import time

from . import AGENT_COUNT, law, notebook as nb
from .agents import Agent
from .brains import FACTS, BrainError, MockBrain
from .world import DOOR_NAME, World

NAMES = ("Ada", "Bram", "Cleo", "Dov", "Esme", "Finn", "Gale", "Hollis", "Iris", "Jude",
         "Kit", "Lane", "Mara", "Nico", "Odile", "Pax", "Quill", "Rhea", "Sol", "Tamsin")
NOTICE_RADIUS = 1   # a notebook is only noticed from the same or a touching cell
HEARD_KEEP = 4


class Simulation:
    def __init__(self, brain, seed=None, reset_seconds=1800, reset_ticks=None,
                 state_path=None, width=6, height=5, clock=time.monotonic,
                 fallback=True):
        if reset_ticks is None:
            if not isinstance(reset_seconds, (int, float)) or reset_seconds <= 0:
                raise ValueError("reset_seconds must be a positive number")
        elif not isinstance(reset_ticks, int) or reset_ticks < 1:
            raise ValueError("reset_ticks must be a positive integer")
        self.brain = brain
        self.seed = seed
        self.rng = random.Random(seed)
        self.reset_seconds = reset_seconds
        self.reset_ticks = reset_ticks
        self.state_path = state_path
        self.width, self.height = width, height
        self.clock = clock
        self.fallback = fallback
        self.saved = nb.load(state_path) if state_path else None
        self.run = (self.saved["from_run"] + 1) if self.saved else 1
        self.total_ticks = 0
        self.events = []
        self._begin_run()

    # -- run lifecycle ----------------------------------------------------
    def _begin_run(self):
        self.world = World(self.width, self.height)
        names = self.rng.sample(NAMES, AGENT_COUNT)
        self.agents = [Agent(n, self.world.random_cell(self.rng)) for n in names]
        self.notebooks = []
        if self.saved:
            # placed purely by chance: random room, random cell
            self.notebooks.append(nb.Notebook(self.world.random_cell(self.rng), self.saved))
        self.heard = {r: [] for r in ("West Room", "East Room")}
        self.tick_in_run = 0
        self.run_started = self.clock()
        self.rec = {"utterances": [], "laws": [], "discoveries": [], "conclusions": [],
                    "carried": [], "found_by": None}
        self._seen = {a.name: set() for a in self.agents}
        self._emit("run_start", run=self.run, agents=[a.name for a in self.agents],
                   notebook=(self.notebooks[0].pos if self.notebooks else None),
                   notebook_from=(self.saved or {}).get("from_run"))

    def reset(self):
        pages = [p for n in self.notebooks for p in n.pages]
        digest = nb.build_digest(self.run, self.rec["utterances"], self.rec["laws"],
                                 self.rec["discoveries"], pages, self.rec["conclusions"],
                                 self.rec["carried"])
        if self.state_path:
            nb.save(self.state_path, digest)
        self.saved = digest
        self._emit("reset", run=self.run, digest=digest)
        self.run += 1
        self._begin_run()

    def seconds_left(self):
        if self.reset_ticks is not None:
            return None
        return max(0.0, self.reset_seconds - (self.clock() - self.run_started))

    def ticks_left(self):
        return None if self.reset_ticks is None else self.reset_ticks - self.tick_in_run

    def due_for_reset(self):
        if self.reset_ticks is not None:
            return self.tick_in_run >= self.reset_ticks
        return self.clock() - self.run_started >= self.reset_seconds

    # -- events -----------------------------------------------------------
    def _emit(self, etype, **kw):
        kw["type"] = etype
        self.events.append(kw)

    def _discover(self, agent, key):
        agent.knowledge.add(key)
        text = FACTS[key]
        agent.remember("Learned: " + text)
        if text not in self.rec["discoveries"]:
            self.rec["discoveries"].append(text)
            self._emit("discovery", agent=agent.name, key=key, text=text)

    # -- observation ------------------------------------------------------
    def notebook_at(self, pos, radius=0):
        for n in self.notebooks:
            if World.near(pos, n.pos, radius):
                return n
        return None

    def observe(self, agent):
        room, x, y = agent.pos
        others = [a for a in self.agents if a is not agent and a.pos[0] == room]
        for o in others:
            self._seen[agent.name].add(o.name)
        near = self.notebook_at(agent.pos, NOTICE_RADIUS)
        objs_here = [self.world.objects[agent.pos][0]] if agent.pos in self.world.objects else []
        visible = [v[0] for k, v in self.world.objects.items() if k[0] == room]
        door = self.world.door_cell(room)
        return {
            "run": self.run, "tick": self.tick_in_run, "you": agent.name,
            "room": room, "position": [x, y], "room_size": [self.world.width, self.world.height],
            "doorway": {"position": [door[1], door[2]], "leads_to":
                        "East Room" if room == "West Room" else "West Room"},
            "blocked": self.world.blocked_dirs(agent.pos),
            "others": [{"name": o.name, "position": [o.pos[1], o.pos[2]],
                        "last_said": o.last_said} for o in others],
            "heard": list(self.heard[room][-HEARD_KEEP:]),
            "objects_here": objs_here, "objects_in_room": visible,
            "notebook_here": bool(self.notebook_at(agent.pos, 0)),
            "notebook_near": bool(near), "has_read": agent.has_read_notebook,
            "memory": agent.memory[-12:],
        }

    # -- the tick ---------------------------------------------------------
    def _decide(self, agent, obs):
        try:
            return self.brain.decide(agent, obs)
        except BrainError as e:
            if not self.fallback or isinstance(self.brain, MockBrain):
                raise
            self.brain = MockBrain(self.seed if self.seed is not None else 0)
            self._emit("brain_fallback", message=str(e))
            return self.brain.decide(agent, obs)

    def tick(self):
        """Advance one tick. Returns the events it produced."""
        self.events = []
        self.tick_in_run += 1
        self.total_ticks += 1
        order = list(self.agents)
        self.rng.shuffle(order)
        for agent in order:
            obs = self.observe(agent)
            self._apply(agent, self._decide(agent, obs))
        for a in self.agents:
            if len(self._seen[a.name]) >= AGENT_COUNT - 1 and "five" not in a.knowledge:
                self._discover(a, "five")
        if self.due_for_reset():
            self.reset()
        return self.events

    def _apply(self, agent, act):
        kind = act.kind
        ev = {"agent": agent.name, "kind": kind, "thought": act.thought, "room": agent.pos[0]}
        if kind == "move":
            direction = act.direction
            if direction == "notebook":
                n = self.notebook_at(agent.pos, NOTICE_RADIUS)
                direction = self.world.dir_toward(agent.pos, n.pos) if n else None
                if direction is None:
                    direction = "stay"
            if direction == "stay":
                outcome, new = "stayed", agent.pos
            else:
                new, outcome = self.world.move(agent.pos, direction)
            agent.pos = new
            ev.update(direction=direction, outcome=outcome, to=new)
            if outcome == "wall":
                agent.remember("The %s wall did not move." % direction)
                self._discover(agent, "walls")
            elif outcome == "crossed":
                agent.remember("Went through %s into the %s." % (DOOR_NAME, new[0]))
                self._discover(agent, "two_rooms")
        elif kind == "speak" and act.say:
            line = "%s: %s" % (agent.name, act.say)
            agent.last_said = act.say
            self.heard[agent.pos[0]].append(line)
            del self.heard[agent.pos[0]][:-HEARD_KEEP]
            self.rec["utterances"].append(line)
            for o in self.agents:
                if o is not agent and o.pos[0] == agent.pos[0]:
                    o.remember("Heard " + line)
            agent.remember("I said: " + act.say)
            ev.update(say=act.say)
        elif kind == "write" and act.text:
            n = self.notebook_at(agent.pos, 0)
            created = n is None
            if created:
                n = nb.Notebook(agent.pos)
                self.notebooks.append(n)
            n.write(agent.name, act.text)
            agent.remember("I wrote: " + act.text)
            ev.update(text=act.text, created=created, at=agent.pos)
        elif kind == "read":
            n = self.notebook_at(agent.pos, 0)
            if n is None:
                agent.remember("I reached for a notebook, but nothing is here.")
                ev.update(found=False)
            else:
                lines = n.read_lines()
                first = not agent.has_read_notebook
                agent.has_read_notebook = True
                for ln in lines[:12]:
                    agent.remember("Notebook: " + ln)
                for key, text in FACTS.items():
                    if any(text in ln for ln in lines):
                        agent.knowledge.add(key)
                ev.update(found=True, lines=lines, inherited=n.digest is not None)
                if n.digest is not None:
                    if self.rec["found_by"] is None:
                        self.rec["found_by"] = agent.name
                        self.rec["carried"].extend(lines[1:7])
                        self._emit("notebook_found", agent=agent.name,
                                   from_run=n.digest.get("from_run"), tick=self.tick_in_run)
                    self._discover(agent, "notebook")
                elif first:
                    agent.remember("Someone in this world wrote this. Not me.")
        elif kind == "inspect":
            here = self.world.objects.get(agent.pos)
            if here and (not act.target or act.target.lower() in here[0]):
                agent.inspected.add(here[0])
                agent.remember("I inspected the %s: %s" % here)
                ev.update(target=here[0], description=here[1])
                self._discover(agent, here[0])
            else:
                ev.update(target=act.target or "?", description="nothing like that here")
        else:
            ev["kind"] = "wait"
            if act.thought:
                agent.remember("Thought: " + act.thought)
                self.rec["conclusions"].append("%s: %s" % (agent.name, act.thought))
        self._emit("action", **ev)
        p = law.get(act.law) if act.law else None
        if p:
            self.rec["laws"].append(p.id)
            agent.remember("I relied on: " + p.name)
            if "law" not in agent.knowledge:
                self._discover(agent, "law")
            self._emit("law", agent=agent.name, id=p.id, name=p.name, source=p.source)
