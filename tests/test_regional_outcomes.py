"""Execute production compare() with a fake page, without downloading data/models."""
import ast
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import unittest
from regional_pairs import paired_edits


def load_compare():
    path = Path(__file__).with_name("regional_speech.py")
    tree = ast.parse(path.read_text(encoding="utf-8"))
    func = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "compare")
    namespace = {"paired_edits": paired_edits}
    exec(compile(ast.Module(body=[func], type_ignores=[]), str(path), "exec"), namespace)
    return namespace["compare"]


class Page:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.uploads = []
        self.scored = []

    def goto(self, *args, **kwargs):
        pass

    def select_option(self, selector, value):
        if selector == "#region":
            self.region = value

    def set_input_files(self, selector, clip):
        self.clip = clip["buffer"]
        self.uploads.append((self.region, self.clip))

    def click(self, selector):
        self.outcome = next(self.outcomes)

    def wait_for_function(self, *args, **kwargs):
        pass

    def get_attribute(self, selector, attr):
        assert (selector, attr) == ("#recognizedBy", "data-outcome")
        return self.outcome

    def evaluate(self, code, ref):
        assert "measure(ref,document.querySelector('#script').value)" in code
        assert self.outcome in ("completed", "completed-empty")
        assert ref == "a b c d e"
        self.scored.append((self.region, self.clip))
        return {"total": 5, "edits": 5 if self.outcome == "completed-empty" else 0}


class RegionalOutcomes(unittest.TestCase):
    groups = {"fergana": [(b"clip-a", "a b c d e"), (b"clip-b", "a b c d e")]}

    def test_completed_empty_is_scored_in_both_settings(self):
        page = Page(["completed", "completed-empty"] * 2)
        output = StringIO()
        with redirect_stdout(output):
            load_compare()(page, "http://fixture.invalid", "ovoz", self.groups)
        lines = output.getvalue().splitlines()
        self.assertIn("Bench ovoz fergana general 2 5 10 50.0", lines)
        self.assertIn("Bench ovoz fergana fergana 2 5 10 50.0", lines)
        self.assertIn("Outcomes ovoz fergana general completed 2 empty 1", lines)
        self.assertIn("Outcomes ovoz fergana fergana completed 2 empty 1", lines)
        self.assertTrue(any(line.startswith("Paired ") for line in lines))
        self.assertEqual(page.uploads, [("", b"clip-a"), ("", b"clip-b"),
                                        ("fergana", b"clip-a"), ("fergana", b"clip-b")])
        self.assertEqual(page.scored, page.uploads)

    def test_incomplete_pair_omits_all_completed_group_reports(self):
        for outcome in ("failed", "cancelled", "idle", "running", None):
            with self.subTest(outcome=outcome):
                page = Page(["completed", "completed-empty", "completed", outcome])
                output = StringIO()
                with redirect_stdout(output), self.assertRaises(RuntimeError):
                    load_compare()(page, "http://fixture.invalid", "ovoz", self.groups)
                self.assertIn(f"Incomplete ovoz fergana fergana 1 of 2 outcome {outcome}", output.getvalue())
                self.assertNotIn("Bench ", output.getvalue())
                self.assertNotIn("Paired ", output.getvalue())
                self.assertEqual(page.scored, page.uploads[:3])


if __name__ == "__main__":
    unittest.main()
