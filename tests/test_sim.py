import json
import os
import shutil
import tempfile
import unittest

from helpers import FakeClock, ScriptBrain, always
from roomverse import AGENT_COUNT, notebook as nb
from roomverse.brains import Action, MockBrain
from roomverse.sim import Simulation
from roomverse.world import EAST, WEST


class SimBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="roomverse-test-")
        self.path = os.path.join(self.tmp, "state", "notebook.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class PopulationAndConfinement(SimBase):
    def test_exactly_five_agents_every_run(self):
        sim = Simulation(MockBrain(1), seed=1, reset_ticks=3, state_path=self.path)
        for _ in range(12):
            sim.tick()
            self.assertEqual(len(sim.agents), AGENT_COUNT)
            self.assertEqual(AGENT_COUNT, 5)
            self.assertEqual(len({a.name for a in sim.agents}), 5)

    def test_agents_never_leave_two_rooms(self):
        sim = Simulation(MockBrain(9), seed=9, reset_ticks=40, state_path=self.path)
        rooms = set()
        for _ in range(200):
            sim.tick()
            for a in sim.agents:
                self.assertTrue(sim.world.in_bounds(a.pos), a.pos)
                rooms.add(a.pos[0])
        self.assertEqual(rooms, {WEST, EAST})

    def test_wall_bumps_recorded(self):
        brain = always("move", direction="north")
        sim = Simulation(brain, seed=1, reset_ticks=100)
        for _ in range(8):
            sim.tick()
        self.assertTrue(all(a.pos[2] == 0 for a in sim.agents))
        self.assertTrue(all("walls" in a.knowledge for a in sim.agents))


class ResetAndNotebook(SimBase):
    def test_reset_by_ticks_wipes_everything(self):
        brain = always("speak", say="I exist.")
        sim = Simulation(brain, seed=4, reset_ticks=3, state_path=self.path)
        sim.tick(); sim.tick()
        old = list(sim.agents)
        self.assertTrue(all(a.memory for a in old))
        evs = sim.tick()
        self.assertIn("reset", [e["type"] for e in evs])
        self.assertEqual(sim.run, 2)
        self.assertEqual(sim.tick_in_run, 0)
        for a in sim.agents:
            self.assertNotIn(a, old)
            self.assertEqual(a.memory, [])
            self.assertEqual(a.knowledge, set())
            self.assertFalse(a.has_read_notebook)
        self.assertEqual(sim.heard, {WEST: [], EAST: []})
        self.assertEqual(sim.rec["utterances"], [])
        # only the surviving notebook exists in the new world
        self.assertEqual(len(sim.notebooks), 1)
        self.assertEqual(sim.notebooks[0].pages, [])
        self.assertIn("I exist.", " ".join(sim.notebooks[0].digest["lines"]))

    def test_reset_by_wall_clock(self):
        clock = FakeClock(100.0)
        sim = Simulation(MockBrain(1), seed=1, reset_seconds=1800, clock=clock)
        clock.t = 100 + 1799
        sim.tick()
        self.assertEqual(sim.run, 1)
        self.assertAlmostEqual(sim.seconds_left(), 1.0)
        clock.t = 100 + 1800
        evs = sim.tick()
        self.assertIn("reset", [e["type"] for e in evs])
        self.assertEqual(sim.run, 2)
        self.assertAlmostEqual(sim.seconds_left(), 1800.0)

    def test_notebook_persists_to_disk_and_survives_restart(self):
        brain = always("write", text="We were given only US law. Everything else is ours to decide.")
        sim = Simulation(brain, seed=2, reset_ticks=2, state_path=self.path)
        sim.tick(); sim.tick()
        with open(self.path) as f:
            d = json.load(f)
        self.assertEqual(d["from_run"], 1)
        self.assertTrue(d["pages"])
        # a brand-new process picks it up and continues the run count
        sim2 = Simulation(MockBrain(0), seed=99, reset_ticks=5, state_path=self.path)
        self.assertEqual(sim2.run, 2)
        self.assertEqual(sim2.notebooks[0].digest["from_run"], 1)

    def test_notebook_placement_is_random_across_rooms_and_cells(self):
        nb.save(self.path, nb.build_digest(1, ["a: hi"], [], [], [], [], []))
        rooms, cells = set(), set()
        for s in range(80):
            sim = Simulation(MockBrain(s), seed=s, reset_ticks=5, state_path=self.path)
            p = sim.notebooks[0].pos
            self.assertTrue(sim.world.in_bounds(p))
            rooms.add(p[0])
            cells.add(p)
        self.assertEqual(rooms, {WEST, EAST})
        self.assertGreater(len(cells), 25)

    def test_notebook_not_handed_over(self):
        nb.save(self.path, nb.build_digest(1, [], [], ["There are five of us."], [], [], []))
        brain = always("wait", thought="...")
        sim = Simulation(brain, seed=3, reset_ticks=99, state_path=self.path)
        for _ in range(5):
            sim.tick()
        self.assertTrue(all(not a.has_read_notebook for a in sim.agents))
        self.assertTrue(all(not any("Notebook" in m for m in a.memory) for a in sim.agents))

    def test_read_only_works_at_the_notebook(self):
        nb.save(self.path, nb.build_digest(1, [], [], ["There are five of us."], [], [], []))
        sim = Simulation(always("read"), seed=3, reset_ticks=99, state_path=self.path)
        note = sim.notebooks[0]
        a, b = sim.agents[0], sim.agents[1]
        a.pos = note.pos
        b.pos = (note.pos[0], (note.pos[1] + 2) % 6, (note.pos[2] + 2) % 5)
        for o in sim.agents[2:]:
            o.pos = (EAST if note.pos[0] == WEST else WEST, 0, 0)
        evs = sim.tick()
        self.assertTrue(a.has_read_notebook)
        self.assertFalse(b.has_read_notebook)
        found = [e for e in evs if e["type"] == "notebook_found"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["agent"], a.name)
        self.assertIn("five", a.knowledge)
        self.assertTrue(sim.rec["carried"])

    def test_noticed_only_when_close(self):
        nb.save(self.path, nb.build_digest(1, [], [], [], [], [], []))
        sim = Simulation(always("wait"), seed=5, reset_ticks=99, state_path=self.path)
        note = sim.notebooks[0]
        ag = sim.agents[0]
        other_room = EAST if note.pos[0] == WEST else WEST
        ag.pos = (other_room, note.pos[1], note.pos[2])
        self.assertFalse(sim.observe(ag)["notebook_near"])
        ag.pos = note.pos
        o = sim.observe(ag)
        self.assertTrue(o["notebook_here"] and o["notebook_near"])

    def test_discovery_is_chance_not_certain(self):
        nb.save(self.path, nb.build_digest(7, [], [], ["There are five of us."], [], [], []))
        found = 0
        for s in range(30):
            sim = Simulation(MockBrain(s), seed=s, reset_ticks=12, state_path=os.path.join(self.tmp, "x%d.json" % s))
            sim.saved = nb.load(self.path)
            sim._begin_run()
            hit = False
            for _ in range(11):
                if any(e["type"] == "notebook_found" for e in sim.tick()):
                    hit = True
            found += hit
        self.assertGreater(found, 0)    # sometimes found ...
        self.assertLess(found, 30)      # ... but never guaranteed

    def test_continuity_chain_carries_forward(self):
        nb.save(self.path, nb.build_digest(1, [], [], ["There are five of us."], [], [], []))
        sim = Simulation(always("read"), seed=8, reset_ticks=1, state_path=self.path)
        sim.agents[0].pos = sim.notebooks[0].pos
        sim.tick()   # read, then reset
        d = nb.load(self.path)
        self.assertEqual(d["from_run"], 2)
        self.assertIn("There are five of us.", d["carried"])

    def test_corrupt_notebook_reported(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w") as f:
            f.write("{not json")
        with self.assertRaises(ValueError):
            Simulation(MockBrain(0), state_path=self.path)

    def test_bad_config(self):
        with self.assertRaises(ValueError):
            Simulation(MockBrain(0), reset_seconds=0)
        with self.assertRaises(ValueError):
            Simulation(MockBrain(0), reset_ticks=0)

    def test_digest_is_condensed(self):
        sim = Simulation(ScriptBrain(lambda a, o: Action("speak", say="line %d %s" % (o["tick"], a.name))),
                         seed=1, reset_ticks=30, state_path=self.path)
        for _ in range(30):
            sim.tick()
        d = nb.load(self.path)
        self.assertLessEqual(len(d["lines"]), nb.CAPS["lines"])
        self.assertLess(os.path.getsize(self.path), 6000)


if __name__ == "__main__":
    unittest.main()
