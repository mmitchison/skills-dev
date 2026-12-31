import tempfile
import unittest
from pathlib import Path

from helpers import load, write

ci = load("notebook/scripts/notebook_ci.py", "notebook_ci")


def page(title, prev=None, nxt=None, marker="none", status="draft", extra=""):
    nav = "**Up:** [[nb_index]]"
    nav += f" · **Prev:** [[{prev}]]" if prev else " · **Prev:** _(none)_"
    nav += f" · **Next:** [[{nxt}]]" if nxt else " · **Next:** _(none yet)_"
    return (f"---\ntitle: {title}\nproject: nb\ndate: 2026-12-24\n"
            f"status: {status}\nverification: {marker}\nauthor: Claude Opus 5.5\n---\n\n"
            f"# {title}\n\n{nav}\n\nText.\n{extra}")


INDEX = ("# Project\n\n**Up:** [[nb_glossary]]\n\n- [[topic_summary]]\n- [[topic_problem]]\n"
         "- [[topic_calculation]]\n- [[nb_log]] [[nb_handoff]] [[nb_verification-receipts]]\n")


def build(root: Path) -> None:
    write(root, "nb_index.md", INDEX)
    write(root, "nb_glossary.md", "# Glossary\n\n## Alpha\n\nx\n\n## Beta\n\ny\n")
    write(root, "nb_log.md", "# Log\n")
    write(root, "nb_handoff.md", "# Handoff\n")
    write(root, "nb_verification-receipts.md", "# Receipts\n")
    write(root, "topic_summary.md", page("Summary", nxt="topic_problem"))
    write(root, "topic_problem.md", page("Problem", prev="topic_summary", nxt="topic_calculation"))
    write(root, "topic_calculation.md", page("Calculation", prev="topic_problem"))


class NotebookCITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def run_ci(self):
        errors, warnings, infos = [], [], []
        ci.check_notebook({"name": "nb", "path": str(self.root)}, errors, warnings, infos)
        return errors, warnings, infos

    def test_clean_notebook(self):
        errors, warnings, _ = self.run_ci()
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_chain_must_point_back(self):
        write(self.root, "topic_calculation.md", page("Calculation"))
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("does not point back" in w for w in warnings))

    def test_numerical_marker_needs_a_check_script(self):
        write(self.root, "topic_calculation.md", page("Calculation", prev="topic_problem", marker="numerical"))
        errors, _, _ = self.run_ci()
        self.assertTrue(any("no existing file under checks/" in e for e in errors))
        write(self.root, "checks/topic/run.py", "print(1)\n")
        write(self.root, "topic_calculation.md",
              page("Calculation", prev="topic_problem", marker="numerical", extra="See `checks/topic/run.py`.\n"))
        errors, _, _ = self.run_ci()
        self.assertEqual(errors, [])

    def test_invalid_marker_and_status(self):
        write(self.root, "topic_calculation.md", page("Calculation", prev="topic_problem", marker="vibefeld", status="done"))
        errors, _, _ = self.run_ci()
        self.assertTrue(any("invalid verification marker" in e for e in errors))
        self.assertTrue(any("invalid status" in e for e in errors))

    def test_user_tag_is_a_marker(self):
        write(self.root, "topic_calculation.md", page("Calculation", prev="topic_problem", marker="MTM"))
        errors = []
        ci.check_notebook({"name": "nb", "path": str(self.root), "user_tag": "MTM"}, errors, [], [])
        self.assertEqual(errors, [])
        errors, _, _ = self.run_ci()  # no tag given: MTM is not valid
        self.assertTrue(any("invalid verification marker" in e for e in errors))

    def test_dated_file_name_is_reported(self):
        write(self.root, "old-page_2026-12-24.md", page("Old"))
        write(self.root, "nb_index.md",
              INDEX + "- [[old-page_2026-12-24]]\n")
        _, _, infos = self.run_ci()
        self.assertTrue(any("carries a date" in i for i in infos))

    def test_missing_standing_file_warns(self):
        (self.root / "nb_handoff.md").unlink()
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("no nb_handoff.md" in w for w in warnings))

    def test_the_users_own_notes_are_not_checked(self):
        write(self.root, "My thoughts.md", "Anything at all.\n")
        errors, warnings, _ = self.run_ci()
        self.assertEqual((errors, warnings), ([], []))

    def test_page_in_a_subfolder_warns(self):
        (self.root / "sub").mkdir()
        (self.root / "topic_calculation.md").rename(self.root / "sub/topic_calculation.md")
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("page in a subfolder" in w for w in warnings))

    def test_package_needs_a_problem_and_a_summary(self):
        (self.root / "topic_problem.md").unlink()
        (self.root / "topic_summary.md").unlink()
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("has no topic_problem.md" in w for w in warnings))
        self.assertTrue(any("no topic_summary.md" in w for w in warnings))

    def test_a_package_may_start_as_a_problem_alone(self):
        write(self.root, "new_problem.md", page("New"))
        write(self.root, "nb_index.md", INDEX + "- [[new_problem]]\n")
        errors, warnings, _ = self.run_ci()
        self.assertEqual((errors, warnings), ([], []))

    def test_checked_package_needs_a_verification_page(self):
        write(self.root, "topic_calculation.md", page("Calculation", prev="topic_problem", status="checked"))
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("no topic_verification.md" in w for w in warnings))

    def test_name_clash_elsewhere_in_the_vault_is_reported_once_and_readmes_are_exempt(self):
        with tempfile.TemporaryDirectory() as d:
            vault = Path(d)
            build(vault / "nb/notebook")
            write(vault, "nb/README.md", "x")
            write(vault, "b/README.md", "x")
            write(vault, "b/same.md", "x")
            write(vault, "c/same.md", "x")
            nb = {"name": "nb", "path": str(vault / "nb/notebook"), "link_roots": [str(vault)]}
            errors = []
            ci.check_notebook(nb, errors, [], [])
            self.assertEqual(errors, [])
            write(vault, "b/topic_summary.md", "x")
            ci.check_notebook(nb, errors, [], [])
            self.assertEqual(len([e for e in errors if "used twice" in e]), 1)

    def test_vault_index_and_paths(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            vault = base / "research"
            build(vault / "nb/notebook")
            write(vault, "research_index.md", "# Research\n")
            (base / "papers/nb/first").mkdir(parents=True)
            (base / "code/stray").mkdir(parents=True)
            warnings = []
            ci.check_vault(vault, base, ["nb"], [], warnings)
            joined = "\n".join(warnings)
            self.assertIn("project nb is not linked", joined)
            self.assertIn("does not give the path papers/nb/first/", joined)
            self.assertIn("code/stray/ does not have the name of a project", joined)
            write(vault, "research_index.md", "# Research\n\n- [[nb_index]]\n")
            write(vault, "nb/notebook/nb_index.md", INDEX + "Paper: `papers/nb/first/`\n")
            (base / "code/stray").rmdir()
            errors, warnings = [], []
            ci.check_vault(vault, base, ["nb"], errors, warnings)
            self.assertEqual((errors, warnings), ([], []))

    def test_broken_link_in_index_is_an_error(self):
        write(self.root, "nb_index.md", INDEX + "- [[nowhere]]\n")
        errors, _, _ = self.run_ci()
        self.assertTrue(any("nowhere" in e for e in errors))

    def test_page_missing_from_index_warns(self):
        write(self.root, "extra-topic.md", page("Extra"))
        write(self.root, "topic_calculation.md",
              page("Calculation", prev="topic_problem", extra="See [[extra-topic]].\n"))
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("not listed in any index" in w for w in warnings))

    def test_unknown_role_warns(self):
        write(self.root, "topic_notes.md", page("Notes"))
        write(self.root, "nb_index.md",
              INDEX + "- [[topic_notes]]\n")
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("unrecognised package role" in w for w in warnings))

    def test_nested_repo_check_skips_without_git(self):
        errors, infos = [], []
        ci.check_nested_repos(str(self.root), errors, infos)
        self.assertEqual(errors, [])
        self.assertTrue(any("has no .git" in i for i in infos))

    def test_nested_repo_with_a_git_file_is_found(self):
        import subprocess
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        write(self.root, "code/wt/.git", "gitdir: /elsewhere/.git/worktrees/wt\n")
        errors, infos = [], []
        ci.check_nested_repos(str(self.root), errors, infos)
        self.assertTrue(any("code/wt" in e for e in errors), (errors, infos))


if __name__ == "__main__":
    unittest.main()
