"""The world: exactly two rooms joined by one doorway. Nothing else exists.

A position is a tuple (room, x, y). The West Room sits left of the East Room;
the doorway (the "Mississippi Door") joins the west room's right-hand door
cell to the east room's left-hand door cell. Outer walls never open.
"""

WEST = "West Room"
EAST = "East Room"
ROOMS = (WEST, EAST)
DOOR_NAME = "the Mississippi Door"

DIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}

MIN_SIDE, MAX_SIDE = 2, 20


class World:
    def __init__(self, width=6, height=5, objects=True):
        for v, n in ((width, "width"), (height, "height")):
            if not isinstance(v, int) or isinstance(v, bool) or not MIN_SIDE <= v <= MAX_SIDE:
                raise ValueError("%s must be an int in %d..%d, got %r" % (n, MIN_SIDE, MAX_SIDE, v))
        self.width = width
        self.height = height
        self.door_y = height // 2
        self.objects = {}
        if objects:
            # Minimal and neutral: the world is empty apart from these two.
            self.objects[(WEST, 1, 1)] = (
                "map", "a hand-drawn map of the United States. There is no 'you are here' mark.")
            self.objects[(EAST, width - 2, height - 2)] = (
                "flag", "a folded flag with fifty stars and thirteen stripes. There is no pole.")

    # -- geometry ---------------------------------------------------------
    def door_cell(self, room):
        if room == WEST:
            return (WEST, self.width - 1, self.door_y)
        if room == EAST:
            return (EAST, 0, self.door_y)
        raise ValueError("no such room: %r" % (room,))

    def in_bounds(self, pos):
        if not (isinstance(pos, tuple) and len(pos) == 3):
            return False
        room, x, y = pos
        return room in ROOMS and 0 <= x < self.width and 0 <= y < self.height

    def cells(self):
        return [(r, x, y) for r in ROOMS for y in range(self.height) for x in range(self.width)]

    def random_cell(self, rng, room=None):
        room = room if room is not None else rng.choice(ROOMS)
        return (room, rng.randrange(self.width), rng.randrange(self.height))

    def move(self, pos, direction):
        """Try one step. Returns (new_pos, outcome) with outcome in
        'moved', 'crossed' (went through the door) or 'wall'."""
        if not self.in_bounds(pos):
            raise ValueError("position outside the world: %r" % (pos,))
        if direction == "door":
            direction = self.dir_toward(pos, self.door_cell(pos[0]))
            if direction is None:  # standing in the doorway: step through
                direction = "east" if pos[0] == WEST else "west"
        if direction not in DIRS:
            return pos, "wall"
        room, x, y = pos
        dx, dy = DIRS[direction]
        if room == WEST and (x, y) == (self.width - 1, self.door_y) and direction == "east":
            return (EAST, 0, self.door_y), "crossed"
        if room == EAST and (x, y) == (0, self.door_y) and direction == "west":
            return (WEST, self.width - 1, self.door_y), "crossed"
        nx, ny = x + dx, y + dy
        if 0 <= nx < self.width and 0 <= ny < self.height:
            return (room, nx, ny), "moved"
        return pos, "wall"

    def blocked_dirs(self, pos):
        return [d for d in DIRS if self.move(pos, d)[1] == "wall"]

    def dir_toward(self, pos, target):
        """Direction of one step from pos toward target (same room, or via
        the door). None if already there."""
        if pos == target:
            return None
        if pos[0] != target[0]:
            door = self.door_cell(pos[0])
            if pos == door:
                return "east" if pos[0] == WEST else "west"
            target = door
        _, x, y = pos
        _, tx, ty = target
        if abs(tx - x) >= abs(ty - y):
            return "east" if tx > x else "west"
        return "south" if ty > y else "north"

    @staticmethod
    def near(a, b, radius=1):
        return a[0] == b[0] and max(abs(a[1] - b[1]), abs(a[2] - b[2])) <= radius
