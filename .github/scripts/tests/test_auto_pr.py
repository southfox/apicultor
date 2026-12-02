import importlib.util
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("auto_pr", SCRIPTS / "auto-pr.py")
auto_pr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auto_pr)

TEMPLATE = (SCRIPTS.parent / "pull_request_template.md").read_text(encoding="utf-8")
ISSUE = {"number": 11, "title": "Glove-friendly inspection steps", "body": "Big-button flow for the field.\n\n- [ ] item", "labels": []}


def files(*paths):
    return [{"filename": path} for path in paths]


class IssueNumberTests(unittest.TestCase):
    def test_branch_prefix_wins(self):
        self.assertEqual(auto_pr.issue_number("11-inspection-steps", ["Fix #3"]), 11)

    def test_falls_back_to_commit_reference(self):
        self.assertEqual(auto_pr.issue_number("tidy", ["Tidy up", "Refs #7"]), 7)

    def test_none_without_reference(self):
        self.assertIsNone(auto_pr.issue_number("tidy", ["Tidy up"]))


class PlatformTests(unittest.TestCase):
    def test_shared_code_touches_every_platform(self):
        self.assertEqual(auto_pr.platforms_for(["lib/main.dart"]), {"Android", "iOS", "Web"})
        self.assertEqual(auto_pr.platforms_for(["pubspec.lock"]), {"Android", "iOS", "Web"})

    def test_native_folders(self):
        self.assertEqual(auto_pr.platforms_for(["android/app/build.gradle.kts", "web/index.html"]), {"Android", "Web"})
        self.assertEqual(auto_pr.platforms_for(["ios/Podfile"]), {"iOS"})

    def test_ci_only_change_has_no_platform(self):
        self.assertEqual(auto_pr.platforms_for([".github/workflows/pr.yml", "README.md"]), set())

    def test_labels_add_platforms(self):
        self.assertEqual(auto_pr.platforms_for([], ["iOS"]), {"iOS"})


class RenderTests(unittest.TestCase):
    def render(self, paths=("lib/main.dart",), issue=ISSUE, number=11):
        return auto_pr.render(TEMPLATE, number, issue, ["Add big buttons\n\nbody"], files(*paths))

    def test_summary_links_issue_and_lists_changes(self):
        body = self.render()
        self.assertIn("Closes #11", body)
        self.assertIn("Big-button flow for the field.", body)
        self.assertIn("- Add big buttons", body)
        self.assertNotIn("Closes #\n", body)

    def test_boxes_are_checked_from_paths(self):
        body = self.render(paths=("lib/main.dart", ".github/workflows/pr.yml"))
        self.assertIn("- [x] Android\n- [x] iOS\n- [x] Web", body)
        self.assertIn("- [x] Build / release", body)

    def test_testing_section_waits_for_ci_and_keeps_manual_line(self):
        body = self.render()
        self.assertIn("_CI results appear here when the checks finish._", body)
        self.assertIn("- [ ] Tested on device / simulator / browser:", body)
        self.assertNotIn("- [ ] `flutter analyze`", body)

    def test_schema_change_leaves_schema_boxes_open(self):
        body = self.render(paths=("lib/data/schema.dart",))
        self.assertIn("- [ ] Local schema changes are compatible", body)
        self.assertIn("- [x] Local schema changes are compatible", self.render())

    def test_refresh_only_rewrites_generated_blocks(self):
        body = self.render() + "\nHand-written note.\n"
        refreshed = auto_pr.refresh(body, 11, ISSUE, ["Add big buttons", "Fix spacing"], files("ios/Podfile"))
        self.assertIn("- Fix spacing", refreshed)
        self.assertIn("- [ ] Android\n- [x] iOS\n- [ ] Web", refreshed)
        self.assertIn("Hand-written note.", refreshed)

    def test_refresh_leaves_hand_written_bodies_alone(self):
        self.assertEqual(auto_pr.refresh("Plain body", 11, ISSUE, ["x"], files("lib/a.dart")), "Plain body")

    def test_title(self):
        self.assertEqual(auto_pr.title_for(11, ISSUE, ["x"]), "Glove-friendly inspection steps. #11")
        self.assertEqual(auto_pr.title_for(None, None, ["Tidy up\n\nbody"]), "Tidy up")


class TestingBlockTests(unittest.TestCase):
    def test_reports_ci_results(self):
        text = auto_pr.testing_block({
            "Tests / Analyze and unit tests": "success",
            "Build / Build Android": "success",
            "Build / Build iOS": "failure",
            "Build / Build web": "success",
            "Script tests": "success",
        })
        self.assertIn("- [x] `flutter analyze` and `flutter test` pass (CI: success)", text)
        self.assertIn("- [ ] Builds: Android, iOS (failure), web", text)
        self.assertIn("- [x] CI script tests pass", text)

    def test_nothing_ran(self):
        self.assertEqual(auto_pr.testing_block({"Other": "success"}), "_No checks ran for this change._")


if __name__ == "__main__":
    unittest.main()
