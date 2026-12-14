"""A being in the world. Memory lives only as long as the current run."""

MEMORY_CAP = 40


class Agent:
    def __init__(self, name, pos):
        self.name = name
        self.pos = pos
        self.memory = []          # what it remembers this run (wiped on reset)
        self.knowledge = set()    # discovery keys it personally knows
        self.last_said = ""
        self.has_read_notebook = False
        self.inspected = set()

    def remember(self, line):
        if not line:
            return
        self.memory.append(str(line)[:200])
        if len(self.memory) > MEMORY_CAP:
            del self.memory[: len(self.memory) - MEMORY_CAP]

    def __repr__(self):
        return "Agent(%s @ %s)" % (self.name, self.pos)
