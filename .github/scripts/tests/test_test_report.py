import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("test_report", SCRIPTS / "test-report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def events(*items):
    return [json.dumps(item) for item in items]


SUITE = {"type": "suite", "suite": {"id": 0, "path": "test/beekeeping_repository_test.dart"}}
LOADING = [{"type": "testStart", "test": {"id": 1, "name": "loading test/x.dart", "suiteID": 0}},
           {"type": "testDone", "testID": 1, "result": "success", "hidden": True, "skipped": False}]


def test(test_id, name, result="success", skipped=False):
    return [{"type": "testStart", "test": {"id": test_id, "name": name, "suiteID": 0}},
            {"type": "testDone", "testID": test_id, "result": result, "hidden": False, "skipped": skipped}]


class ParseTests(unittest.TestCase):
    def test_counts_results_and_ignores_hidden_loading_tests(self):
        lines = events(SUITE, *LOADING, *test(2, "saves apiaries"), *test(3, "rejects duplicates", "failure"),
                       {"type": "error", "testID": 3, "error": "Expected: 1\nActual: 2"}, *test(4, "later", skipped=True))
        passed, failed, skipped, load_errors = report.parse(["Not JSON", *lines])
        self.assertEqual(passed, [("beekeeping_repository_test", "saves apiaries")])
        self.assertEqual(failed, [("beekeeping_repository_test", "rejects duplicates", "Expected: 1")])
        self.assertEqual(skipped, [("beekeeping_repository_test", "later")])
        self.assertEqual(load_errors, [])

    def test_load_failure_is_reported(self):
        lines = events(SUITE, {"type": "testStart", "test": {"id": 1, "name": "loading", "suiteID": 0}},
                       {"type": "error", "testID": 1, "error": "Compilation failed"})
        text = report.render(*report.parse(lines), exit_code="1")
        self.assertIn("❌ Unit tests: 0 passed, 0 failed", text)
        self.assertIn("Compilation failed", text)


class RenderTests(unittest.TestCase):
    def test_green_report(self):
        text = report.render([("suite", "a")], [], [], [], "0", "Unit tests", "abcdef123", "https://run")
        self.assertTrue(text.startswith("### ✅ Unit tests: 1 passed, 0 failed"))
        self.assertIn("Commit `abcdef1` · [Workflow run](https://run)", text)

    def test_failures_table_escapes_pipes(self):
        text = report.render([], [("suite", "a|b", "bad | value")], [], [], "1")
        self.assertIn("| suite | a\\|b | bad \\| value |", text)

    def test_no_results(self):
        self.assertIn("No test results were found.", report.render([], [], [], [], ""))


if __name__ == "__main__":
    unittest.main()
