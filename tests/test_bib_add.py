import argparse
import tempfile
import unittest
from pathlib import Path

from helpers import load

bib = load("wiki/scripts/bib_add.py", "bib_add")

ATOM_NO_DOI = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2407.13820v2</id>
    <published>2024-07-18T00:00:00Z</published>
    <title>On the  identifiability
      of permutations</title>
    <author><name>Ada Smith</name></author>
    <author><name>Ben Jones</name></author>
    <arxiv:primary_category term="cs.FL"/>
  </entry>
</feed>"""

ATOM_WITH_DOI = ATOM_NO_DOI.replace("<arxiv:primary_category",
                                    "<arxiv:doi>10.1000/xyz123</arxiv:doi>\n    <arxiv:primary_category")

CROSSREF = """@article{Smith_2025, title={On the identifiability of permutations}, volume={12},
 number={3}, pages={1-20}, journal={Journal of Things}, author={Smith, Ada and Jones, Ben},
 year={2025}, doi={10.1000/xyz123}}"""


class Fake:
    """Replaces the network: maps URL substrings to replies."""

    def __init__(self, replies):
        self.replies = replies
        self.calls = []

    def __call__(self, url, mailto=None, accept=None):
        self.calls.append(url)
        for key, reply in self.replies.items():
            if key in url:
                return reply
        raise bib.Abort(f"unexpected URL {url}")


class BibAddTest(unittest.TestCase):
    def setUp(self):
        self._get, self._get_arxiv = bib._get, bib._get_arxiv

    def tearDown(self):
        bib._get, bib._get_arxiv = self._get, self._get_arxiv

    def fake(self, replies):
        f = Fake(replies)
        bib._get = f
        bib._get_arxiv = f
        return f

    def test_parse_entry_and_key(self):
        etype, key, fields = bib.parse_entry(CROSSREF)
        self.assertEqual((etype, key), ("article", "Smith_2025"))
        self.assertEqual(fields["journal"], "Journal of Things")
        self.assertEqual(bib.make_key(fields), "smith2025identifiability")
        self.assertEqual(bib.dedupe_key("smith2025identifiability", {"smith2025identifiability"}),
                         "smith2025identifiabilitya")

    def test_doi_lookup_checks_identity(self):
        self.fake({"api.crossref.org": CROSSREF})
        _, _, fields, source, _ = bib.lookup("10.1000/xyz123", log=lambda m: None)
        self.assertEqual(source, "Crossref")
        self.assertEqual(fields["volume"], "12")
        with self.assertRaises(bib.Abort):
            bib.lookup("10.1000/other", log=lambda m: None)

    def test_arxiv_without_doi_builds_from_arxiv(self):
        self.fake({"export.arxiv.org/api": ATOM_NO_DOI})
        etype, _, fields, source, _ = bib.lookup("arXiv:2407.13820v2", log=lambda m: None)
        self.assertEqual(source, "arXiv")
        self.assertEqual(etype, "misc")
        self.assertEqual(fields["title"], "On the identifiability of permutations")
        self.assertEqual(fields["author"], "Ada Smith and Ben Jones")
        self.assertEqual(fields["eprint"], "2407.13820")
        self.assertEqual(fields["primaryClass"], "cs.FL")
        self.assertEqual(fields["year"], "2024")

    def test_arxiv_with_doi_takes_published_version(self):
        self.fake({"export.arxiv.org/api": ATOM_WITH_DOI, "api.crossref.org": CROSSREF})
        etype, _, fields, source, _ = bib.lookup("2407.13820", log=lambda m: None)
        self.assertEqual(source, "Crossref and arXiv")
        self.assertEqual(etype, "article")
        self.assertEqual(fields["journal"], "Journal of Things")
        self.assertEqual(fields["eprint"], "2407.13820")

    def test_wrong_arxiv_record_aborts(self):
        self.fake({"export.arxiv.org/api": ATOM_NO_DOI})
        with self.assertRaises(bib.Abort):
            bib.lookup("2407.99999", log=lambda m: None)

    def test_add_dry_run_then_write_and_duplicate(self):
        self.fake({"export.arxiv.org/api": ATOM_NO_DOI})
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "library.bib"
            args = argparse.Namespace(identifier="2407.13820", inspire=False, mailto=None,
                                      bib=str(path), key=None, write=False)
            self.assertEqual(bib.cmd_add(args), 0)
            self.assertFalse(path.exists())
            args.write = True
            self.assertEqual(bib.cmd_add(args), 0)
            self.assertIn("smith2024identifiability", path.read_text())
            self.assertEqual(bib.cmd_add(args), 2)  # already present

    def test_refresh_fills_blanks_even_with_a_conflict(self):
        # The original script reported "also fills" but never wrote when every
        # updated entry also had a conflict. Here the year conflicts and the
        # journal data must still be written.
        self.fake({"export.arxiv.org/api": ATOM_WITH_DOI, "api.crossref.org": CROSSREF})
        text = """
@misc{smith2024identifiability,
    author  = {Ada Smith and Ben Jones},
    title   = {On the identifiability of permutations},
    journal = {arXiv preprint arXiv:2407.13820},
    year    = {2024},
    eprint  = {2407.13820}
}
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "library.bib"
            path.write_text(text)
            args = argparse.Namespace(bib=str(path), only=None, write=True, mailto=None)
            self.assertEqual(bib.cmd_refresh(args), 0)
            out = path.read_text()
            self.assertIn("Journal of Things", out)
            self.assertIn("10.1000/xyz123", out)
            self.assertIn("{2024}", out)  # year is never rewritten
            self.assertNotIn("{2025}", out)

    def test_commented_entries_are_ignored(self):
        text = "% @article{ghost, title={x}}\n@misc{real, title={y}, eprint={1234.5678}}\n"
        keys = [k for _, k, _ in bib.existing_entries(text)]
        self.assertEqual(keys, ["real"])


if __name__ == "__main__":
    unittest.main()
