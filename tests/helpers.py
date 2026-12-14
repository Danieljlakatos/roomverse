import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from roomverse.brains import Action  # noqa: E402


class ScriptBrain:
    """Brain that returns a fixed action (or calls a function) for tests."""
    name = "script"

    def __init__(self, fn):
        self.fn = fn

    def decide(self, agent, obs):
        return self.fn(agent, obs)


def always(kind, **kw):
    return ScriptBrain(lambda agent, obs: Action(kind, **kw))


class FakeClock:
    def __init__(self, t=0.0):
        self.t = t

    def __call__(self):
        return self.t
