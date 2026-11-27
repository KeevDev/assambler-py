import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import assemble as command
from check import PROGRAMS, check


def run(path: Path, target: Path) -> tuple[int, str]:
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        code = command.main([str(path), "-o", str(target)])
    return code, err.getvalue()


class Programs(unittest.TestCase):
    def test_expectations(self):
        for path in sorted(PROGRAMS.rglob("*.asm")):
            with self.subTest(path.name):
                self.assertEqual(check(path)[0], [])

    def test_every_program_declares_what_it_expects(self):
        for folder, mark in (("ok", "# = "), ("errors", "# error: ")):
            paths = list((PROGRAMS / folder).glob("*.asm"))
            self.assertTrue(paths, folder)
            for path in paths:
                with self.subTest(path.name):
                    self.assertIn(mark, path.read_text())

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            for path in sorted(PROGRAMS.rglob("*.asm")):
                target = Path(folder) / f"{path.stem}.hex"
                with self.subTest(path.name):
                    code, err = run(path, target)
                    fails = path.parent.name == "errors"
                    self.assertEqual(code, 1 if fails else 0)
                    self.assertEqual(target.exists(), not fails)
                    self.assertEqual("error(es)" in err, fails)

    def test_check_detects_wrong_expectations(self):
        cases = ["add x3, x1, x2  # = 00000000", "nop  # error: algo", "foo", "foo  # error: otra cosa"]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "case.asm"
            for source in cases:
                with self.subTest(source):
                    path.write_text(source)
                    self.assertEqual(len(check(path)[0]), 1)


if __name__ == "__main__":
    unittest.main()
