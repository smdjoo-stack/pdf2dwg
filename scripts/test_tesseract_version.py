"""Tests of the Tesseract version warning of --check: python scripts/test_tesseract_version.py (exit 0 = pass).
No Tesseract is needed: its version line is given here."""
import contextlib
import io
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf2dwg as P  # noqa: E402

TOOLS = {'tesseract': '/somewhere/tesseract', 'autocad': None, 'oda': None, 'dxf2dwg': 'dxf2dwg', 'dwg2dxf': 'dwg2dxf'}


def report(line, tools=TOOLS):
    out = io.StringIO()
    with mock.patch.object(P, 'tesseract_version_line', return_value=line), contextlib.redirect_stdout(out):
        ok = P.check_report(tools)
    return ok, out.getvalue()


class Version(unittest.TestCase):
    def test_version_is_read(self):
        for line, want in (('tesseract 5.5.3', (5, 5, 3)), ('tesseract v5.5.0.20241111', (5, 5, 0)),
                           ('tesseract v5.5.6.20261219', (5, 5, 6)), ('tesseract 5.10.0', (5, 10, 0)),
                           ('tesseract 4.1.1-rc2-22-g08899', (4, 1, 1)), ('tesseract 5.6', (5, 6, 0)),
                           ('Tesseract.exe v5.5.6', (5, 5, 6))):
            self.assertEqual(P.tesseract_version(line), want, line)

    def test_unreadable_version(self):
        for line in (None, '', 'tesseract', 'tesseract git-abc', 'unknown: [Errno 2] 5.5.3', 'leptonica-1.87.0'):
            self.assertIsNone(P.tesseract_version(line), line)

    def test_only_an_older_version_is_warned_about(self):
        for version in ((3, 5, 2), (4, 1, 1), (5, 5, 0), (5, 5, 5)):
            self.assertIn('older than 5.5.6', P.tesseract_warning(version))
        for version in (None, (5, 5, 6), (5, 5, 10), (5, 10, 0), (6, 0, 0)):
            self.assertIsNone(P.tesseract_warning(version), version)

    def test_the_fix_for_each_system(self):
        for name, platform, fix in (('nt', 'win32', 'run install.bat again'), ('posix', 'darwin', 'brew upgrade tesseract'),
                                    ('posix', 'linux', 'install a newer Tesseract')):
            with mock.patch.object(P.os, 'name', name), mock.patch.object(P.sys, 'platform', platform):
                self.assertTrue(P.tesseract_warning((5, 5, 3)).endswith(fix))

    def test_report_warns_but_does_not_fail(self):
        ok, text = report('tesseract 5.5.3')
        self.assertTrue(ok)
        self.assertIn('[OK] Tesseract OCR: /somewhere/tesseract (5.5.3)', text)
        self.assertIn('[WARNING] Tesseract 5.5.3 is older than 5.5.6', text)

    def test_report_without_a_warning(self):
        for line, shown in (('tesseract v5.5.6.20261219', '(5.5.6)'), ('something else', '(version unknown)'),
                            (None, '(version unknown)')):
            ok, text = report(line)
            self.assertTrue(ok)
            self.assertIn(shown, text)
            self.assertNotIn('[WARNING]', text)

    def test_no_tesseract_is_still_missing(self):
        ok, text = report('tesseract 5.5.3', {**TOOLS, 'tesseract': None})
        self.assertFalse(ok)
        self.assertIn('[MISSING] Tesseract OCR', text)
        self.assertNotIn('[WARNING]', text)

    def test_a_program_that_cannot_run(self):
        self.assertTrue(P.tesseract_version_line(str(Path(__file__).parent / 'no such program')).startswith('unknown: '))


if __name__ == '__main__':
    unittest.main()
