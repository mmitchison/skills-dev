import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path, PurePosixPath

from helpers import load, write

fh = load("notebook/scripts/file_hygiene.py", "file_hygiene")
cs = load("notebook/scripts/check_staged.py", "check_staged")

KB, MB = 1024, 1024 * 1024


def levels(rel, size, kind="vault"):
    return [lvl for lvl, _ in fh.assess(PurePosixPath(rel), size, kind=kind)]


def git(*args):
    subprocess.run(["git", *args], check=True, capture_output=True)


class AssessTest(unittest.TestCase):
    def setUp(self):
        self._git_ignored = fh.git_ignored

    def tearDown(self):
        fh.git_ignored = self._git_ignored

    def test_sizes(self):
        self.assertEqual(levels("notes/page.md", 10 * KB), [])
        self.assertEqual(levels("notes/page.md", 6 * MB), ["warn"])
        self.assertEqual(levels("notes/page.md", 30 * MB), ["error"])

    def test_generated_data(self):
        self.assertEqual(levels("p/checks/t/output/results.txt", 2 * KB), [])
        self.assertEqual(levels("p/checks/t/output/table.csv", 2 * KB), [])          # small table stays
        self.assertEqual(levels("p/checks/t/output/table.csv", 500 * KB), ["warn"])  # large table
        self.assertEqual(levels("p/checks/t/run.npy", 1 * KB), ["warn"])             # binary data
        self.assertEqual(levels("p/checks/t/data/run.npy", 1 * KB), ["warn"])        # data/ not ignored
        self.assertEqual(levels("sec/verification/t/x.pkl", 1 * KB), ["warn"])
        self.assertEqual(levels("notes/table.csv", 1 * KB), ["warn"])                # outside checks

    def test_images(self):
        self.assertEqual(levels("attachments/fig.png", 100 * KB), [])
        self.assertEqual(levels("p/checks/t/output/plot.png", 100 * KB), [])
        self.assertEqual(levels("notes/fig.png", 100 * KB), ["warn"])

    def test_text_output_from_checks(self):
        self.assertEqual(levels("p/checks/t/output/summary.json", 2 * KB), [])
        self.assertEqual(levels("p/checks/t/output/trace.log", 500 * KB), ["warn"])
        self.assertEqual(levels("p/checks/t/output/run.ipynb", 500 * KB), ["warn"])
        self.assertEqual(levels("notes/big.txt", 500 * KB), [])                     # not a check

    def test_kind(self):
        self.assertEqual(levels("figures/fig.pdf", 100 * KB, kind="paper"), [])
        self.assertEqual(levels("data.csv", 1 * KB, kind="code"), ["warn"])

    def test_commit_totals(self):
        def lv(files):
            return [lvl for lvl, _ in fh.assess_commit(files)]
        self.assertEqual(lv([("a.md", 1 * MB)] * 3), [])
        self.assertEqual(lv([(f"f{i}.md", 4 * MB) for i in range(6)]), ["warn"])     # 24 MiB
        self.assertEqual(lv([(f"f{i}.md", 4 * MB) for i in range(30)]), ["error"])   # 120 MiB
        self.assertEqual(lv([(f"p/checks/t/output/p{i}.png", KB) for i in range(25)]), ["warn"])

    def test_check_tree_without_git(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            write(root, "a.md", "x")
            write(root, "fig.png", "x")
            write(root, ".obsidian/big.json", "x")
            errors, warnings, infos = [], [], []
            fh.git_ignored = lambda root, rels: None  # as outside a repository
            fh.check_tree(root, "[t]", errors, warnings, infos)
            self.assertEqual(errors, [])
            self.assertEqual(len(warnings), 1)
            self.assertIn("fig.png", warnings[0])
            self.assertTrue(any("not in a git repository" in i for i in infos))

    def test_check_tree_skips_ignored_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            write(root, "checks/t/data/run.npy", "x")
            errors, warnings, infos = [], [], []
            fh.git_ignored = lambda root, rels: set(rels)
            fh.check_tree(root, "[t]", errors, warnings, infos)
            self.assertEqual((errors, warnings), ([], []))


class GitIgnoredTest(unittest.TestCase):
    """With real git repositories in a temporary folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.outer = Path(self.tmp.name).resolve()
        git("init", "-q", str(self.outer))
        write(self.outer, ".gitignore", "/inner/\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_folder_ignored_by_an_enclosing_repository_counts_as_outside(self):
        inner = self.outer / "inner"
        write(inner, "a.md", "x")
        self.assertIsNone(fh.git_ignored(inner, ["a.md"]))

    def test_a_repository_inside_an_ignoring_one_uses_its_own_rules(self):
        inner = self.outer / "inner"
        inner.mkdir()
        git("init", "-q", str(inner))
        write(inner, ".gitignore", "**/verification/**/data/\n")
        write(inner, "verification/t/data/big.bin", "x")
        write(inner, "page.md", "x")
        self.assertEqual(fh.git_ignored(inner, ["verification/t/data/big.bin", "page.md"]),
                         {"verification/t/data/big.bin"})

    def test_a_subfolder_of_a_repository(self):
        write(self.outer, "notebook/a.md", "x")
        self.assertEqual(fh.git_ignored(self.outer / "notebook", ["a.md"]), set())


class CheckStagedTest(unittest.TestCase):
    def setUp(self):
        self._staged, self._block = cs.staged, cs.fh.BLOCK_BYTES

    def tearDown(self):
        cs.staged, cs.fh.BLOCK_BYTES = self._staged, self._block

    def run_main(self, files, *args, links=()):
        cs.staged = lambda repo: (files, list(links))
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cs.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_clean(self):
        code, out, err = self.run_main([("a.md", 2 * KB)])
        self.assertEqual(code, 0)
        self.assertIn("1 file(s) staged", out)
        self.assertEqual(err, "")

    def test_large_file_refused(self):
        code, _, err = self.run_main([("a.md", 2 * KB), ("scan.pdf", 40 * MB)], "--hook")
        self.assertEqual(code, 1)
        self.assertIn("scan.pdf", err)
        self.assertIn("commit refused", err)

    def test_commit_total_refused(self):
        code, _, err = self.run_main([(f"attachments/s{i}.pdf", 20 * MB) for i in range(6)], "--hook")
        self.assertEqual(code, 1)
        self.assertIn("in all", err)

    def test_gitlink_is_reported_not_crashed_on(self):
        code, _, err = self.run_main([], links=["code/proj"])
        self.assertEqual(code, 0)
        self.assertIn("nested repository", err)

    def test_staged_with_a_real_gitlink(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            git("init", "-q", str(repo))
            git("init", "-q", str(repo / "sub"))
            git("-C", str(repo / "sub"), "-c", "user.name=t", "-c", "user.email=t@example.org",
                "commit", "-q", "--allow-empty", "-m", "x")
            write(repo, "a.md", "hello")
            git("-C", str(repo), "add", "a.md", "sub")
            files, links = cs.staged(str(repo))
            self.assertEqual((files, links), ([("a.md", 5)], ["sub"]))

    def test_limit_can_be_raised(self):
        code, _, _ = self.run_main([("attachments/scan.pdf", 40 * MB)], "--max-mib", "50")
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
