import gzip
import hashlib
import json
import os
import io
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from helpers import load

af = load("wiki/scripts/arxiv_fetch.py", "arxiv_fetch")


def make_tar(members):
    """members: list of (name, bytes or None for a symlink to /etc/passwd)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for name, data in members:
            info = tarfile.TarInfo(name)
            if data is None:
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tf.addfile(info)
            else:
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
    return gzip.compress(buf.getvalue())


class ArxivFetchTest(unittest.TestCase):
    def test_parse_id(self):
        self.assertEqual(af.parse_id("2407.13820"), ("2407.13820", None))
        self.assertEqual(af.parse_id("arXiv:2407.13820v3"), ("2407.13820", "3"))
        self.assertEqual(af.parse_id("https://arxiv.org/abs/2407.13820v2"), ("2407.13820", "2"))
        self.assertEqual(af.parse_id("physics/0007070"), ("physics/0007070", None))
        self.assertEqual(af.parse_id("cond-mat/0102536v1"), ("cond-mat/0102536", "1"))
        with self.assertRaises(af.Abort):
            af.parse_id("not an id")

    def test_unsafe_paths_refused(self):
        for bad in ["../evil.tex", "/etc/passwd", "a/../../b.tex", "C:/x.tex", "a\\b.tex", ""]:
            self.assertIsNone(af.safe_member_path(bad), bad)
        self.assertEqual(str(af.safe_member_path("sec/intro.tex")), "sec/intro.tex")

    def test_unpack_keeps_only_safe_text_files(self):
        data = make_tar([
            ("main.tex", b"\\documentclass{article}"),
            ("sections/intro.tex", b"\\section{Intro}"),
            ("refs.bib", b"@misc{x}"),
            ("fig.png", b"\x89PNG"),
            ("../evil.tex", b"bad"),
            ("link.tex", None),
            ("run.sh", b"rm -rf ~"),
        ])
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "paper"
            dest.mkdir()
            kept, skipped, kind = af.unpack(data, dest)
            self.assertEqual(kind, "tar")
            self.assertEqual(sorted(kept), ["main.tex", "refs.bib", "sections/intro.tex"])
            self.assertTrue(any("evil" in s for s in skipped))
            self.assertTrue(any("link.tex" in s for s in skipped))
            self.assertFalse((Path(d) / "evil.tex").exists())
            self.assertFalse((dest / "run.sh").exists())
            self.assertFalse((dest / "link.tex").exists())

    def test_unpack_single_gzipped_tex(self):
        data = gzip.compress(b"\\documentclass{article}\n\\begin{document}x\\end{document}")
        with tempfile.TemporaryDirectory() as d:
            kept, _, kind = af.unpack(data, Path(d))
            self.assertEqual((kept, kind), (["main.tex"], "single"))

    def test_unpack_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            kept, _, kind = af.unpack(b"%PDF-1.5 ...", Path(d))
            self.assertEqual((kept, kind), (["paper.pdf"], "pdf"))

    def test_unpack_rejects_other_content(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(af.Abort):
                af.unpack(b"<html>not found</html>", Path(d))

    def test_case_clash_refused(self):
        data = make_tar([("Main.tex", b"a"), ("main.tex", b"b")])
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(af.Abort):
                af.unpack(data, Path(d))

    def test_more_tex_types_and_inputs_without_extension(self):
        data = make_tar([("main.tex", b"\\documentclass{x}\\input{macros}\\input{sec/body}"),
                         ("macros", b"\\def\\a{b}"), ("sec/body", b"text"), ("README", b"no"),
                         ("fig.tikz", b"\\draw"), ("my.def", b"x")])
        with tempfile.TemporaryDirectory() as d:
            kept, skipped, _ = af.unpack(data, Path(d))
            self.assertEqual(sorted(kept), ["fig.tikz", "macros", "main.tex", "my.def", "sec/body"])
            self.assertIn("README", skipped)

    def test_search_query(self):
        self.assertEqual(af.search_query("permutation automata"), "all:permutation AND all:automata")
        self.assertEqual(af.search_query("au:moore AND ti:automata"), "au:moore AND ti:automata")

    def test_parse_atom(self):
        xml = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
<entry><id>http://arxiv.org/abs/physics/0007070v3</id><title>Predictability,
 complexity and learning</title><author><name>W. Bialek</name></author>
<published>2000-07-31T00:00:00Z</published><arxiv:primary_category term="physics.data-an"/></entry></feed>"""
        (e,) = af.parse_atom(xml)
        self.assertEqual((e["id"], e["version"]), ("physics/0007070", "3"))
        self.assertEqual(e["title"], "Predictability, complexity and learning")


