#!/usr/bin/env python3
"""Build the desktop app: fetch the RapidOCR models and Tesseract (sha256-checked), run PyInstaller, add
THIRD_PARTY_NOTICES.md with the licences of everything inside, zip the result.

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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tesseract_bundle  # noqa: E402
import third_party  # noqa: E402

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


def add_notices(app, dest):
    """THIRD_PARTY_NOTICES.md and licenses/ worked out from the built app (stops on a file without a licence row)."""
    notices = ROOT / 'build' / 'notices'
    third_party.main(['--dist', str(app), '--out', str(notices)])
    shutil.copy2(notices / 'THIRD_PARTY_NOTICES.md', dest / 'THIRD_PARTY_NOTICES.md')
    shutil.rmtree(dest / 'licenses', ignore_errors=True)
    shutil.copytree(notices / 'licenses', dest / 'licenses')


def main():
    fetch_models()
    tesseract_bundle.main()
    subprocess.check_call([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                           '--distpath', str(ROOT / 'dist'), '--workpath', str(ROOT / 'build' / 'pyinstaller'),
                           str(ROOT / 'gui' / 'pdf2dwg_gui.spec')])
    machine = {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(platform.machine().lower(),
                                                                                         platform.machine().lower())
    dist = ROOT / 'dist'
    # sys._MEIPASS of the frozen app: Contents/Frameworks (macOS .app) or PDF2DWG/_internal (Windows)
    meipass = dist / 'PDF2DWG.app' / 'Contents' / 'Frameworks' if sys.platform == 'darwin' else dist / 'PDF2DWG' / '_internal'
    shutil.rmtree(meipass / 'tesseract', ignore_errors=True)
    if sys.platform == 'darwin':
        # code in Contents/Frameworks, the models in Contents/Resources (codesign refuses data files among code),
        # joined by a relative symlink the way PyInstaller links its own data files
        shutil.copytree(tesseract_bundle.OUT, meipass / 'tesseract', symlinks=False,
                        ignore=shutil.ignore_patterns('tessdata'))
        data = dist / 'PDF2DWG.app' / 'Contents' / 'Resources' / 'tesseract'
        shutil.rmtree(data, ignore_errors=True)
        shutil.copytree(tesseract_bundle.OUT / 'tessdata', data / 'tessdata')
        (meipass / 'tesseract' / 'tessdata').symlink_to('../../Resources/tesseract/tessdata')
    else:
        shutil.copytree(tesseract_bundle.OUT, meipass / 'tesseract', symlinks=False)
    if sys.platform == 'darwin':
        app = dist / 'PDF2DWG.app'
        add_notices(app, app / 'Contents' / 'Resources')
        # the notices were added after PyInstaller signed the bundle: seal it again (ad hoc) and check the seal
        subprocess.check_call(['codesign', '--force', '--sign', '-', str(app)])
        subprocess.check_call(['codesign', '--verify', '--deep', '--strict', str(app)])
    else:
        add_notices(dist / 'PDF2DWG', dist / 'PDF2DWG')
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
