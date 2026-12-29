import tempfile
import unittest
from pathlib import Path

from helpers import load, write

ci = load("notebook/scripts/notebook_ci.py", "notebook_ci")


def page(title, prev=None, nxt=None, marker="none", status="draft", extra=""):
    nav = "**Up:** [[proj_index]]"
    nav += f" · **Prev:** [[{prev}]]" if prev else " · **Prev:** _(none)_"
    nav += f" · **Next:** [[{nxt}]]" if nxt else " · **Next:** _(none yet)_"
    return (f"---\ntitle: {title}\nnotebook: nb\nproject: proj\ndate: 2026-12-24\n"
            f"status: {status}\nverification: {marker}\nauthor: Claude Opus 5.5\n---\n\n"
            f"# {title}\n\n{nav}\n\nText.\n{extra}")


def build(root: Path) -> None:
    write(root, "nb_index.md", "# Notebook\n\n- [[proj_index]]\n")
    write(root, "nb_glossary.md", "# Glossary\n\n## Alpha\n\nx\n\n## Beta\n\ny\n")
    p = "projects/proj/"
    write(root, p + "proj_index.md", "# Proj\n\n**Up:** [[nb_index]]\n\n- [[topic_summary]]\n- [[topic_calculation]]\n- [[proj_log]] [[proj_handoff]] [[proj_verification-receipts]]\n")
    write(root, p + "proj_log.md", "# Log\n")
    write(root, p + "proj_handoff.md", "# Handoff\n")
    write(root, p + "proj_verification-receipts.md", "# Receipts\n")
    write(root, p + "topic_summary.md", page("Summary", nxt="topic_calculation"))
    write(root, p + "topic_calculation.md", page("Calculation", prev="topic_summary"))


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
        write(self.root, "projects/proj/topic_calculation.md", page("Calculation"))
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("does not point back" in w for w in warnings))

    def test_numerical_marker_needs_a_check_script(self):
        write(self.root, "projects/proj/topic_calculation.md", page("Calculation", prev="topic_summary", marker="numerical"))
        errors, _, _ = self.run_ci()
        self.assertTrue(any("no existing file under checks/" in e for e in errors))
        write(self.root, "projects/proj/checks/topic/run.py", "print(1)\n")
        write(self.root, "projects/proj/topic_calculation.md",
              page("Calculation", prev="topic_summary", marker="numerical", extra="See `checks/topic/run.py`.\n"))
        errors, _, _ = self.run_ci()
        self.assertEqual(errors, [])

    def test_invalid_marker_and_status(self):
        write(self.root, "projects/proj/topic_calculation.md", page("Calculation", prev="topic_summary", marker="vibefeld", status="done"))
        errors, _, _ = self.run_ci()
        self.assertTrue(any("invalid verification marker" in e for e in errors))
        self.assertTrue(any("invalid status" in e for e in errors))

    def test_user_tag_is_a_marker(self):
        write(self.root, "projects/proj/topic_calculation.md", page("Calculation", prev="topic_summary", marker="MTM"))
        errors = []
        ci.check_notebook({"name": "nb", "path": str(self.root), "user_tag": "MTM"}, errors, [], [])
        self.assertEqual(errors, [])
        errors, _, _ = self.run_ci()  # no tag given: MTM is not valid
        self.assertTrue(any("invalid verification marker" in e for e in errors))

    def test_dated_file_name_is_reported(self):
        write(self.root, "projects/proj/old-page_2026-12-24.md", page("Old"))
        write(self.root, "projects/proj/proj_index.md",
              "# Proj\n\n**Up:** [[nb_index]]\n\n- [[topic_summary]]\n- [[topic_calculation]]\n- [[old-page_2026-12-24]]\n")
        _, _, infos = self.run_ci()
        self.assertTrue(any("carries a date" in i for i in infos))

    def test_page_in_root_warns(self):
        write(self.root, "stray.md", page("Stray"))
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("notebook root" in w for w in warnings))

    def test_missing_standing_file_warns(self):
        (self.root / "projects/proj/proj_handoff.md").unlink()
        write(self.root, "projects/proj/proj_index.md", "# Proj\n\n**Up:** [[nb_index]]\n\n- [[topic_summary]]\n- [[topic_calculation]]\n")
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("proj_handoff.md" in w for w in warnings))

    def test_broken_link_in_index_is_an_error(self):
        write(self.root, "projects/proj/proj_index.md", "# Proj\n\n- [[topic_summary]]\n- [[topic_calculation]]\n- [[nowhere]]\n")
        errors, _, _ = self.run_ci()
        self.assertTrue(any("nowhere" in e for e in errors))

    def test_page_missing_from_index_warns(self):
        write(self.root, "projects/proj/extra-topic.md", page("Extra"))
        write(self.root, "projects/proj/topic_calculation.md",
              page("Calculation", prev="topic_summary", extra="See [[extra-topic]].\n"))
        _, warnings, _ = self.run_ci()
        self.assertTrue(any("not listed in any index" in w for w in warnings))

    def test_unknown_role_warns(self):
        write(self.root, "projects/proj/topic_notes.md", page("Notes"))
        write(self.root, "projects/proj/proj_index.md",
              "# Proj\n\n**Up:** [[nb_index]]\n\n- [[topic_summary]]\n- [[topic_calculation]]\n- [[topic_notes]]\n")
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