class FetchTest(unittest.TestCase):
    def test_fetch_records_checksums_and_makes_files_read_only(self):
        saved = af.get, af.record, af.licence
        af.record = lambda aid: {"id": aid, "version": "3", "title": "T", "authors": ["A"],
                                 "doi": "", "journal_ref": "", "primary_class": "x"}
        af.licence = lambda aid: ""
        af.get = lambda url: make_tar([("main.tex", b"\\documentclass{x}")])
        try:
            with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
                dest = Path(d) / "k"
                af.main(["fetch", "2407.13820", "--dest", str(dest)])
                meta = json.loads((dest / "source.json").read_text())
                self.assertEqual(meta["sha256"]["main.tex"],
                                 hashlib.sha256(b"\\documentclass{x}").hexdigest())
                self.assertIn("latest version", meta["licence_note"])
                self.assertFalse(os.access(dest / "main.tex", os.W_OK))
                self.assertEqual(af.verify_one(dest)[:2], ("unchanged", []))
        finally:
            af.get, af.record, af.licence = saved


class RestoreTest(unittest.TestCase):
    def setUp(self):
        self._get = af.get
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "arxiv" / "smith2024entropy"
        self.folder.mkdir(parents=True)

    def tearDown(self):
        af.get = self._get
        self.tmp.cleanup()

    def meta(self, files, version="2", sums=None):
        m = {"arxiv_id": "2407.13820", "version": version, "files": files}
        if sums is not None:
            m["sha256"] = sums
        (self.folder / "source.json").write_text(json.dumps(m))

    @staticmethod
    def h(b):
        return hashlib.sha256(b).hexdigest()

    def test_restores_only_missing_files(self):
        self.meta(["main.tex", "sec/a.tex"])
        (self.folder / "main.tex").write_text("mine")
        calls = []
        af.get = lambda url: calls.append(url) or make_tar([("main.tex", b"theirs"), ("sec/a.tex", b"A"), ("fig.png", b"x")])
        summary, problems = af.restore_one(self.folder)
        self.assertEqual(problems, [])
        self.assertIn("restored 1 of 1", summary)
        self.assertEqual(calls, ["https://arxiv.org/e-print/2407.13820v2"])
        self.assertEqual((self.folder / "main.tex").read_text(), "mine")   # never overwritten
        self.assertEqual((self.folder / "sec/a.tex").read_text(), "A")
        self.assertFalse((self.folder / "fig.png").exists())
        self.assertEqual(sorted(p.name for p in self.folder.parent.iterdir()), ["smith2024entropy"])

    def test_complete_folder_downloads_nothing(self):
        self.meta(["main.tex"])
        (self.folder / "main.tex").write_text("x")
        af.get = lambda url: self.fail("no download expected")
        self.assertEqual(af.restore_one(self.folder), ("complete", []))

    def test_dry_run_downloads_nothing(self):
        self.meta(["main.tex"])
        af.get = lambda url: self.fail("no download expected")
        summary, _ = af.restore_one(self.folder, dry_run=True)
        self.assertIn("would restore 1", summary)

    def test_unsafe_paths_in_source_json_refused(self):
        self.meta(["../../evil.tex"])
        af.get = lambda url: self.fail("no download expected")
        summary, problems = af.restore_one(self.folder)
        self.assertEqual(summary, "skipped")
        self.assertTrue(problems)

    def test_file_missing_from_download_is_reported(self):
        self.meta(["main.tex", "gone.tex"])
        af.get = lambda url: make_tar([("main.tex", b"x")])
        _, problems = af.restore_one(self.folder)
        self.assertTrue(any("gone.tex" in p for p in problems))

    def test_symbolic_link_on_the_path_refused(self):
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        os.symlink(outside, self.folder / "sec")
        self.meta(["sec/a.tex"])
        af.get = lambda url: self.fail("no download expected")
        summary, problems = af.restore_one(self.folder)
        self.assertEqual(summary, "skipped")
        self.assertEqual(list(outside.iterdir()), [])

    def test_malformed_files_list_reported(self):
        self.meta([1, "main.tex"])
        summary, problems = af.restore_one(self.folder)
        self.assertEqual(summary, "skipped")
        self.assertIn("not a list of paths", problems[0])

    def test_download_that_differs_from_checksum_not_restored(self):
        self.meta(["main.tex"], sums={"main.tex": self.h(b"original")})
        af.get = lambda url: make_tar([("main.tex", b"something else")])
        summary, problems = af.restore_one(self.folder)
        self.assertFalse((self.folder / "main.tex").exists())
        self.assertTrue(any("differs" in p for p in problems))

    def test_matching_download_restored_read_only(self):
        self.meta(["main.tex"], sums={"main.tex": self.h(b"original")})
        af.get = lambda url: make_tar([("main.tex", b"original")])
        summary, problems = af.restore_one(self.folder)
        self.assertEqual(problems, [])
        self.assertFalse(os.access(self.folder / "main.tex", os.W_OK))

    def test_edited_file_reported_and_left_alone(self):
        self.meta(["main.tex"], sums={"main.tex": self.h(b"original")})
        (self.folder / "main.tex").write_text("edited")
        af.get = lambda url: self.fail("no download expected")
        summary, problems = af.restore_one(self.folder)
        self.assertNotEqual(summary, "complete")
        self.assertTrue(any("differs" in p for p in problems))
        self.assertEqual((self.folder / "main.tex").read_text(), "edited")

    def test_no_checksums_noted(self):
        self.meta(["main.tex"])
        af.get = lambda url: make_tar([("main.tex", b"x")])
        summary, problems = af.restore_one(self.folder)
        self.assertIn("no checksums", summary)


class VerifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name) / "arxiv" / "k"
        self.folder.mkdir(parents=True)
        (self.folder / "main.tex").write_bytes(b"original")

    def tearDown(self):
        self.tmp.cleanup()

    def meta(self, sums=None):
        m = {"arxiv_id": "2407.13820", "version": "1", "files": ["main.tex"]}
        if sums is not None:
            m["sha256"] = sums
        (self.folder / "source.json").write_text(json.dumps(m))

    def test_unchanged_changed_and_unlisted(self):
        self.meta({"main.tex": hashlib.sha256(b"original").hexdigest()})
        self.assertEqual(af.verify_one(self.folder)[:2], ("unchanged", []))
        (self.folder / "main.tex").write_bytes(b"edited")
        (self.folder / "extra.tex").write_bytes(b"new")
        summary, problems, _ = af.verify_one(self.folder)
        self.assertEqual(summary, "changed")
        self.assertEqual(len(problems), 2)

    def test_missing_files_listed(self):
        self.meta({"main.tex": hashlib.sha256(b"original").hexdigest()})
        (self.folder / "main.tex").unlink()
        summary, problems, missing = af.verify_one(self.folder)
        self.assertEqual((problems, missing), ([], ["main.tex"]))

    def test_record_only_when_asked(self):
        self.meta()
        self.assertEqual(af.verify_one(self.folder)[0], "no checksums recorded")
        self.assertNotIn("sha256", json.loads((self.folder / "source.json").read_text()))
        af.verify_one(self.folder, record=True)
        sums = json.loads((self.folder / "source.json").read_text())["sha256"]
        self.assertEqual(sums, {"main.tex": hashlib.sha256(b"original").hexdigest()})


if __name__ == "__main__":
    unittest.main()
