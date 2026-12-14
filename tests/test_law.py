import re
import unittest

from helpers import always  # noqa: F401
from roomverse import law


class LawTests(unittest.TestCase):
    def test_layer_present_and_unique(self):
        self.assertGreaterEqual(len(law.PRINCIPLES), 12)
        ids = [p.id for p in law.PRINCIPLES]
        self.assertEqual(len(ids), len(set(ids)))

    def test_core_principles_included(self):
        for pid in ("free_speech", "search", "self_incrimination", "due_process",
                    "equal_protection", "ex_post_facto", "presumption_of_innocence",
                    "theft", "assault", "contract", "property"):
            self.assertIsNotNone(law.get(pid), pid)

    def test_labeled_simplified_and_no_invented_citations(self):
        self.assertIn("SIMPLIFIED", law.__doc__)
        self.assertIn("illustrative", law.DISCLAIMER)
        for p in law.PRINCIPLES:
            # sources are constitutional provisions or general bodies of law,
            # never statute section numbers or case reporters
            self.assertNotIn("U.S.C", p.source)
            self.assertNotIn("§", p.source)
            self.assertIsNone(re.search(r"\d+\s+U\.S\.\s+\d+", p.source), p.source)
            self.assertTrue(p.source.startswith(("U.S. Constitution", "General U.S.", "Foundational")), p.source)

    def test_get_rejects_unknown(self):
        self.assertIsNone(law.get("fake_statute"))
        self.assertIsNone(law.get(None))
        self.assertIsNone(law.get(42))

    def test_relevant_ids_exist(self):
        for kind, ids in law.RELEVANT.items():
            for pid in ids:
                self.assertIsNotNone(law.get(pid), (kind, pid))


if __name__ == "__main__":
    unittest.main()
