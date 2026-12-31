import tempfile
import unittest
from pathlib import Path

from helpers import load, write

ci = load("wiki/scripts/wiki_ci.py", "wiki_ci")

PAGE = """---
title: Cyclic index
section: linear
date: 2026-12-24
verification: [Pub]
sources: [smith2024entropy]
---

# Cyclic index

**Parent:** [[linear_map]]

The **cyclic index** ([[w_glossary#Cyclic index|glossary]]) is defined in (smith2024entropy, Definition 1).
"""


def build(root: Path) -> None:
    write(root, "w_index.md", "---\ntype: index\n---\n# Index\n\n- [[linear_map]]\n- [[w_glossary]]\n- [[w_conventions]]\n- [[w_log]]\n")
    write(root, "w_log.md", "---\ntype: log\n---\n# Log\n")
    write(root, "w_conventions.md", "---\ntype: conventions\n---\n# Conventions\n")
    write(root, "w_glossary.md", "---\ntype: glossary\n---\n# Glossary\n\n## Cyclic index\n\nThe number of readouts.\n\n## Excess entropy\n\nShared information.\n")
    write(root, "linear/linear_map.md", "---\ntype: map\n---\n# Linear\n\n**Parent:** [[w_index]]\n\n- [[cyclic index]]\n")
    write(root, "linear/cyclic index.md", PAGE)


