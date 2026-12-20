import contextlib
import io
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import build


class BuildRoutingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("/fixture")
        self.resume_dir = self.root / "latestresume"
        self.resume = self.resume_dir / "resume.tex"
        self.template = self.root / "templates" / "resume.tex"
        self.output = self.root / "output" / "pdf"
        self.files = {self.resume: "current resume", self.template: "generic template"}
        self.directories = set()

    def compile(self, *args):
        def tectonic(cmd):
            prog, out_flag, out_path, tex_path = cmd
            self.assertEqual((prog, out_flag), ("tectonic", "-o"))
            source = Path(tex_path)
            destination = Path(out_path)
            self.assertIn(destination, self.directories)
            self.files[destination / (source.stem + ".pdf")] = self.files[source]

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.multiple(
                build, ROOT=self.root, OUTPUT_DIR=self.output,
                RESUME_DIR=self.resume_dir, TEMPLATE=self.template,
            ))
            stack.enter_context(patch.object(sys, "argv", ["build.py", *args]))
            stack.enter_context(patch.object(build.shutil, "which", return_value="tectonic"))
            stack.enter_context(patch.object(build, "run", side_effect=tectonic))
            stack.enter_context(patch.object(Path, "glob", autospec=True, side_effect=lambda path, pattern: [
                entry for entry in (*self.files, *self.directories)
                if entry.parent == path and entry.match(pattern)
            ]))
            stack.enter_context(patch.object(Path, "is_file", autospec=True, side_effect=self.files.__contains__))
            stack.enter_context(patch.object(Path, "mkdir", autospec=True, side_effect=lambda path, **_: self.directories.add(path)))
            stack.enter_context(patch.object(Path, "stat", return_value=SimpleNamespace(st_size=1024)))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            build.main()

    def test_all_keeps_both_pdfs_for_the_recommended_resume_filename(self):
        self.compile("--all")
        self.assertEqual(self.files[self.output / "resume.pdf"], "current resume")
        self.assertEqual(self.files[self.output / "template" / "resume.pdf"], "generic template")

    def test_template_only_does_not_replace_a_prior_personal_build(self):
        self.compile()
        self.compile("--template")
        self.assertEqual(self.files[self.output / "resume.pdf"], "current resume")
        self.assertEqual(self.files[self.output / "template" / "resume.pdf"], "generic template")

    def test_all_without_a_personal_source_builds_only_the_template(self):
        del self.files[self.resume]
        self.compile("--all")
        self.assertNotIn(self.output / "resume.pdf", self.files)
        self.assertEqual(self.files[self.output / "template" / "resume.pdf"], "generic template")

    def test_tex_named_directory_is_not_a_second_resume(self):
        self.directories.add(self.resume_dir / "drafts.tex")
        self.compile()
        self.assertEqual(self.files[self.output / "resume.pdf"], "current resume")

    def test_multiple_real_resumes_stop_before_writing_outputs(self):
        self.files[self.resume_dir / "other.tex"] = "another resume"
        with self.assertRaisesRegex(SystemExit, "latestresume/ should hold only the current resume"):
            self.compile("--all")
        self.assertFalse(any(path.suffix == ".pdf" for path in self.files))


if __name__ == "__main__":
    unittest.main()
