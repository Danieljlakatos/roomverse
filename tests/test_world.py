import random
import unittest

from helpers import always  # noqa: F401  (sets sys.path)
from roomverse.world import EAST, ROOMS, WEST, World


class WorldTests(unittest.TestCase):
    def setUp(self):
        self.w = World(6, 5)

    def test_exactly_two_rooms(self):
        self.assertEqual(ROOMS, (WEST, EAST))
        self.assertEqual(len(self.w.cells()), 2 * 6 * 5)

    def test_outer_walls_never_open(self):
        rng = random.Random(1)
        for cell in self.w.cells():
            for d in ("north", "south", "east", "west", "door"):
                new, outcome = self.w.move(cell, d)
                self.assertTrue(self.w.in_bounds(new), (cell, d, new))
                self.assertIn(outcome, ("moved", "crossed", "wall"))
        # long random walk never escapes
        pos = self.w.random_cell(rng)
        for _ in range(5000):
            pos, _o = self.w.move(pos, rng.choice(["north", "south", "east", "west", "door"]))
            self.assertTrue(self.w.in_bounds(pos))

    def test_corner_walls(self):
        self.assertEqual(self.w.move((WEST, 0, 0), "north"), ((WEST, 0, 0), "wall"))
        self.assertEqual(self.w.move((WEST, 0, 0), "west"), ((WEST, 0, 0), "wall"))
        self.assertEqual(self.w.move((EAST, 5, 4), "east"), ((EAST, 5, 4), "wall"))

    def test_only_the_doorway_connects_rooms(self):
        crossings = []
        for cell in self.w.cells():
            for d in ("north", "south", "east", "west"):
                new, outcome = self.w.move(cell, d)
                if new[0] != cell[0]:
                    crossings.append((cell, d, new))
                    self.assertEqual(outcome, "crossed")
        self.assertEqual(sorted(crossings), sorted([
            ((WEST, 5, 2), "east", (EAST, 0, 2)),
            ((EAST, 0, 2), "west", (WEST, 5, 2)),
        ]))

    def test_east_wall_of_west_room_is_solid_except_door(self):
        for y in range(5):
            new, outcome = self.w.move((WEST, 5, y), "east")
            self.assertEqual(outcome, "crossed" if y == 2 else "wall")

    def test_door_direction_walks_and_crosses(self):
        pos = (WEST, 0, 0)
        for _ in range(20):
            pos, outcome = self.w.move(pos, "door")
            if outcome == "crossed":
                break
        self.assertEqual(pos, (EAST, 0, 2))

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            World(1, 5)
        with self.assertRaises(ValueError):
            World(6, 99)
        with self.assertRaises(ValueError):
            self.w.move(("Mexico", 0, 0), "north")
        self.assertEqual(self.w.move((WEST, 1, 1), "up")[1], "wall")


if __name__ == "__main__":
    unittest.main()
