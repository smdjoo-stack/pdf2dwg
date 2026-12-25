#!/usr/bin/env python3
"""Build the desktop app: fetch the RapidOCR models (sha256-checked), run PyInstaller, zip the result.

Usage (repository root, in an environment with gui/requirements.txt installed):
    python gui/build_app.py            -> dist/PDF2DWG-windows-x64.zip or dist/PDF2DWG-macos-arm64.zip
"""
import hashlib
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / 'build' / 'rapidocr-models'


def pinned_models():
    """RAPID_MODEL_BASE and RAPID_MODELS read from scripts/pdf2dwg.py, so the app and the CLI use the same pins."""
    src = (ROOT / 'scripts' / 'pdf2dwg.py').read_text(encoding='utf-8')
    base = re.search(r"RAPID_MODEL_BASE = '([^']+)'", src).group(1)
    block = re.search(r'RAPID_MODELS = \{(.*?)\n\}', src, re.S).group(1)
    return base, re.findall(r"'([^']+\.onnx)': \('([^']+)',\s*'([0-9a-f]{64})'\)", block)


def fetch_models():
    base, models = pinned_models()
    if len(models) != 3:
        raise SystemExit(f'expected 3 pinned RapidOCR models, found {len(models)}')
    MODELS.mkdir(parents=True, exist_ok=True)
    for name, rel, expected in models:
        target = MODELS / name
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            continue
        print(f'+ download {base + rel}', flush=True)
        with urlopen(base + rel, timeout=180) as response:
            data = response.read(60_000_001)
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'checksum mismatch for {name}')
        target.write_bytes(data)


def main():
    fetch_models()
    subprocess.check_call([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                           '--distpath', str(ROOT / 'dist'), '--workpath', str(ROOT / 'build' / 'pyinstaller'),
                           str(ROOT / 'gui' / 'pdf2dwg_gui.spec')])
    machine = {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(platform.machine().lower(),
                                                                                         platform.machine().lower())
    dist = ROOT / 'dist'
    if sys.platform == 'darwin':
        out = dist / f'PDF2DWG-macos-{machine}.zip'
        out.unlink(missing_ok=True)
        subprocess.check_call(['ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(dist / 'PDF2DWG.app'),
                               str(out)])
    else:
        name = f'PDF2DWG-windows-{machine}' if sys.platform == 'win32' else f'PDF2DWG-linux-{machine}'
        out = Path(shutil.make_archive(str(dist / name), 'zip', root_dir=dist, base_dir='PDF2DWG'))
    print(f'{out} {out.stat().st_size / 1048576:.1f} MB')


if __name__ == '__main__':
    main()
