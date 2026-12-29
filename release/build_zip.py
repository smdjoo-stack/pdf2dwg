#!/usr/bin/env python3
"""Build the Windows release zip: installer, scripts, demo, bench, licences and a manifest of every pinned
dependency. Standard library only. The zip is reproducible: fixed entry order, fixed timestamps and no compression
(ZIP_STORED), so the same tree gives the same bytes on Windows and macOS.

The Tesseract installer is NOT put in the zip: it contains GPL/LGPL components (its SPDX file lists, for example,
pango, fribidi, libiconv, gettext-runtime), whose redistribution would oblige us to offer their source. install.ps1
downloads that exact installer from the official tesseract-ocr release and checks its SHA-256 (pinned, not bundled).

Usage: python release/build_zip.py VERSION OUT_DIR
"""
import argparse
import hashlib
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parent.parent
FILES = ['README.md', 'LICENSE', 'THIRD_PARTY.md', 'install.bat', 'install.ps1', 'pdf2dwg.bat',
         'scripts/pdf2dwg.py', 'scripts/learn.py', 'learn/guard_set.json', 'autocad/pdf2dwg.lsp', 'demo/generate.py', 'demo/plan.pdf', 'demo/reference.dxf',
         'bench/score.py', 'bench/make_controls.py', 'bench/parity.py']
STAMP = (2026, 1, 1, 0, 0, 0)


def ps_value(text, name):
    m = re.search(r"^\$" + name + r" = '([^']+)'", text, re.M)
    if not m:
        raise SystemExit(f'install.ps1 has no ${name}')
    return m.group(1)


def manifest(version, tess_file, tess_sha, tess_url):
    src = (ROOT / 'scripts/pdf2dwg.py').read_text(encoding='utf-8')
    deps = re.search(r'RUNTIME_DEPS = \((.*?)\n\)', src, re.S).group(1)
    pins = re.findall(r"'([^']+)'", deps)
    models = re.search(r'OCR_MODELS = \{(.*?)\}', src, re.S).group(1)
    model_url = re.search(r"url = f'(https://[^']+)'", src).group(1)
    lines = [f'pdf2dwg {version} - pinned dependencies', '',
             'Python packages (installed by install.bat into %LOCALAPPDATA%\\pdf2dwg\\venv; wheels only):',
             *[f'  {p}' for p in pins], '',
             'Optional (install.bat -WithPyMuPDF, AGPL-3.0): ' + re.search(r"OPTIONAL_PYMUPDF = '([^']+)'", src).group(1), '',
             'Tesseract OCR (installed by install.bat into %LOCALAPPDATA%\\pdf2dwg\\tesseract):',
             f'  file   {tess_file} (downloaded by install.ps1, not bundled)', f'  sha256 {tess_sha}', f'  source {tess_url}', '',
             f'OCR models (downloaded by setup from {model_url.replace("{filename}", "<lang>.traineddata")}):',
             *[f'  {lang} sha256 {sha}' for lang, sha in re.findall(r"'(\w+)': '([0-9a-f]{64})'", models)], '',
             'Converter files (sha256):']
    for rel in FILES:
        lines.append(f'  {hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()}  {rel}')
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('version')
    ap.add_argument('out_dir', type=Path)
    a = ap.parse_args()
    ps = (ROOT / 'install.ps1').read_text(encoding='ascii')
    tess_file, tess_sha = ps_value(ps, 'tessFile'), ps_value(ps, 'tessSha256')
    tess_url = f"https://github.com/tesseract-ocr/tesseract/releases/download/{ps_value(ps, 'tessVersion')}/{tess_file}"
    a.out_dir.mkdir(parents=True, exist_ok=True)
    name = f'pdf2dwg-windows-{a.version}'
    target = a.out_dir / f'{name}.zip'
    if target.exists():
        sys.exit(f'{target} exists')
    entries = [(f'{name}/{rel}', (ROOT / rel).read_bytes()) for rel in FILES]
    entries.append((f'{name}/DEPENDENCIES.txt', manifest(a.version, tess_file, tess_sha, tess_url).encode('utf-8')))
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_STORED) as z:
        for arc, data in sorted(entries):
            info = zipfile.ZipInfo(arc, STAMP)
            info.external_attr = 0o644 << 16
            info.create_system = 0
            z.writestr(info, data)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (a.out_dir / f'{name}.zip.sha256').write_text(f'{digest}  {name}.zip\n', encoding='ascii')
    print(f'{digest}  {target}')


if __name__ == '__main__':
    main()