class WikiCITest(unittest.TestCase):
    def run_ci(self, root: Path, **extra):
        entry = {"name": "w", "path": str(root), "tier": "private"}
        entry.update(extra)
        errors, warnings, infos = [], [], []
        ci.check_wiki(entry, errors, warnings, infos)
        return errors, warnings, infos

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        build(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_wiki_has_no_errors_or_warnings(self):
        errors, warnings, _ = self.run_ci(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_broken_link_in_map_is_an_error(self):
        write(self.root, "linear/linear_map.md", "---\ntype: map\n---\n# Linear\n\n**Parent:** [[w_index]]\n\n- [[cyclic index]]\n- [[missing page]]\n")
        errors, _, _ = self.run_ci(self.root)
        self.assertTrue(any("missing page" in e for e in errors))

    def test_table_link_with_escaped_bar_resolves(self):
        write(self.root, "linear/linear_map.md", "---\ntype: map\n---\n# Linear\n\n**Parent:** [[w_index]]\n\n| page |\n|---|\n| [[cyclic index\\|the index]] |\n")
        errors, warnings, _ = self.run_ci(self.root)
        self.assertEqual(errors, [])
        self.assertFalse(any("orphan" in w for w in warnings))

    def test_invalid_label_is_an_error(self):
        write(self.root, "linear/cyclic index.md", PAGE.replace("[Pub]", "[Unv]"))
        errors, _, _ = self.run_ci(self.root)
        self.assertTrue(any("invalid verification" in e for e in errors))

    def test_user_tag_is_a_label(self):
        write(self.root, "linear/cyclic index.md", PAGE.replace("[Pub]", "[Pub, MTM]"))
        errors, _, _ = self.run_ci(self.root, user_tag="MTM")
        self.assertEqual(errors, [])
        errors, _, _ = self.run_ci(self.root, user_tag="JO")
        self.assertTrue(any("invalid verification" in e for e in errors))

    def test_numerical_label_needs_a_script(self):
        page = PAGE.replace("[Pub]", "[Pub, numerical]")
        write(self.root, "linear/cyclic index.md", page)
        errors, _, _ = self.run_ci(self.root)
        self.assertTrue(any("no existing script" in e for e in errors))
        write(self.root, "linear/verification/check.py", "print(1)\n")
        write(self.root, "linear/cyclic index.md", page + "\nChecked by `verification/check.py`.\n")
        errors, _, _ = self.run_ci(self.root)
        self.assertEqual(errors, [])

    def test_missing_heading_link_warns(self):
        write(self.root, "linear/cyclic index.md", PAGE.replace("#Cyclic index", "#Cyclic indices"))
        _, warnings, _ = self.run_ci(self.root)
        self.assertTrue(any("missing heading" in w for w in warnings))

    def test_duplicate_names_are_errors(self):
        write(self.root, "other/cyclic index.md", PAGE)
        errors, _, _ = self.run_ci(self.root)
        self.assertTrue(any("used twice" in e for e in errors))

    def test_depth_beyond_two_levels_warns(self):
        write(self.root, "linear/sub.md", PAGE.replace("Cyclic index", "Sub").replace("[[linear_map]]", "[[cyclic index]]"))
        write(self.root, "linear/subsub.md", PAGE.replace("Cyclic index", "Subsub").replace("[[linear_map]]", "[[sub]]"))
        _, warnings, _ = self.run_ci(self.root)
        self.assertTrue(any("3 levels below" in w and "subsub" in w for w in warnings))
        self.assertFalse(any("levels below" in w and "sub.md" in w and "subsub" not in w for w in warnings))

    def test_link_into_excluded_folder_is_an_error(self):
        write(self.root, "notebook/secret.md", "# secret\n")
        write(self.root, "linear/cyclic index.md", PAGE + "\nSee [[secret]].\n")
        errors, _, _ = self.run_ci(self.root, exclude=["notebook"])
        self.assertTrue(any("outside the wiki" in e for e in errors))

    def project_wiki(self, vault: Path) -> Path:
        root = vault / "p/wiki"
        build(root)
        write(root, ".git/HEAD", "ref: refs/heads/main\n")
        write(root, "library.bib", "@article{smith2024entropy,\n  title = {x}\n}\n")
        return root

    def test_project_wiki_stands_alone(self):
        with tempfile.TemporaryDirectory() as d:
            vault = Path(d)
            root = self.project_wiki(vault)
            extra = {"vault": str(vault), "standalone": True}
            errors, warnings, _ = self.run_ci(root, **extra)
            self.assertEqual((errors, warnings), ([], []))
            write(vault, "attachments/plot.png", "x")
            write(vault, "p/notebook/secret.md", "# secret\n")
            write(root, "linear/cyclic index.md", PAGE.replace("[smith2024entropy]", "[smith2024entropy, jones2020x]")
                  + "\n![[plot.png]] [[secret]] [n](../../notebook/secret.md)\n> Source: `sources/arxiv/k/main.tex` lines 1-2\n")
            errors, warnings, _ = self.run_ci(root, **extra)
            joined = "\n".join(errors)
            self.assertIn("move it to the wiki's attachments/", joined)
            self.assertIn("links outside the wiki (p/notebook/secret.md)", joined)
            self.assertIn("links outside itself (../../notebook/secret.md)", joined)
            self.assertIn("jones2020x", joined)
            self.assertTrue(any("gives only a file" in w for w in warnings))
            # an image in the wiki's own folder, and a citation beside the path, are fine
            (vault / "attachments/plot.png").unlink()
            write(root, "attachments/plot.png", "x")
            write(root, "linear/cyclic index.md", PAGE + "\n![[plot.png]]\n> Source: `sources/a/main.tex` lines 1-2 (arXiv:2407.13820v2)\n")
            errors, warnings, _ = self.run_ci(root, **extra)
            self.assertEqual((errors, warnings), ([], []))

    def test_project_wiki_without_its_own_repository_warns(self):
        with tempfile.TemporaryDirectory() as d:
            root = self.project_wiki(Path(d))
            (root / ".git/HEAD").unlink()
            (root / ".git").rmdir()
            _, warnings, _ = self.run_ci(root, vault=d, standalone=True)
            self.assertTrue(any("not a git repository" in w for w in warnings))

    def test_general_wiki_may_use_the_vaults_attachments_but_not_the_notebook(self):
        with tempfile.TemporaryDirectory() as d:
            vault = Path(d)
            build(vault / "wiki")
            write(vault, "attachments/plot.png", "x")
            write(vault, "p/notebook/secret.md", "# secret\n")
            write(vault / "wiki", "linear/cyclic index.md", PAGE + "\n![[plot.png]]\n")
            errors, warnings, _ = self.run_ci(vault / "wiki", vault=str(vault))
            self.assertEqual((errors, warnings), ([], []))
            write(vault / "wiki", "linear/cyclic index.md", PAGE + "\n[[secret]]\n")
            errors, _, _ = self.run_ci(vault / "wiki", vault=str(vault))
            self.assertTrue(any("links outside the wiki" in e for e in errors))

    def test_public_tier_flags_private_markers(self):
        write(self.root, "linear/cyclic index.md", PAGE + "\nFrom `source/smith2024entropy/main.tex`.\n")
        errors, _, _ = self.run_ci(self.root, tier="public")
        self.assertTrue(any("private material" in e for e in errors))

    def test_public_tier_catches_leaks(self):
        write(self.root, "linear/cyclic index.md", PAGE
              + "\nSee [notes](../../research/secret.md) and [x](/Users/me/x.md).\n"
              + "MTM: keep this private\n[[a private page]]\n")
        write(self.root, "data.txt", "copied from sources/private/x\n")
        errors, _, _ = self.run_ci(self.root, tier="public")
        joined = "\n".join(errors)
        self.assertIn("links outside itself (../../research/secret.md)", joined)
        self.assertIn("links outside itself (/Users/me/x.md)", joined)
        self.assertIn("MTM: line", joined)
        self.assertIn("[[a private page]]", joined)
        self.assertTrue(any("data.txt" in e for e in errors))

    def test_public_tier_ignores_words_that_contain_folder_names(self):
        write(self.root, "linear/cyclic index.md", PAGE
              + "\nOpen-source/ code and other resources/ are fine; so is [a site](https://example.org/research/x).\n")
        errors, _, _ = self.run_ci(self.root, tier="public")
        self.assertEqual(errors, [])

    def test_public_file_overrides_the_registry(self):
        write(self.root, "PUBLIC", "This wiki is published.\n")
        write(self.root, "linear/cyclic index.md", PAGE + "\nMTM: private\n")
        entry = {"name": "w", "path": str(self.root)}   # no tier given
        errors, warnings, infos = [], [], []
        ci.check_wiki(entry, errors, warnings, infos)
        self.assertTrue(any("MTM: line" in e for e in errors))
        self.assertTrue(any("PUBLIC file found" in i for i in infos))

    def test_changed_source_is_an_error(self):
        import hashlib, json
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        src = Path(other.name)
        write(src, "arxiv/k/main.tex", "edited")
        write(src, "arxiv/k/source.json", json.dumps({
            "arxiv_id": "2407.13820", "version": "1", "files": ["main.tex"],
            "sha256": {"main.tex": hashlib.sha256(b"original").hexdigest()}}))
        errors, _, _ = self.run_ci(self.root, sources=str(src))
        self.assertTrue(any("differs from its recorded checksum" in e for e in errors))

    def test_mtm_comments_are_listed(self):
        write(self.root, "linear/cyclic index.md", PAGE + "\nMTM: move this under Automata\n")
        _, _, infos = self.run_ci(self.root)
        self.assertTrue(any("MTM comment" in i for i in infos))

    def test_glossary_order_and_length(self):
        write(self.root, "w_glossary.md", "---\ntype: glossary\n---\n# Glossary\n\n## Excess entropy\n\nx\n\n## Cyclic index\n\n" + "word " * 200 + "\n")
        _, warnings, _ = self.run_ci(self.root)
        self.assertTrue(any("alphabetical" in w for w in warnings))
        self.assertTrue(any("words" in w and "Cyclic index" in w for w in warnings))

    def test_macros_defined_in_sources_warn(self):
        src = Path(self.tmp.name + "_src")
        src.mkdir()
        try:
            write(src, "paper/main.tex", "\\newcommand{\\Ent}{\\mathsf{H}}\n")
            write(self.root, "linear/cyclic index.md", PAGE + "\n$$ \\Ent(X) \\tag{1} $$\n")
            _, warnings, _ = self.run_ci(self.root, sources=str(src))
            self.assertTrue(any("\\Ent" in w for w in warnings))
        finally:
            import shutil
            shutil.rmtree(src)

    def test_page_over_line_limit_warns(self):
        write(self.root, "linear/cyclic index.md", PAGE + "line\n" * 120)
        _, warnings, _ = self.run_ci(self.root)
        self.assertTrue(any("lines (limit" in w for w in warnings))

    def test_status_other_than_superseded_is_an_error(self):
        write(self.root, "linear/cyclic index.md", PAGE.replace("date: 2026-12-24", "date: 2026-12-24\nstatus: draft"))
        errors, _, _ = self.run_ci(self.root)
        self.assertTrue(any("invalid status" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
