import io
import json
import os
import unittest
import urllib.error

from helpers import always  # noqa: F401
from roomverse.agents import Agent
from roomverse.brains import (BrainError, GrokBrain, MockBrain, parse_action,
                              select_brain)
from roomverse.sim import Simulation

GOOD_KEY = "xai-" + "a" * 76


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def opener_returning(obj, record=None):
    def _open(req, timeout=None):
        if record is not None:
            record.append(req)
        return FakeResp(json.dumps(obj).encode())
    return _open


def opener_http_error(code, body):
    def _open(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, code, "err", {}, io.BytesIO(json.dumps(body).encode()))
    return _open


def opener_offline(req, timeout=None):
    raise urllib.error.URLError("Name or service not known")


class ParseTests(unittest.TestCase):
    def test_plain_json(self):
        a = parse_action('{"action":"speak","say":"hello","law":"free_speech","thought":"hm"}')
        self.assertEqual((a.kind, a.say, a.law), ("speak", "hello", "free_speech"))

    def test_fenced_and_chatty(self):
        a = parse_action('Sure!\n```json\n{"action":"move","direction":"door"}\n```')
        self.assertEqual((a.kind, a.direction), ("move", "door"))

    def test_garbage_becomes_wait(self):
        for raw in ("", None, "no json here", "{broken", '["list"]', '{"action":"fly"}',
                    '{"action":"move","direction":"up"}'):
            self.assertEqual(parse_action(raw).kind, "wait", raw)

    def test_fake_law_dropped_and_fields_clipped(self):
        a = parse_action(json.dumps({"action": "speak", "say": "x" * 999, "law": "made_up_act"}))
        self.assertEqual(a.law, "")
        self.assertLessEqual(len(a.say), 160)


class GrokTests(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.pop("XAI_API_KEY", None)

    def tearDown(self):
        if self._saved is not None:
            os.environ["XAI_API_KEY"] = self._saved

    def obs(self):
        sim = Simulation(MockBrain(1), seed=1, reset_ticks=5)
        return sim.agents[0], sim.observe(sim.agents[0])

    def test_missing_key_is_one_clear_line(self):
        ok, msg = GrokBrain(api_key="").check()
        self.assertFalse(ok)
        self.assertIn("XAI_API_KEY is not set", msg)
        self.assertNotIn("\n", msg)

    def test_key_id_shaped_key_rejected_locally_without_network(self):
        def boom(*a, **k):
            raise AssertionError("must not touch the network")
        key = "xaiabc12345-0000-0000-0000-000000000000"
        ok, msg = GrokBrain(api_key=key, opener=boom).check()
        self.assertFalse(ok)
        self.assertIn("xai-", msg)
        self.assertNotIn(key, msg)

    def test_invalid_key_from_server(self):
        g = GrokBrain(api_key=GOOD_KEY, opener=opener_http_error(
            400, {"code": "invalid-argument", "error": "Incorrect API key provided"}))
        ok, msg = g.check()
        self.assertFalse(ok)
        self.assertIn("rejected the API key", msg)
        self.assertIn("Incorrect API key provided", msg)
        self.assertNotIn(GOOD_KEY, msg)
        self.assertNotIn(GOOD_KEY, repr(g))

    def test_network_down(self):
        ok, msg = GrokBrain(api_key=GOOD_KEY, opener=opener_offline).check()
        self.assertFalse(ok)
        self.assertIn("Could not reach api.x.ai", msg)

    def test_decide_builds_openai_request_and_parses(self):
        seen = []
        reply = {"choices": [{"message": {"content": '{"action":"speak","say":"Who are you?"}'}}]}
        g = GrokBrain(api_key=GOOD_KEY, model="grok-test", opener=opener_returning(reply, seen))
        agent, obs = self.obs()
        a = g.decide(agent, obs)
        self.assertEqual((a.kind, a.say), ("speak", "Who are you?"))
        req = seen[0]
        self.assertEqual(req.full_url, "https://api.x.ai/v1/chat/completions")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Authorization"), "Bearer " + GOOD_KEY)
        body = json.loads(req.data)
        self.assertEqual(body["model"], "grok-test")
        self.assertLessEqual(body["max_tokens"], 300)
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertIn("two connected rooms", body["messages"][0]["content"])
        self.assertIn("free_speech", body["messages"][0]["content"])

    def test_model_from_env(self):
        os.environ["XAI_MODEL"] = "grok-env"
        try:
            self.assertEqual(GrokBrain(api_key="").model, "grok-env")
        finally:
            del os.environ["XAI_MODEL"]
        self.assertEqual(GrokBrain(api_key="").model, "grok-3")

    def test_bad_reply_shape(self):
        g = GrokBrain(api_key=GOOD_KEY, opener=opener_returning({"nope": 1}))
        agent, obs = self.obs()
        with self.assertRaises(BrainError):
            g.decide(agent, obs)

    def test_select_brain_auto_falls_back(self):
        brain, notice = select_brain("auto", api_key="")
        self.assertIsInstance(brain, MockBrain)
        self.assertIn("mock", notice)
        with self.assertRaises(BrainError):
            select_brain("grok", api_key="")
        brain, _ = select_brain("auto", api_key=GOOD_KEY, opener=opener_returning({"data": []}))
        self.assertIsInstance(brain, GrokBrain)

    def test_sim_falls_back_mid_run(self):
        g = GrokBrain(api_key=GOOD_KEY, opener=opener_http_error(401, {"error": "bad key"}))
        sim = Simulation(g, seed=3, reset_ticks=50)
        evs = sim.tick()
        self.assertEqual([e for e in evs if e["type"] == "brain_fallback"][0]["type"], "brain_fallback")
        self.assertIsInstance(sim.brain, MockBrain)
        self.assertEqual(len([e for e in evs if e["type"] == "action"]), 5)


class MockTests(unittest.TestCase):
    def test_deterministic(self):
        def trace(seed):
            sim = Simulation(MockBrain(seed), seed=seed, reset_ticks=10)
            out = []
            for _ in range(25):
                out.extend((e["type"], e.get("agent"), e.get("kind"), e.get("say"))
                           for e in sim.tick())
            return out
        self.assertEqual(trace(5), trace(5))
        self.assertNotEqual(trace(5), trace(6))

    def test_varied_behavior(self):
        sim = Simulation(MockBrain(2), seed=2, reset_ticks=1000)
        kinds = set()
        for _ in range(60):
            kinds.update(e["kind"] for e in sim.tick() if e["type"] == "action")
        self.assertTrue({"move", "speak", "wait"} <= kinds, kinds)
        self.assertGreaterEqual(len(kinds), 4)

    def test_reads_notebook_at_feet_usually(self):
        reads = 0
        for s in range(40):
            agent = Agent("Test", ("West Room", 0, 0))
            a = MockBrain(s).decide(agent, {"run": 1, "notebook_here": True, "has_read": False})
            reads += a.kind == "read"
        self.assertTrue(10 < reads < 40, reads)   # likely, never guaranteed


if __name__ == "__main__":
    unittest.main()
