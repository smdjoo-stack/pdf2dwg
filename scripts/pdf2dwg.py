#!/usr/bin/env python3
"""Convert vector PDFs, floor-plan scans and plan images into local, editable DXF and DWG."""
# The part above the heavy imports runs on the user's own Python (any 3.8+ parses it): it sets up
# the private runtime, reports missing tools and re-launches this file inside that runtime.
from __future__ import annotations

import argparse
from contextlib import contextmanager
import csv
from dataclasses import dataclass
from functools import lru_cache
import glob
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

# onnxruntime (the OCR runtime) queues usage events with a device id for a Microsoft server unless this is set before it
# is imported. The converter sends nothing anywhere.
os.environ['ORT_DISABLE_TELEMETRY'] = '1'


# Versions whose wheels were checked for every pin below. On macOS the minimum is 3.11: the last scipy
# release for 3.10 (1.15.3) failed to import on macOS 27 arm64 in testing (dyld error in _spropack).
SUPPORTED_PYTHON = ((3, 11) if sys.platform == 'darwin' else (3, 10), (3, 14))


def cache_root():
    if os.name == 'nt':
        base = os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local'
    else:
        base = os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache'
    return (Path(base).expanduser() / 'pdf2dwg').resolve()


CACHE_ROOT = cache_root()
VENV_DIR = CACHE_ROOT / 'venv'
RUNTIME_PYTHON = VENV_DIR / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
TESSDATA_DIR = CACHE_ROOT / 'tessdata'
FROZEN = bool(getattr(sys, 'frozen', False))   # inside the packaged app (PyInstaller): every package is bundled
RAPID_MODEL_DIR = (Path(os.environ['PDF2DWG_RAPID_MODELS']) if os.environ.get('PDF2DWG_RAPID_MODELS') else
                   Path(getattr(sys, '_MEIPASS', '.')) / 'rapidocr-models' if FROZEN else CACHE_ROOT / 'rapidocr-models')
# The desktop app carries a pinned Tesseract with its kor/eng models (gui/tesseract_bundle.py); it is used first.
TESS_BUNDLE = Path(getattr(sys, '_MEIPASS', '.')) / 'tesseract' if FROZEN else None
if TESS_BUNDLE and (TESS_BUNDLE / 'tessdata').is_dir():
    TESSDATA_DIR = TESS_BUNDLE / 'tessdata'
SETUP_MARKER = CACHE_ROOT / '.runtime-v3-ready'
OCR_MODELS = {
    'eng': '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2',
    'kor': '6b85e11d9bbf07863b97b3523b1b112844c43e713df8b66418a081fd1060b3b2',
}
# Every pin has a wheel for CPython 3.10-3.14 on Windows x64, macOS arm64/x86_64 and Linux x86_64
# (checked against PyPI file lists; numpy, scipy and scikit-image need a separate pin for 3.10).
# The default runtime contains no AGPL package. PDFs are read with pypdfium2 (PDFium).
RUNTIME_DEPS = (
    'ezdxf==1.4.5', 'lazy-loader==0.6', 'opencv-python==5.1.0.95', 'packaging==26.4',
    'pillow==12.3.0', 'pyparsing==3.3.4', 'pypdfium2==5.16.0',
    'typing-extensions==4.16.0',
    'fonttools==4.65.0; python_version < "3.11"', 'fonttools==4.69.1; python_version >= "3.11"',
    'imageio==2.38.0; python_version < "3.11"', 'imageio==2.39.0; python_version >= "3.11"',
    'networkx==3.4.2; python_version < "3.11"', 'networkx==3.6.1; python_version == "3.11"',
    'networkx==3.7; python_version >= "3.12"',
    'numpy==2.2.6; python_version < "3.11"', 'numpy==2.4.6; python_version >= "3.11"',
    'scikit-image==0.25.2; python_version < "3.11"', 'scikit-image==0.26.0; python_version >= "3.11"',
    'scipy==1.15.3; python_version < "3.11"', 'scipy==1.17.1; python_version >= "3.11"',
    'tifffile==2025.5.10; python_version < "3.11"', 'tifffile==2026.3.3; python_version == "3.11"',
    'tifffile==2026.12.12; python_version >= "3.12"',
)
# RapidOCR (Apache-2.0) runs the PaddleOCR PP-OCRv5 Korean recogniser with onnxruntime (MIT). onnxruntime 1.32.0 has
# wheels for CPython 3.11-3.14 on Windows x64/arm64 and macOS arm64 only; elsewhere setup skips it and Tesseract is
# used. rapidocr itself is installed with --no-deps because it asks for opencv-python-headless, which would overwrite
# the cv2 of opencv-python; its other requirements are pinned here.
# add_rapidocr() checks the platform first, so the pins carry no environment marker.
RAPID_DEPS = (
    'onnxruntime==1.32.0', 'flatbuffers==26.12.11', 'protobuf==7.37.1', 'pyclipper==1.4.0', 'shapely==2.2.0',
    'six==1.17.0', 'pyyaml==6.0.5', 'omegaconf==2.4.0', 'tqdm==4.70.2', 'colorlog==6.12.0', 'requests==2.34.2',
    'certifi==2026.11.20', 'charset-normalizer==3.5.3', 'idna==3.22', 'urllib3==2.8.1')
RAPID_PACKAGE = 'rapidocr==3.10.1'
RAPID_MODEL_BASE = 'https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/'
RAPID_MODELS = {   # file: (path under RAPID_MODEL_BASE, sha256) -- the pins rapidocr 3.10.1 itself checks
    'PP-OCRv6_det_small.onnx': ('PP-OCRv6/det/PP-OCRv6_det_small.onnx',
                                '090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f'),
    'ch_ppocr_mobile_v2.0_cls_mobile.onnx': ('PP-OCRv4/cls/ch_ppocr_mobile_v2.0_cls_mobile.onnx',
                                             'e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c'),
    'korean_PP-OCRv5_rec_mobile.onnx': ('PP-OCRv5/rec/korean_PP-OCRv5_rec_mobile.onnx',
                                        'cd6e2ea50f6943ca7271eb8c56a877a5a90720b7047fe9c41a2e541a25773c9b'),
}
# Optional PDF back end, licensed AGPL-3.0 (or Artifex commercial). Installed only by --setup --with-pymupdf.
OPTIONAL_PYMUPDF = 'pymupdf==1.28.2'
# Font of the text style every converted TEXT uses. Malgun Gothic (malgun.ttf) is the Korean system font of
# Windows (Vista and later), so AutoCAD on Windows can draw Hangul with it without any template. The earlier
# default NotoSansCJK-Regular.ttc is not on Windows, and AutoCAD drew Korean text with a substitute font.
TEXT_FONT = 'malgun.ttf'
# --template korean-autocad (turned on automatically when AutoCAD writes the DWG) gives the Standard style the
# same TrueType font, so text typed later in AutoCAD can also show Hangul. SHX users can pass, for example,
# --korean-font romans.shx --korean-bigfont whgtxt.shx (whgtxt.shx is in Autodesk's list of Korean big fonts;
# whether SHX big fonts show Unicode Hangul from this DXF is UNVERIFIED).
KOREAN_AUTOCAD_FONT = TEXT_FONT
KOREAN_AUTOCAD_BIGFONT = ''
# Exit code when a scan's scale could not be measured and the user gave none (see --allow-unverified-scale).
EXIT_SCALE_UNVERIFIED = 4
# Below this source resolution the converter warns that a rescan would help (README, resolution experiment).
LOW_PPI = 200
# SAVEAS file-format keyword typed by the AutoCAD console script. '2010' appears in Autodesk's documented
# SAVEAS prompt (macOS 2025 help); the Windows keyword list is UNVERIFIED. 2010 DWG files start with AC1024.
AUTOCAD_DWG_VERSION = '2010'
IMAGE_SUFFIXES = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp')


def supported(version):
    return SUPPORTED_PYTHON[0] <= tuple(version[:2]) <= SUPPORTED_PYTHON[1]


def run_tool(args, timeout=180, stdin=None):
    """Run an external program from an argument list (no shell) and decode its output as UTF-8."""
    result = subprocess.run([str(a) for a in args], input=stdin, capture_output=True, timeout=timeout)
    out = result.stdout.decode('utf-8', 'replace')
    err = result.stderr.decode('utf-8', 'replace')
    if result.returncode:
        raise RuntimeError(f'{Path(str(args[0])).name} exit {result.returncode}: {out}{err}')
    return out


def first_file(*patterns):
    for pattern in patterns:
        if not pattern:
            continue
        hits = sorted(glob.glob(str(pattern)), key=lambda p: [int(n) for n in re.findall(r'\d+', p)] or [0])
        for hit in reversed(hits):
            if Path(hit).is_file():
                return str(Path(hit))
    return None


def program_dirs():
    return [os.environ.get(k) for k in ('ProgramFiles', 'ProgramW6432', 'ProgramFiles(x86)') if os.environ.get(k)]


# Test switch for the fresh-user test, to act as on a clean PC. PDF2DWG_TEST_HIDE_SYSTEM_TOOLS=1: no installed Tesseract,
# ODA File Converter, AutoCAD or LibreDWG is looked for (only the desktop app's own Tesseract is used);
# =tesseract: only installed Tesseract copies are ignored.
_HIDE = os.environ.get('PDF2DWG_TEST_HIDE_SYSTEM_TOOLS', '')
HIDE_SYSTEM_TESSERACT = _HIDE in ('1', 'tesseract')
HIDE_SYSTEM_TOOLS = _HIDE == '1'


def find_tesseract():
    """PDF2DWG_TESSERACT, then the copy inside the desktop app, then the pinned copy install.ps1 puts under the cache
    folder (Windows), then PATH."""
    override = os.environ.get('PDF2DWG_TESSERACT')
    if override and Path(override).is_file():
        return override
    bundled = TESS_BUNDLE / ('tesseract.exe' if os.name == 'nt' else 'tesseract') if TESS_BUNDLE else None
    if bundled and bundled.is_file():
        return str(bundled)
    if HIDE_SYSTEM_TESSERACT:
        return None
    pinned = CACHE_ROOT / 'tesseract' / ('tesseract.exe' if os.name == 'nt' else 'tesseract')
    if pinned.is_file():
        return str(pinned)
    found = shutil.which('tesseract')
    if found or os.name != 'nt':
        return found
    local = os.environ.get('LOCALAPPDATA')
    return first_file(*[Path(d) / 'Tesseract-OCR' / 'tesseract.exe' for d in program_dirs()],
                      Path(local) / 'Programs' / 'Tesseract-OCR' / 'tesseract.exe' if local else None)


def find_oda():
    if HIDE_SYSTEM_TOOLS:
        return None
    found = shutil.which('ODAFileConverter')
    if found:
        return found
    if sys.platform == 'darwin':
        return first_file('/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter')
    if os.name == 'nt':
        return first_file(*[Path(d) / 'ODA' / 'ODAFileConverter*' / 'ODAFileConverter.exe' for d in program_dirs()])
    return first_file('/usr/bin/ODAFileConverter', '/opt/ODAFileConverter*/ODAFileConverter')


def find_accoreconsole():
    """AutoCAD's console (full AutoCAD on Windows only). The newest 'AutoCAD 20xx' folder wins."""
    if os.name != 'nt':
        return None
    return shutil.which('accoreconsole') or first_file(
        *[Path(d) / 'Autodesk' / 'AutoCAD 20*' / 'accoreconsole.exe' for d in program_dirs()])


def find_tools():
    if HIDE_SYSTEM_TOOLS:
        return {'tesseract': find_tesseract(), 'autocad': None, 'oda': None, 'dxf2dwg': None, 'dwg2dxf': None}
    return {'tesseract': find_tesseract(), 'autocad': find_accoreconsole(), 'oda': find_oda(),
            'dxf2dwg': shutil.which('dxf2dwg'), 'dwg2dxf': shutil.which('dwg2dxf')}


def install_hint(tool):
    if tool == 'tesseract':
        return {'darwin': 'brew install tesseract',
                'nt': 'winget install --id UB-Mannheim.TesseractOCR   (or: choco install tesseract; '
                      'installer: https://github.com/UB-Mannheim/tesseract/wiki)',
                }.get('nt' if os.name == 'nt' else sys.platform, 'sudo apt install tesseract-ocr')
    if tool == 'dwg':
        oda = 'ODA File Converter (free download, not open source): https://www.opendesign.com/guestfiles/oda_file_converter'
        if os.name == 'nt':
            return (f'{oda} (or: winget install --id ODA.ODAFileConverter); or AutoCAD (accoreconsole.exe is used '
                    'automatically); or GNU LibreDWG dxf2dwg.exe + dwg2dxf.exe on PATH: '
                    'https://github.com/LibreDWG/libredwg/releases')
        if sys.platform == 'darwin':
            return f'{oda}; or: brew install libredwg'
        return (f'{oda} (.deb/.rpm); or GNU LibreDWG dxf2dwg + dwg2dxf built from source: '
                'https://www.gnu.org/software/libredwg/ (no Debian/Ubuntu package was found)')
    return ''


# Older releases can run for minutes on some scans until the converter stops them; measured with 5.5.3 against 5.5.6.
TESSERACT_MIN = (5, 5, 6)


def tesseract_version_line(exe):
    """First line of 'tesseract --version', or 'unknown: <reason>' when it cannot be run; None when it says nothing."""
    try:
        done = subprocess.run([exe, '--version'], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return f'unknown: {exc}'[:200]
    text = (done.stdout or done.stderr).decode('utf-8', 'replace').strip()
    return text.splitlines()[0].strip() if text else None


def tesseract_version(line):
    """(5, 5, 3) from 'tesseract 5.5.3' or 'tesseract v5.5.0.20241111'; None when there is no version in it."""
    m = re.match(r'tesseract(?:\.exe)?\s+v?(\d+)\.(\d+)(?:\.(\d+))?', line or '', re.I)
    return tuple(int(n or 0) for n in m.groups()) if m else None


def tesseract_warning(version):
    """What --check says about a Tesseract that is too old, else None. An unknown version is not called old."""
    if version is None or version >= TESSERACT_MIN:
        return None
    fix = {'nt': 'run install.bat again', 'darwin': 'brew upgrade tesseract'}.get(
        'nt' if os.name == 'nt' else sys.platform, 'install a newer Tesseract')
    have, want = ('.'.join(map(str, v)) for v in (version, TESSERACT_MIN))
    return (f'Tesseract {have} is older than {want}: some scans can time out and then are not converted. '
            f'To fix it: {fix}')


def check_report(tools=None):
    """Print what is present and what is missing. Returns True when OCR and a DWG writer are both available."""
    tools = tools or find_tools()
    def line(name, value, missing):
        print(f'  [{"OK" if value else "MISSING"}] {name}: {value or missing}')
    print('PDF-to-DWG check')
    line('Python runtime', RUNTIME_PYTHON if RUNTIME_PYTHON.is_file() and SETUP_MARKER.is_file() else None,
         f'not set up. Run: python "{Path(__file__).resolve()}" --setup')
    models = [TESSDATA_DIR / f'{lang}.traineddata' for lang in OCR_MODELS]
    line('OCR models (kor, eng)', TESSDATA_DIR if all(p.is_file() for p in models) else None, 'downloaded by --setup')
    rapid = all((RAPID_MODEL_DIR / name).is_file() for name in RAPID_MODELS)
    print(f"  [{'OK' if rapid else 'OPTIONAL'}] RapidOCR Korean models: "
          f"{RAPID_MODEL_DIR if rapid else 'not installed (Python 3.11+ on Windows or Apple-silicon Mac); Tesseract is used'}")
    version = tesseract_version(tesseract_version_line(tools['tesseract'])) if tools['tesseract'] else None
    shown = '.'.join(map(str, version)) if version else 'version unknown'
    line('Tesseract OCR', tools['tesseract'] and f"{tools['tesseract']} ({shown})",
         'install: ' + install_hint('tesseract') + ' (or convert with --no-ocr)')
    warning = tesseract_warning(version)
    if warning:
        print(f'  [WARNING] {warning}')
    writers = [f'{name}={tools[name]}' for name in ('autocad', 'oda') if tools[name]]
    if tools['dxf2dwg'] and tools['dwg2dxf']:
        writers.append(f"libredwg={tools['dxf2dwg']}")
    line('DWG writer', ', '.join(writers), 'none found, only DXF will be written. Install one of: ' + install_hint('dwg'))
    print(f'  [{"OK" if pymupdf_installed() else "OPTIONAL"}] PyMuPDF back end (AGPL-3.0): '
          f'{"installed" if pymupdf_installed() else "not installed, the default pdfium back end is used"}')
    return bool(tools['tesseract'] and writers)


def pymupdf_installed():
    return bool(glob.glob(str(VENV_DIR / '**' / 'site-packages' / 'pymupdf-*.dist-info'), recursive=True))


def rapid_installed():
    return (RUNTIME_PYTHON.is_file() and all((RAPID_MODEL_DIR / name).is_file() for name in RAPID_MODELS) and
            subprocess.run([str(RUNTIME_PYTHON), '-I', '-c', 'import rapidocr, onnxruntime'],
                           capture_output=True).returncode == 0)


def runtime_ready():
    return (SETUP_MARKER.is_file() and RUNTIME_PYTHON.is_file() and
            all((TESSDATA_DIR / f'{lang}.traineddata').is_file() for lang in OCR_MODELS))


@contextmanager
def setup_lock():
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    with (CACHE_ROOT / '.setup.lock').open('a+b') as handle:
        if os.name == 'nt':
            import msvcrt
            import time
            handle.seek(0)
            while True:
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield


def step(args):
    print('+ ' + ' '.join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], check=True)


def install_packages(packages, no_deps=False):
    uv = shutil.which('uv')
    extra = ['--no-deps'] if no_deps else []
    if uv:
        step([uv, 'pip', 'install', '--no-config', '--only-binary', ':all:', *extra, '--python', RUNTIME_PYTHON,
              *packages])
    else:
        step([RUNTIME_PYTHON, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input',
              '--only-binary=:all:', *extra, *packages])


def add_rapidocr(download):
    """Install RapidOCR and its three model files (sha256-checked). Returns a note; never fails the setup."""
    probe = subprocess.run([str(RUNTIME_PYTHON), '-I', '-c',
                            'import sys, platform; print(int(sys.version_info >= (3, 11) and not '
                            '(sys.platform == "darwin" and platform.machine() == "x86_64")))'],
                           capture_output=True, text=True)
    if probe.stdout.strip() != '1':
        return 'RapidOCR skipped: no onnxruntime wheel for this Python/platform; Tesseract is used'
    try:
        install_packages(RAPID_DEPS)
        install_packages([RAPID_PACKAGE], no_deps=True)
        RAPID_MODEL_DIR.mkdir(parents=True, exist_ok=True)
        for name, (rel, expected) in RAPID_MODELS.items():
            target = RAPID_MODEL_DIR / name
            if target.is_file() and sha256_file(target) == expected:
                continue
            download(RAPID_MODEL_BASE + rel, target, expected)
        step([RUNTIME_PYTHON, '-I', '-c', 'import rapidocr, onnxruntime'])
        return 'RapidOCR ready'
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        return f'RapidOCR not installed ({exc}); Tesseract is used'


def sha256_file(path):
    import hashlib
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def add_pymupdf():
    # Opt-in only: PyMuPDF is AGPL-3.0 (or Artifex commercial licence).
    install_packages([OPTIONAL_PYMUPDF])
    step([RUNTIME_PYTHON, '-I', '-c', 'import pymupdf'])


def setup_runtime(with_pymupdf=False):
    import hashlib
    from urllib.request import urlopen

    with setup_lock():
        if runtime_ready():
            if with_pymupdf and not pymupdf_installed():
                add_pymupdf()
            if not rapid_installed():
                print(add_rapidocr(download_checked), flush=True)
            print(f'PDF-to-DWG runtime ready: {CACHE_ROOT}')
            return
        if VENV_DIR.exists():
            shutil.rmtree(VENV_DIR)
        uv = shutil.which('uv')
        found = '.'.join(map(str, sys.version_info[:3]))
        if uv:
            # uv may download a supported Python when the current one is outside the tested range.
            low = '.'.join(map(str, SUPPORTED_PYTHON[0]))
            request = sys.executable if supported(sys.version_info) else f'>={low},<3.15'
            step([uv, 'venv', '--no-config', '--no-project', '--python', request, VENV_DIR])
        else:
            if not supported(sys.version_info):
                low = '.'.join(map(str, SUPPORTED_PYTHON[0]))
                raise RuntimeError(f'Python {found} found; setup needs Python {low} to 3.14 '
                                   '(https://www.python.org/downloads/) or uv (https://docs.astral.sh/uv/)')
            try:
                step([sys.executable, '-m', 'venv', VENV_DIR])
            except subprocess.CalledProcessError as exc:
                raise RuntimeError('python -m venv failed. On Debian/Ubuntu install the python3-venv package') from exc
        install_packages(RUNTIME_DEPS)
        step([RUNTIME_PYTHON, '-I', '-c',
              'import cv2, ezdxf, numpy, pypdfium2; from skimage.morphology import skeletonize'])
        if with_pymupdf:
            add_pymupdf()
        TESSDATA_DIR.mkdir(exist_ok=True)
        for lang, expected in OCR_MODELS.items():
            filename = f'{lang}.traineddata'
            dest = TESSDATA_DIR / filename
            if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == expected:
                continue
            url = f'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/{filename}'
            print(f'+ download {url}', flush=True)
            with urlopen(url, timeout=60) as response:
                model = response.read(10_000_001)
            if len(model) > 10_000_000 or hashlib.sha256(model).hexdigest() != expected:
                raise RuntimeError(f'Checksum mismatch for {filename}')
            pending = dest.with_suffix('.pending')
            pending.write_bytes(model)
            pending.replace(dest)
        print(add_rapidocr(download_checked), flush=True)
        SETUP_MARKER.touch()
        print(f'PDF-to-DWG runtime ready: {CACHE_ROOT}')


def download_checked(url, dest, expected, limit=60_000_000):
    import hashlib
    from urllib.request import urlopen
    print(f'+ download {url}', flush=True)
    with urlopen(url, timeout=120) as response:
        data = response.read(limit + 1)
    if len(data) > limit or hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError(f'Checksum mismatch for {dest.name}')
    pending = dest.with_suffix('.pending')
    pending.write_bytes(data)
    pending.replace(dest)


def launch(argv):
    """Returns the process exit code: 0 ok, 1 conversion error, 2 usage or missing tool, 3 runtime missing."""
    if sys.platform == 'darwin':
        # Shells with a minimal PATH can still find Homebrew-installed CAD/OCR tools.
        current = os.environ.get('PATH', os.defpath)
        extra = [p for p in ('/opt/homebrew/bin', '/usr/local/bin') if p not in current.split(os.pathsep)]
        if extra:
            os.environ['PATH'] = os.pathsep.join([current, *extra])
    done_file = None
    if '--done-file' in argv:
        # Used by the AutoCAD command: the exit code is written here when the conversion ends.
        i = argv.index('--done-file')
        if i + 1 >= len(argv):
            print('pdf2dwg: --done-file needs a path', file=sys.stderr)
            return 2
        done_file = Path(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
        code = launch(argv)
        if code is None:   # already inside the runtime: convert in a child so the exit code can be recorded
            code = subprocess.call([sys.executable, '-X', 'utf8', '-I', str(Path(__file__).resolve()), *argv])
        done_file.write_text(f'{code}\n', encoding='utf-8')
        return code
    if argv in (['--setup'], ['--setup', '--with-pymupdf'], ['--with-pymupdf', '--setup']):
        try:
            setup_runtime(with_pymupdf='--with-pymupdf' in argv)
        except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            print(f'PDF-to-DWG setup failed: {exc}', file=sys.stderr)
            check_report()
            return 1
        check_report()
        return 0
    if argv == ['--check']:
        return 0 if check_report() and (FROZEN or runtime_ready()) else 1
    if FROZEN:
        return None          # the packaged app carries its own runtime; convert in this process
    if not runtime_ready():
        print(f'PDF-to-DWG runtime missing. Run: python "{Path(__file__).resolve()}" --setup', file=sys.stderr)
        return 3
    if Path(sys.prefix).resolve() == VENV_DIR.resolve():
        return None
    try:
        return subprocess.call([str(RUNTIME_PYTHON), '-X', 'utf8', '-I', str(Path(__file__).resolve()), *argv])
    except KeyboardInterrupt:
        return 130


if __name__ == '__main__':
    exit_code = launch(sys.argv[1:])
    if exit_code is not None:
        sys.exit(exit_code)


import cv2
import ezdxf
from ezdxf.enums import TextEntityAlignment
import numpy as np
from skimage.morphology import skeletonize


LAYERS = {'PDF_VECTOR':7, 'SCAN_LINE':7, 'SCAN_CURVE':7, 'POSSIBLE_WALL_EDGE':7,
          'TEXT':3, 'DIM_TEXT':2, 'TITLE_FRAME':8}
POINT_MM = 25.4 / 72


def progress(percent, stage, page=None, pages=None):
    """Machine-readable progress for the GUI (stderr, only when PDF2DWG_PROGRESS is set): '@@progress 42 ocr 1/3'."""
    if os.environ.get('PDF2DWG_PROGRESS'):
        where = f' {page}/{pages}' if page else ''
        print(f'@@progress {int(percent)} {stage}{where}', file=sys.stderr, flush=True)


class ToolMissing(RuntimeError):
    pass


class ScaleUnverified(RuntimeError):
    pass


@dataclass(frozen=True)
class Word:
    value: str
    box: tuple[int, int, int, int]
    confidence: float
    vertical: bool = False


def dwg_engines(requested):
    """DWG writers to try, in order: AutoCAD > ODA > LibreDWG. An empty list means DXF only."""
    if requested == 'none':
        return []
    tools = find_tools()
    decode = tools['dwg2dxf']
    order = ['autocad', 'oda', 'libredwg'] if requested == 'auto' else [requested]
    engines = []
    for name in order:
        if name == 'libredwg' and tools['dxf2dwg'] and decode:
            engines.append(('libredwg', tools['dxf2dwg'], decode))
        if name in ('autocad', 'oda') and tools[name]:
            engines.append((name, tools[name], decode))
    if not engines and requested != 'auto':
        raise ToolMissing(f'DWG writer "{requested}" not found. Install: ' + install_hint('dwg'))
    if not engines:
        print('pdf2dwg: no DWG writer found (AutoCAD, ODA File Converter or LibreDWG); writing DXF only. '
              'Install one of: ' + install_hint('dwg'), file=sys.stderr)
    return engines


def oda_transcode(exe, source, destination, kind, job):
    in_dir, out_dir = job/'in', job/'out'
    in_dir.mkdir()
    out_dir.mkdir()
    staged = in_dir / f'drawing{source.suffix.lower()}'
    shutil.copy2(source, staged)
    output = run_tool([exe,in_dir,out_dir,'ACAD2010',kind, '0','1',staged.name])
    product = next((p for p in out_dir.iterdir() if p.suffix.lower()==f'.{kind.lower()}'),None)
    if product is None:
        raise RuntimeError(f'ODA produced no {kind} file. {output}')
    shutil.copy2(product,destination)


def autocad_save(exe, source, destination, job):
    """DXF -> DWG with AutoCAD's console: open the DXF, save it as DWG from a generated script."""
    folder = job/'autocad'
    folder.mkdir()
    staged = folder/'drawing.dxf'
    shutil.copy2(source, staged)
    product = folder/'drawing.dwg'
    script = folder/'save.scr'
    # Opening a DXF through /i is UNVERIFIED (Autodesk documents /i for DWG); when it fails in auto mode
    # the next DWG writer is tried.
    script.write_text('FILEDIA\n0\n'
                      f'_.SAVEAS\n{AUTOCAD_DWG_VERSION}\n"{product}"\n'
                      '_.QUIT\n', encoding='utf-8')
    output = run_tool([exe, '/i', staged, '/s', script, '/l', 'en-US'], timeout=600)
    if not product.is_file():
        raise RuntimeError(f'AutoCAD console wrote no DWG. {output[-2000:]}')
    shutil.copy2(product, destination)


def audit_doc(doc):
    audit=doc.audit()
    if audit.errors:
        raise ValueError(f'DXF audit reports {len(audit.errors)} errors')
    return {'errors':len(audit.errors),'fixes':len(audit.fixes)}


def dwg_output(source, destination, engine, job):
    name, exe, decoder = engine
    job = job/f'dwg-{name}'
    job.mkdir()
    if name=='oda':
        oda_transcode(exe,source,destination,'DWG',job)
    elif name=='autocad':
        autocad_save(exe,source,destination,job)
    else:
        run_tool([exe,'--as','r2000','-o',destination,source])
    with destination.open('rb') as handle:
        header=handle.read(6)
    if not re.fullmatch(rb'AC\d{4}',header):
        raise ValueError('DWG lacks a recognized file header')
    reopened=job/'reopened.dxf'
    oda=find_oda()
    if decoder:
        run_tool([decoder,'-o',reopened,destination])
        reader='libredwg'
    elif oda:
        folder=job/'read-back'
        folder.mkdir()
        oda_transcode(oda,destination,reopened,'DXF',folder)
        reader='oda'
    else:
        # No independent DWG reader is installed: only the file header can be checked.
        return {'exporter':name,'reader':None,'header':header.decode('ascii'),'entities':None,'audit':None}
    doc=ezdxf.readfile(reopened)
    audit=audit_doc(doc)
    entities=len(doc.modelspace())
    expected=len(ezdxf.readfile(source).modelspace())
    if entities!=expected:
        raise ValueError(f'DWG round trip entity count mismatch {entities} != {expected}')
    return {'exporter':name,'reader':reader,'header':header.decode('ascii'),'entities':entities,'audit':audit}


def copy_table(source_table, dest_table, attributes):
    for entry in source_table:
        name=entry.dxf.name
        fields={key:entry.dxf.get(key) for key in attributes if entry.dxf.hasattr(key)}
        if dest_table.has_entry(name):
            dest_table.get(name).update_dxf_attribs(fields)
        else:
            dest_table.new(name,dxfattribs=fields)


def korean_autocad_template(doc, font, bigfont, automatic=False):
    for name in ('Standard', 'PDF_OCR'):
        style = doc.styles.get(name)
        style.dxf.font = font
        if bigfont:
            style.dxf.bigfont = bigfont
        elif style.dxf.hasattr('bigfont'):
            style.dxf.discard('bigfont')
    return {'builtin':'korean-autocad','font':font,'bigfont':bigfont or None,'styles':['Standard','PDF_OCR'],
            'automatic':automatic}


def apply_template(doc, filename, job):
    if filename.suffix.lower()=='.dwg':
        decoder=shutil.which('dwg2dxf')
        oda=find_oda()
        expanded=job/'template.dxf'
        if decoder:
            run_tool([decoder,'-o',expanded,filename])
        elif oda:
            folder=job/'template-read'
            folder.mkdir()
            oda_transcode(oda,filename,expanded,'DXF',folder)
        else:
            raise ToolMissing('DWG templates need ODA File Converter or LibreDWG dwg2dxf; or use a DXF template')
    else:
        expanded=filename
    source=ezdxf.readfile(expanded)
    copy_table(source.layers,doc.layers,('color','lineweight','true_color','description'))
    copy_table(source.styles,doc.styles,('font','bigfont','height','width','oblique','flags','generation_flags'))
    copy_table(source.dimstyles,doc.dimstyles,('dimscale','dimtxt','dimasz','dimexo','dimexe','dimdli','dimlfac',
               'dimdec','dimclrd','dimclre','dimclrt','dimtad','dimtih','dimtoh','dimgap','dimzin','dimlunit'))
    frames = 0
    for layout in source.layouts:
        if layout.name=='Model':
            continue
        candidates=[e for e in layout.query('LWPOLYLINE') if e.dxf.layer.upper() in {'TITLE_FRAME','SHEET_BORDER'}]
        if not candidates:
            continue
        target=doc.layouts.new(f'Template {layout.name}')
        for e in candidates:
            if e.closed and len(e)>=4:
                target.add_lwpolyline(e.get_points('xyseb'),format='xyseb',close=True,
                                      dxfattribs={'layer':'TITLE_FRAME'})
                frames+=1
    return {'layers':len(source.layers),'text_styles':len(source.styles),'dimension_styles':len(source.dimstyles),
            'explicit_paper_frames':frames}


# ---- PDF access. Both back ends deliver the same neutral description of a page: ----
# path items in display coordinates (points, y downwards, page rotation applied), text spans,
# image coverage and a grayscale rendering. The conversion code below never calls a PDF library.

@dataclass
class PageData:
    height: float              # display height in points
    width: float
    paths: list                # one list of items per path: ('l',a,b) ('re',[4 corners]) ('c',a,b,c,d)
    spans: list                # (text, size_pt, origin_xy, rotation_deg)
    raster_coverage: float
    has_text: bool
    render: object             # render(dpi) -> 2-D uint8 array
    image_ppi: tuple = None    # (x, y) resolution of the embedded images, area-weighted; None without images
    path_styles: list = None   # per path: {'ocg': PDF layer name or None, 'rgb': (r,g,b) or None, 'width_pt': float}
    span_layers: list = None   # per span: PDF layer (optional content group) name or None
    span_boxes: list = None    # per span: (x0, y0, x1, y1) display points; only when the source was asked for them
    span_runs: list = None     # per span: (advance end, visible start, visible end) display points on the baseline, or
                               # None when unknown; only when the source was asked for them (want_runs)


def weighted_ppi(samples):
    """samples: (ppi_x, ppi_y, area). Area-weighted mean resolution of a page's embedded images."""
    total = sum(a for _, _, a in samples)
    if not samples or total <= 0:
        return None
    return (sum(x*a for x, _, a in samples)/total, sum(y*a for _, y, a in samples)/total)


def box_advance(wide, high, cos, sin):
    """Length along the text direction of a rotated text box, from its upright bounds; None near 45 degrees."""
    c, s = abs(cos), abs(sin)
    det = c*c-s*s
    return (wide*c-high*s)/det if abs(det) >= .2 else None


class MuPdfSource:
    want_runs = False

    def __init__(self, path):
        import pymupdf
        self.lib = pymupdf
        self.doc = pymupdf.open(path)
        if self.doc.needs_pass:
            raise ValueError('encrypted PDF requires an unlocked copy')

    def __len__(self):
        return len(self.doc)

    def close(self):
        self.doc.close()

    def page(self, index):
        pymupdf = self.lib
        page = self.doc[index]
        rot = page.rotation_matrix
        def p(q):
            q = q*rot
            return (q.x, q.y)
        paths = []
        for shape in page.get_drawings():
            items = []
            for item in shape['items']:
                kind = item[0]
                if kind=='l':
                    items.append(('l', p(item[1]), p(item[2])))
                elif kind in ('re','qu'):
                    region = item[1]
                    corners = ([region.tl,region.tr,region.br,region.bl] if kind=='re' else
                               [region.ul,region.ur,region.lr,region.ll])
                    items.append(('re', [p(c) for c in corners]))
                elif kind=='c':
                    items.append(('c', *[p(c) for c in item[1:]]))
                else:
                    items.append(('?',))
            paths.append(items)
        spans, runs = [], []
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                dx,dy = line['dir']
                for span in line['spans']:
                    spans.append((span['text'], span['size'], p(pymupdf.Point(span['origin'])),
                                  math.degrees(math.atan2(-dy,dx))-page.rotation))
                    if self.want_runs:
                        bx0, by0, bx1, by1 = span['bbox']
                        length = box_advance(bx1-bx0, by1-by0, dx, dy)
                        ox, oy = span['origin']
                        end = None if length is None else p(pymupdf.Point(ox+dx*length, oy+dy*length))
                        runs.append(None if end is None else (end, p(pymupdf.Point(ox, oy)), end))
        infos = page.get_image_info()
        boxes = [pymupdf.Rect(im['bbox']) & page.rect for im in infos]
        coverage = sum(b.get_area() for b in boxes)/max(page.rect.get_area(),1)
        samples = []
        for im, box in zip(infos, boxes):
            t = im.get('transform') or (0, 0, 0, 0, 0, 0)
            wide, high = math.hypot(t[0], t[1])/72, math.hypot(t[2], t[3])/72
            if im.get('width') and im.get('height') and wide > 0 and high > 0:
                samples.append((im['width']/wide, im['height']/high, box.get_area()))
        def render(dpi):
            pix = page.get_pixmap(dpi=dpi,colorspace=pymupdf.csGRAY,alpha=False)
            return np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
        return PageData(page.rect.height, page.rect.width, paths, spans, coverage,
                        bool(page.get_text().strip()), render, weighted_ppi(samples),
                        span_runs=runs if self.want_runs else None)


class PdfiumSource:
    want_boxes = False    # the self-check (learning) sets this to get the bounds of every text span
    want_runs = False     # text joining and the scale from dimensions need where every span starts and ends

    def __init__(self, path):
        import pypdfium2
        import pypdfium2.raw
        self.lib, self.raw = pypdfium2, pypdfium2.raw
        # Read the bytes in Python so that non-ASCII file names work on every platform.
        try:
            self.doc = pypdfium2.PdfDocument(Path(path).read_bytes())
        except pypdfium2.PdfiumError as exc:
            if exc.err_code in (4, 5):   # PDFium load errors 4 and 5: protected or unsupported security handler
                raise ValueError('encrypted PDF requires an unlocked copy') from exc
            raise

    def __len__(self):
        return len(self.doc)

    def close(self):
        self.doc.close()

    def page(self, index):
        import ctypes
        raw = self.raw
        page = self.doc[index]
        x0, y0, x1, y1 = page.get_cropbox()
        rotation = page.get_rotation() % 360
        width, height = (x1-x0, y1-y0) if rotation in (0, 180) else (y1-y0, x1-x0)
        def display(x, y):
            # PDF user space (y up) -> display points (y down) with /Rotate applied.
            if rotation == 0:
                u, v = x-x0, y-y0
            elif rotation == 90:
                u, v = y-y0, x1-x
            elif rotation == 180:
                u, v = x1-x, y1-y
            else:
                u, v = y1-y, x-x0
            return (u, height-v)
        def combine(m, n):
            # Apply m first, then n (PDF row-vector convention).
            a, b, c, d, e, f = m
            A, B, C, D, E, F = n
            return (a*A+b*C, a*B+b*D, c*A+d*C, c*B+d*D, e*A+f*C+E, e*B+f*D+F)
        def apply(m, x, y):
            return (m[0]*x+m[2]*y+m[4], m[1]*x+m[3]*y+m[5])
        def matrix(obj):
            fs = raw.FS_MATRIX()
            if not raw.FPDFPageObj_GetMatrix(obj, fs):
                return (1., 0., 0., 1., 0., 0.)
            return (fs.a, fs.b, fs.c, fs.d, fs.e, fs.f)
        textpage = page.get_textpage()
        paths, spans, image_area, samples = [], [], 0., []
        path_styles, span_layers, span_boxes, span_runs = [], [], [], []
        char_runs = self.char_runs(textpage, display) if self.want_runs else {}
        wchar = ctypes.POINTER(ctypes.c_ushort)
        def utf16(fn, *args):
            length, buffer = ctypes.c_ulong(), ctypes.create_string_buffer(512)
            if not fn(*args, ctypes.cast(buffer, wchar), 512, ctypes.byref(length)):
                return None
            return buffer.raw[:length.value].decode('utf-16-le', 'replace').rstrip('\x00')
        def ocg_name(obj, inherited):
            # A PDF layer (optional content group) is a marked-content tag 'OC' whose property dict has /Name.
            for k in range(raw.FPDFPageObj_CountMarks(obj)):
                mark = raw.FPDFPageObj_GetMark(obj, k)
                if utf16(raw.FPDFPageObjMark_GetName, mark) == 'OC':
                    name = utf16(raw.FPDFPageObjMark_GetParamStringValue, mark, b'Name')
                    if name and name.strip():
                        return name.strip()
            return inherited
        def style(obj, m, layer):
            r, g, b, a = (ctypes.c_uint() for _ in range(4))
            fill, stroke = ctypes.c_int(), ctypes.c_int()
            raw.FPDFPath_GetDrawMode(obj, ctypes.byref(fill), ctypes.byref(stroke))
            if stroke.value:
                ok = raw.FPDFPageObj_GetStrokeColor(obj, r, g, b, a)
            else:
                ok = raw.FPDFPageObj_GetFillColor(obj, r, g, b, a)
            width = ctypes.c_float()
            raw.FPDFPageObj_GetStrokeWidth(obj, ctypes.byref(width))
            scale = math.sqrt(abs(m[0]*m[3]-m[1]*m[2]))
            return {'ocg': layer, 'rgb': (r.value, g.value, b.value) if ok else None,
                    'width_pt': float(width.value)*scale if stroke.value else 0.}
        def walk(count, get, parent, ctm, depth, layer=None):
            nonlocal image_area
            for i in range(count(parent)):
                obj = get(parent, i)
                kind = raw.FPDFPageObj_GetType(obj)
                m = combine(matrix(obj), ctm)
                own = ocg_name(obj, layer)
                if kind == raw.FPDF_PAGEOBJ_FORM and depth < 15:
                    walk(raw.FPDFFormObj_CountObjects, raw.FPDFFormObj_GetObject, obj, m, depth+1, own)
                elif kind == raw.FPDF_PAGEOBJ_PATH:
                    paths.append(path_items(obj, m))
                    path_styles.append(style(obj, m, own))
                elif kind == raw.FPDF_PAGEOBJ_TEXT:
                    span_layers.append(own)
                    size = ctypes.c_float()
                    n = raw.FPDFTextObj_GetText(obj, textpage, None, 0)   # bytes of UTF-16LE incl. NUL
                    buffer = ctypes.create_string_buffer(max(n, 2))
                    raw.FPDFTextObj_GetText(obj, textpage, ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ushort)), n)
                    value = buffer.raw[:max(n-2, 0)].decode('utf-16-le', 'replace')
                    raw.FPDFTextObj_GetFontSize(obj, size)
                    scale = math.sqrt(abs(m[0]*m[3]-m[1]*m[2]))
                    spans.append((value, size.value*scale, display(m[4], m[5]),
                                  math.degrees(math.atan2(m[1], m[0]))-rotation))
                    if self.want_runs:
                        span_runs.append(char_runs.get(ctypes.cast(obj, ctypes.c_void_p).value))
                    if self.want_boxes:
                        bl, bb, br, bt = (ctypes.c_float() for _ in range(4))
                        raw.FPDFPageObj_GetBounds(obj, bl, bb, br, bt)
                        xs, ys = zip(display(bl.value, bb.value), display(br.value, bt.value))
                        span_boxes.append((min(xs), min(ys), max(xs), max(ys)))
                elif kind == raw.FPDF_PAGEOBJ_IMAGE:
                    corners = [display(*apply(m, u, v)) for u, v in ((0,0),(1,0),(1,1),(0,1))]
                    xs = [min(max(c[0],0),width) for c in corners]
                    ys = [min(max(c[1],0),height) for c in corners]
                    area = (max(xs)-min(xs))*(max(ys)-min(ys))
                    image_area += area
                    pw, ph = ctypes.c_uint(), ctypes.c_uint()
                    wide, high = math.hypot(m[0], m[1])/72, math.hypot(m[2], m[3])/72
                    if raw.FPDFImageObj_GetImagePixelSize(obj, pw, ph) and wide > 0 and high > 0 and pw.value:
                        samples.append((pw.value/wide, ph.value/high, area))
        def path_items(obj, m):
            items, start, current = [], None, None
            segments = [raw.FPDFPath_GetPathSegment(obj, j) for j in range(raw.FPDFPath_CountSegments(obj))]
            j = 0
            while j < len(segments):
                seg = segments[j]
                fx, fy = ctypes.c_float(), ctypes.c_float()
                raw.FPDFPathSegment_GetPoint(seg, fx, fy)
                point = display(*apply(m, fx.value, fy.value))
                kind = raw.FPDFPathSegment_GetType(seg)
                if kind == raw.FPDF_SEGMENT_MOVETO:
                    start = current = point
                elif kind == raw.FPDF_SEGMENT_LINETO:
                    items.append(('l', current, point))
                    current = point
                elif kind == raw.FPDF_SEGMENT_BEZIERTO and j+2 < len(segments):
                    controls = [point]
                    for k in (1, 2):
                        raw.FPDFPathSegment_GetPoint(segments[j+k], fx, fy)
                        controls.append(display(*apply(m, fx.value, fy.value)))
                    items.append(('c', current, *controls))
                    current = controls[-1]
                    seg = segments[j+2]
                    j += 2
                else:
                    items.append(('?',))
                if raw.FPDFPathSegment_GetClose(seg) and start is not None and current != start:
                    items.append(('l', current, start))
                    current = start
                j += 1
            return items
        walk(raw.FPDFPage_CountObjects, raw.FPDFPage_GetObject, page, (1., 0., 0., 1., 0., 0.), 0)
        has_text = bool(textpage.get_text_range().strip())
        def render(dpi):
            bitmap = page.render(scale=dpi/72, grayscale=True)
            return np.ascontiguousarray(bitmap.to_numpy())
        return PageData(height, width, paths, spans, image_area/max(width*height, 1), has_text, render,
                        weighted_ppi(samples), path_styles, span_layers, span_boxes if self.want_boxes else None,
                        span_runs if self.want_runs else None)

    def char_runs(self, textpage, display):
        """{text object address: (advance end, visible start, visible end)} from the character boxes."""
        import ctypes
        raw, runs = self.raw, {}
        box, x, y = raw.FS_RECTF(), ctypes.c_double(), ctypes.c_double()
        for i in range(raw.FPDFText_CountChars(textpage)):
            obj = raw.FPDFText_GetTextObject(textpage, i)
            if not obj or not raw.FPDFText_GetLooseCharBox(textpage, i, box) \
                    or not raw.FPDFText_GetCharOrigin(textpage, i, x, y):
                continue
            angle = -raw.FPDFText_GetCharAngle(textpage, i)      # PDFium counts clockwise
            cos, sin = math.cos(angle), math.sin(angle)
            length = box_advance(abs(box.right-box.left), abs(box.top-box.bottom), cos, sin)
            if length is None:
                continue
            start, end = display(x.value, y.value), None
            # The box of a rotated character starts at its origin: the direction with the box centre on its side.
            side = ((box.left+box.right)/2-x.value)*cos+((box.top+box.bottom)/2-y.value)*sin
            length = math.copysign(length, side)
            end = display(x.value+cos*length, y.value+sin*length)
            seen = chr(raw.FPDFText_GetUnicode(textpage, i)).strip() != ''
            key = ctypes.cast(obj, ctypes.c_void_p).value
            old = runs.get(key)
            runs[key] = (end, (old and old[1]) or (start if seen else None), end if seen else (old and old[2]))
        return runs


class ImageSource:
    """A PNG/JPG/TIFF scan or photo of a plan, used as one raster page at its own pixel size."""
    def __init__(self, path):
        data = np.fromfile(str(path), dtype=np.uint8)    # np.fromfile + imdecode accept non-ASCII paths
        self.gray = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
        if self.gray is None:
            raise ValueError(f'cannot read image {path}')
        from PIL import Image
        with Image.open(path) as image:
            dpi = image.info.get('dpi')
        self.dpi = round(float(dpi[0])) if dpi and 50 <= float(dpi[0]) <= 1200 else None

    def __len__(self):
        return 1

    def close(self):
        pass


def open_source(path, backend):
    if path.suffix.lower() in IMAGE_SUFFIXES:
        return ImageSource(path)
    return (PdfiumSource if backend=='pdfium' else MuPdfSource)(path)


def pdf_mode(page):
    paths=page.paths
    raster_coverage=page.raster_coverage
    if raster_coverage>.20 and len(paths)<12:
        return 'raster',paths,raster_coverage
    if paths or page.has_text:
        return 'vector',paths,raster_coverage
    return 'raster',paths,raster_coverage


LINEWEIGHTS = (0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211)
BAD_LAYER_CHARS = re.compile(r'[<>/\\":;?*|=`,\x00-\x1f]')


def layer_for(doc, style):
    """DXF layer of one PDF path: its PDF layer (optional content group) name, else its colour, else PDF_VECTOR."""
    if not style:
        return 'PDF_VECTOR'
    if style.get('ocg'):
        name = BAD_LAYER_CHARS.sub('_', style['ocg'])[:255].strip() or 'PDF_LAYER'
    elif style.get('rgb'):
        name = 'PDF_%02X%02X%02X' % tuple(style['rgb'])
    else:
        return 'PDF_VECTOR'
    if name not in doc.layers:
        attribs = {'color': 7}
        layer = doc.layers.add(name, **attribs)
        if style.get('rgb') and not style.get('ocg'):
            layer.rgb = tuple(style['rgb'])
    return name


def path_attribs(doc, style, factor):
    attribs = {'layer': layer_for(doc, style)}
    if style:
        if style.get('rgb') is not None:
            attribs['true_color'] = ezdxf.colors.rgb2int(tuple(style['rgb']))
        width_mm = style.get('width_pt', 0.) * POINT_MM       # paper width; DXF lineweights are paper mm/100
        if width_mm > 0:
            attribs['lineweight'] = min(LINEWEIGHTS, key=lambda w: abs(w - width_mm*100))
    return attribs


def bezier_arc(a, b, c, d, tol):
    """Circle arc (centre, radius, start deg, signed sweep deg) if the cubic a,b,c,d is one, else None."""
    a, b, c, d = (np.asarray(v, float) for v in (a, b, c, d))
    def at(t):
        return (1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t**2*c + t**3*d
    m = at(.5)
    ax, ay = a; bx, by = m; cx, cy = d
    den = 2*(ax*(by-cy) + bx*(cy-ay) + cx*(ay-by))
    if abs(den) < 1e-12:
        return None
    ux = ((ax*ax+ay*ay)*(by-cy) + (bx*bx+by*by)*(cy-ay) + (cx*cx+cy*cy)*(ay-by))/den
    uy = ((ax*ax+ay*ay)*(cx-bx) + (bx*bx+by*by)*(ax-cx) + (cx*cx+cy*cy)*(bx-ax))/den
    centre = np.array([ux, uy])
    r = float(np.hypot(*(a-centre)))
    if r <= 0 or r > 1e9:
        return None
    limit = max(tol, 2e-3*r)
    if any(abs(float(np.hypot(*(at(t)-centre))) - r) > limit for t in (.125, .25, .375, .625, .75, .875)):
        return None
    # The end tangents must be perpendicular to the radius (rules out S-curves through three cocircular points).
    for p, q in ((a, b), (d, c)):
        tangent, radius = q-p, p-centre
        if np.hypot(*tangent) > 1e-12 and abs(np.dot(tangent, radius))/(np.hypot(*tangent)*r) > .035:
            return None
    a0 = math.degrees(math.atan2(a[1]-centre[1], a[0]-centre[0]))
    am = math.degrees(math.atan2(m[1]-centre[1], m[0]-centre[0]))
    a1 = math.degrees(math.atan2(d[1]-centre[1], d[0]-centre[0]))
    ccw = (a1-a0) % 360
    if ccw < 1e-9:
        ccw = 360.
    sweep = ccw if (am-a0) % 360 <= ccw else ccw-360
    if abs(sweep) > 181:
        return None
    return centre, r, a0, sweep


def vector_page(msp,page,paths,scale,x_offset):
    factor=scale*POINT_MM
    doc=msp.doc
    styles=page.path_styles or [None]*len(paths)
    tol=.05*factor                       # 0.05 pt on paper, in model mm
    def point(p):
        return x_offset+p[0]*factor,(page.height-p[1])*factor
    skipped=0
    counts={'lines':0,'polylines':0,'arcs':0,'circles':0,'curves':0}
    def emit_lines(points,attribs,closed):
        if len(points)==2:
            msp.add_line(points[0],points[1],dxfattribs=attribs)
            counts['lines']+=1
        else:
            msp.add_lwpolyline(points[:-1] if closed else points,close=closed,format='xy',dxfattribs=attribs)
            counts['polylines']+=1
    def emit_arcs(group,attribs):
        centre=np.mean([g[0] for g in group],axis=0)
        r=float(np.mean([g[1] for g in group]))
        sweep=sum(g[3] for g in group)
        if abs(sweep)>=359.5:
            msp.add_circle(tuple(centre),r,dxfattribs=attribs)
            counts['circles']+=1
            return
        start=group[0][2]
        a0,a1=(start,start+sweep) if sweep>0 else (start+sweep,start)
        msp.add_arc(tuple(centre),r,a0%360,a1%360,dxfattribs=attribs)
        counts['arcs']+=1
    for shape,style in zip(paths,styles):
        attribs=path_attribs(doc,style,factor) if style else {'layer':'PDF_VECTOR'}
        # Model-space items; consecutive items that touch form one run.
        runs,run,last=[],[],None
        for item in shape:
            kind=item[0]
            if kind=='l':
                a,b=point(item[1]),point(item[2])
                if math.dist(a,b)<=1e-9:
                    continue
                piece=('l',a,b)
            elif kind=='c':
                pts=[point(p) for p in item[1:]]
                piece=('c',*pts)
            elif kind=='re':
                if run:
                    runs.append(run); run=[]
                emit_lines([point(p) for p in item[1]]+[point(item[1][0])],attribs,True)
                last=None
                continue
            else:
                skipped+=1
                continue
            if run and (last is None or math.dist(last,piece[1])>1e-6):
                runs.append(run); run=[]
            run.append(piece)
            last=piece[-1]
        if run:
            runs.append(run)
        for run in runs:
            closed_run=math.dist(run[0][1],run[-1][-1])<=1e-6 and len(run)>1
            only_lines=all(p[0]=='l' for p in run)
            i=0
            while i<len(run):
                piece=run[i]
                if piece[0]=='l':
                    points=[piece[1],piece[2]]
                    i+=1
                    while i<len(run) and run[i][0]=='l':
                        points.append(run[i][2]); i+=1
                    emit_lines(points,attribs,closed_run and only_lines and len(points)>3)
                    continue
                arc=bezier_arc(*piece[1:],tol)
                if arc is None:
                    a,b,c,d=np.array(piece[1:])
                    t=np.linspace(0,1,25)[:,None]
                    curve=(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t**2*c+t**3*d
                    msp.add_lwpolyline(curve,format='xy',dxfattribs=attribs)
                    counts['curves']+=1
                    i+=1
                    continue
                group=[arc]
                i+=1
                while i<len(run) and run[i][0]=='c':
                    nxt=bezier_arc(*run[i][1:],tol)
                    if (nxt is None or np.hypot(*(nxt[0]-arc[0]))>max(tol,2e-3*arc[1]) or
                            abs(nxt[1]-arc[1])>max(tol,2e-3*arc[1]) or (nxt[3]>0)!=(arc[3]>0)):
                        break
                    group.append(nxt); i+=1
                emit_arcs(group,attribs)
    layers=page.span_layers or [None]*len(page.spans)
    for (text,size,origin,rotation),ocg in zip(page.spans,layers):
        value=text.strip()
        if value:
            layer=layer_for(doc,{'ocg':ocg}) if ocg else 'TEXT'
            msp.add_text(value,dxfattribs={'layer':layer,'style':'PDF_OCR','height':size*factor*.72,
                'rotation':rotation}).set_placement(point(origin))
    return page.width*factor, {'unsupported_path_items':skipped,'mm_per_pdf_point':factor,'vector_entities':counts,
                               'pdf_layers_used':sorted({s['ocg'] for s in styles if s and s.get('ocg')})}


# ---- Vector pages: join text pieces, measure the scale from the dimensions, turn the drawing upright. ----
# Every length is on paper; text height h is the height written to the DXF (0.72 x font size).

STANDARD_SCALES = (1, 2, 5, 10, 20, 25, 30, 40, 50, 60, 75, 80, 100, 120, 125, 150, 200, 250, 300, 400, 500, 600, 800,
                   1000, 1200, 2000, 2500, 3000, 5000, 6000, 10000)
CAP = .72


@dataclass
class TextRun:
    text: str
    size: float
    origin: tuple
    rotation: float
    layer: object
    start: tuple               # visible start and end on the baseline, None when unknown
    end: tuple
    parts: list                # the pieces of the PDF this text was joined from


def page_segments(paths):
    """All drawn lines of a page as an (n, 4) array of display points; curves as four chords."""
    out=[]
    for shape in paths:
        for item in shape:
            if item[0]=='l':
                out.append((*item[1],*item[2]))
            elif item[0]=='re':
                q=item[1]
                out.extend((*q[i],*q[(i+1)%4]) for i in range(4))
            elif item[0]=='c':
                a,b,c,d=(np.array(v,float) for v in item[1:])
                pts=[(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d for t in (0,.25,.5,.75,1)]
                out.extend((*p,*q) for p,q in zip(pts,pts[1:]))
    return np.array(out,float).reshape(-1,4)


def text_axes(rotation):
    """Unit vectors along the text and up from its baseline, in display points (y downwards)."""
    c,s=math.cos(math.radians(rotation)),math.sin(math.radians(rotation))
    return np.array([c,-s]),np.array([-s,-c])


def crosses(segments,a,b,up,height):
    """True when a drawn line crosses the gap between two texts (a, b: baseline points on its two sides)."""
    if not len(segments):
        return False
    along=np.subtract(b,a)
    p,d=segments[:,:2],segments[:,2:]-segments[:,:2]
    for level in (.2,.5,.8):
        q=np.asarray(a)+up*height*level
        den=d[:,0]*along[1]-d[:,1]*along[0]
        with np.errstate(divide='ignore',invalid='ignore'):
            t=((q[0]-p[:,0])*along[1]-(q[1]-p[:,1])*along[0])/den
            u=((q[0]-p[:,0])*d[:,1]-(q[1]-p[:,1])*d[:,0])/den
        if np.any((np.abs(den)>1e-12)&(t>=0)&(t<=1)&(u>=0)&(u<=1)):
            return True
    return False


def join_spans(page,segments):
    """Text spans of one line that belong together, as one TextRun each; everything else stays as it is."""
    spans=page.spans
    layers=page.span_layers or [None]*len(spans)
    runs=page.span_runs or [None]*len(spans)
    n=len(spans)
    follow,lead={},{}
    known=[i for i in range(n) if runs[i] is not None and spans[i][1]>0]
    if known:
        origins=np.array([spans[i][2] for i in known],float)
        sizes=np.array([spans[i][1] for i in known])
        angles=np.array([spans[i][3] for i in known])
        blank=np.array([not spans[i][0].strip() for i in known])
        for k,i in enumerate(known):
            u,up=text_axes(angles[k])
            h=CAP*np.minimum(sizes,sizes[k])
            gap=(origins-runs[i][0])@u
            ok=(np.abs((angles-angles[k]+180)%360-180)<=1)&(np.abs((origins-origins[k])@up)<=.15*h)
            ok&=(gap>=-.15*h)&(gap<=.5*h)&((origins-origins[k])@u>0)
            ok&=blank|blank[k]|(np.abs(sizes-sizes[k])<=.1*np.maximum(sizes,sizes[k]))
            ok[k]=False
            for m in np.flatnonzero(ok):
                j=known[m]
                if layers[j]==layers[i]:
                    follow.setdefault(i,[]).append((abs(float(gap[m])),j))
        # Each piece takes its nearest successor; a piece wanted twice goes to the nearer one.
        for gap,i,j in sorted((min(v)[0],i,min(v)[1]) for i,v in follow.items()):
            lead.setdefault(j,i)
    after={i:j for j,i in lead.items()}
    def single(i):
        text,size,origin,rotation=spans[i]
        run=runs[i] or (None,None,None)
        return TextRun(text,size,origin,rotation,layers[i],run[1],run[2],[text])
    out,done=[],set()
    for i in range(n):
        if i in lead or i in done:
            continue
        done.add(i)
        current,last=single(i),i
        out.append((i,current))
        while last in after:
            j=after[last]
            done.add(j)
            piece=single(j)
            u,up=text_axes(piece.rotation)
            step=float(np.dot(np.subtract(piece.origin,runs[last][0]),u))
            h=CAP*min(spans[last][1],piece.size)
            space=step>=.25*h or current.text[-1:].isspace() or piece.text[:1].isspace()
            last=j
            if not piece.text.strip():
                current.text+=piece.text or ' '
                continue
            if current.text.strip() and current.end is not None and piece.start is not None:
                size=min(current.size,piece.size)
                h=CAP*size
                left,right=current.text.strip(),piece.text.strip()
                wide=float(np.dot(np.subtract(piece.start,current.end),u))
                digits=left[-1].isdigit() and right[0].isdigit() and not space and step>=.1*h
                margin=u*.05*h
                keep=(wide<=size and abs(current.size-piece.size)<=.1*max(current.size,piece.size) and not digits
                      and not (number(left) and number(right))
                      and not crosses(segments,np.subtract(current.end,margin),np.add(piece.start,margin),up,h))
            else:
                keep=not current.text.strip()
                if keep:                       # only blanks so far: the text begins with this piece
                    out[-1]=(j,piece)
                    current=piece
                    continue
            if not keep:
                current=piece
                out.append((j,current))
                continue
            current.text=re.sub(r'\s+',' ',current.text.rstrip()+(' ' if space else '')+piece.text.lstrip())
            current.end=piece.end
            current.parts.append(piece.text)
    return [run for _,run in sorted(out,key=lambda item:item[0])]


def standard_scale(ratio):
    best=min(STANDARD_SCALES,key=lambda s:abs(math.log(ratio/s)))
    return best if abs(ratio/best-1)<=.01 else None


def line_ends(places,lengths,h):
    """One place per line end. A dot, tick or arrow crosses the dimension line several times next to its extension
    line; crossings closer than h/2 are one end, at the longest line there (or in their middle without a long one)."""
    order=np.argsort(places)
    places,lengths=places[order],lengths[order]
    out=[]
    for part in np.split(np.arange(len(places)),np.flatnonzero(np.diff(places)>.5*h)+1):
        k=part[np.argmax(lengths[part])]
        out.append(places[k] if lengths[k]>=2*h else (places[part[0]]+places[part[-1]])/2)
    return np.array(out)


def dimension_candidates(run,segments):
    """[(gap, ratio, end a, end b)]: pairs of line ends that a dimension number can label, shortest gap first."""
    value=number(run.text.strip())
    if value is None or run.start is None or run.end is None or not len(segments):
        return []
    along,up=text_axes(run.rotation)
    h=CAP*run.size
    centre=(np.array(run.start)+run.end)/2+up*h/2
    half=float(np.dot(np.subtract(run.end,run.start),along))/2
    # The usual text runs along its line; some styles write every number horizontally, beside a vertical line.
    return sorted(line_candidates(value,centre,along,up,half,h/2,h,segments)
                  +line_candidates(value,centre,up,along,h/2,half,h,segments))


def line_candidates(value,centre,u,across,half,reach,h,segments):
    """Candidates on lines in direction u; the text covers +-half along the line and +-reach across it."""
    a,b=segments[:,:2]-centre,segments[:,2:]-centre
    ua,va,ub,vb=a@u,a@across,b@u,b@across
    length=np.hypot(ub-ua,vb-va)
    slope=np.abs(vb-va)/np.maximum(length,1e-12)
    flat=(length>1e-6)&(slope<=math.sin(math.radians(1)))&(np.abs(va+vb)/2<=reach+1.5*h)
    cross=(length>1e-6)&(slope>=math.sin(math.radians(15)))
    rows=[]
    for v in np.sort((va+vb)[flat]/2):
        if not rows or v-rows[-1]>.15*h:
            rows.append(float(v))
    found=[]
    for row in rows:
        mine=flat&(np.abs((va+vb)/2-row)<=.15*h)
        parts=sorted(zip(np.minimum(ua,ub)[mine].tolist(),np.maximum(ua,ub)[mine].tolist()))
        if abs(row)<reach+.5*h:                # the text sits in the line: its own place may be a break
            parts=sorted(parts+[(-half-h,half+h)])
        cover=[]
        for lo,hi in parts:
            if cover and lo<=cover[-1][1]+1e-6:
                cover[-1][1]=max(cover[-1][1],hi)
            else:
                cover.append([lo,hi])
        tol=.15*h
        touch=cross&(np.minimum(va,vb)<=row+tol)&(np.maximum(va,vb)>=row-tol)
        if not touch.any():
            continue
        t=np.clip((row-va[touch])/(vb-va)[touch],0,1)
        stops=line_ends(ua[touch]+t*(ub-ua)[touch],length[touch],h)
        for x in stops[stops<0][-12:][::-1]:
            for y in stops[stops>0][:12]:
                gap=float(y-x)
                if gap<h or abs(x+y)/2>max(.5*h,.05*gap):
                    continue
                drawn=sum(max(0.,min(hi,y)-max(lo,x)) for lo,hi in cover)
                if drawn<.9*gap:
                    continue
                ends=[tuple(np.round(centre+u*q+across*row,1).tolist()) for q in (x,y)]
                found.append((gap,value/(gap*POINT_MM),*ends))
    return found


SCALE_TEXT=re.compile(r'(?<![\d/:.])1\s*[/:]\s*([\d,]+)(?![\d/:.])')
SCALE_LABEL=re.compile(r'SCALE|축\s*척|(?<![A-Z])S\s*[=:.]',re.I)
SLOPE_LABEL=re.compile(r'SLOPE|RAMP|구\s*배|경\s*사|기\s*울\s*기|물\s*매',re.I)


def printed_scales(runs):
    """Scales written on the drawing (1/150, 1:150, S=1/150). Only a cross-check of the measured scale."""
    labelled,plain=[],[]
    for run in runs:
        if SLOPE_LABEL.search(run.text):
            continue
        for match in SCALE_TEXT.finditer(run.text):
            digits=match.group(1).replace(',','')
            if digits.isdigit() and int(digits)>=10 and int(digits) in STANDARD_SCALES:
                (labelled if SCALE_LABEL.search(run.text) else plain).append(int(digits))
    return sorted(set(labelled)) or sorted(set(plain))


def measure_scale(runs,segments):
    """(ratio or None, facts): the drawing scale from dimension numbers and the lines they label."""
    printed=printed_scales(runs)
    facts={'scale_printed':printed,'scale_measured':None,'scale_standard':None,'scale_dimensions':[]}
    def give_up(reason,text):
        shown=' and '.join(f'1:{n}' for n in printed)
        facts['scale_reason']=reason
        facts['scale_warning']=(f'{text}, so the drawing keeps its paper size (1 mm on paper = 1 mm in CAD)'
            +(f'. The drawing says {shown}' if printed else '')
            +f'. For real size run again with the scale, e.g. --paper-scale {printed[-1] if printed else 100}.')
        return None,facts
    candidates=[(k,number(run.text.strip()),dimension_candidates(run,segments)) for k,run in enumerate(runs)
                if number(run.text.strip()) is not None]
    flat=sorted((c[1],k) for k,_,found in candidates for c in found)
    best=(0,0.)
    lo=0
    for hi in range(len(flat)):                # the 1 % wide window with the most different dimensions
        while flat[hi][0]/flat[lo][0]>1.01:
            lo+=1
        support=len({k for _,k in flat[lo:hi+1]})
        if support>=best[0] and support:       # equal support: the larger ratio, i.e. the nearer line ends
            best=(support,math.sqrt(flat[lo][0]*flat[hi][0]))
    if best[0]<2:
        return give_up('no_dimensions','the scale could not be measured from the dimensions')
    used,others,lines,against=[],[],set(),0
    for k,value,found in candidates:
        mine=[c for c in found if abs(c[1]/best[1]-1)<=.0051]
        if mine:
            pick=min(mine,key=lambda c:abs(c[1]/best[1]-1))
            ends=tuple(sorted(pick[2:]))
            if ends not in lines:
                lines.add(ends)
                used.append((value,pick[0]*POINT_MM,pick[1]))
        elif found:
            against+=1
            other=standard_scale(found[0][1])
            if other:
                others.append(other)
    values=[u[0] for u in used]
    if len(used)<2 or max(values)<min(values)*1.05:
        return give_up('no_dimensions','the scale could not be measured from the dimensions')
    measured=float(np.median([u[2] for u in used]))
    standard=standard_scale(measured)
    facts['scale_measured']=round(measured,4)
    facts['scale_dimensions']=[{'value':v,'paper_mm':round(g,3),'ratio':round(r,3)} for v,g,r in used]
    if standard is None:
        return give_up('not_standard',f'the dimensions measure 1:{measured:.4g}, which is not a usual drawing scale')
    if any(others.count(o)>=2 and o!=standard for o in others) or against*4>len(used):
        facts['scale_other_dimensions']=sorted(set(others))
        return give_up('dimensions_disagree','the dimensions do not agree on one scale')
    if printed and standard not in printed:
        return give_up('printed_disagrees',f'the dimensions measure 1:{standard}, but the drawing says another scale')
    facts['scale_standard']=standard
    # A print whose size was only rounded (whole points: up to 0.084 % on A4) has the exact standard scale. A shrunk or
    # enlarged print follows its dimensions, but only when at least three of them agree within 0.2 %.
    close=sum(abs(u[2]/measured-1)<=.001 for u in used)
    if abs(measured/standard-1)>.001 and close>=3:
        facts['scale_print_percent']=round((standard/measured-1)*100,2)     # how much larger (+) or smaller (-) it is
        return measured,facts
    return float(standard),facts


def upright_turn(spans):
    """(counter-clockwise quarter turns in degrees that make the text upright or 0, share of sideways characters)."""
    count={0:0,90:0,180:0,270:0}
    total=0
    for text,_,_,rotation in spans:
        chars=len(re.sub(r'\s','',text))
        total+=chars
        near=round(rotation/90)*90
        if abs(rotation-near)<=5:
            count[near%360]+=chars
    if not total:
        return 0,0.
    share=(total-count[0]-(total-sum(count.values())))/total
    angle=max((90,180,270),key=count.get)
    return ((360-angle) if share>=.75 and count[angle]>total/2 else 0),share


def turned(page,turn):
    """The page turned counter-clockwise by 90, 180 or 270 degrees."""
    from dataclasses import replace
    wide,high=page.width,page.height
    move={90:lambda p:(p[1],wide-p[0]),180:lambda p:(wide-p[0],high-p[1]),270:lambda p:(high-p[1],p[0])}[turn]
    paths=[[(item[0],[move(p) for p in item[1]]) if item[0]=='re' else (item[0],*[move(p) for p in item[1:]])
            for item in shape] for shape in page.paths]
    spans=[(text,size,move(origin),(rotation+turn+180)%360-180) for text,size,origin,rotation in page.spans]
    if turn!=180:
        wide,high=high,wide
    return replace(page,width=wide,height=high,paths=paths,spans=spans)


def prepare_vector(page,paths,args):
    """(page to draw, model-to-paper ratio, facts for the report) of a vector page."""
    from dataclasses import replace
    page=replace(page,paths=paths)
    facts={}
    ratio=args.paper_scale or 1
    measure=not args.no_auto_scale and not args.paper_scale
    if measure or not args.no_join_text:
        segments=page_segments(paths)
        runs=join_spans(page,segments)
    if not args.no_auto_scale:
        source='user'
        if measure:
            found,facts=measure_scale(runs,segments)
            source='dimensions' if found else 'paper'
            ratio=found or 1
        facts={'scale_source':source,'scale_ratio':ratio,**facts}
    if not args.no_join_text:
        joined=[{'text':run.text.strip(),'parts':run.parts} for run in runs if len(run.parts)>1]
        facts.update(text_pieces=sum(bool(s[0].strip()) for s in page.spans),
                     texts=sum(bool(run.text.strip()) for run in runs),joined_texts=joined)
        page=replace(page,spans=[(run.text,run.size,run.origin,run.rotation) for run in runs],
                     span_layers=[run.layer for run in runs] if page.span_layers else None)
    if not args.no_upright:
        turn,share=upright_turn(page.spans)
        facts.update(turned_degrees=turn,sideways_text_share=round(share,4))
        if turn:
            page=turned(page,turn)
    return page,ratio,facts


def deskew(gray):
    floor=min(gray.shape)
    edges=cv2.Canny(gray,45,145)
    lines=cv2.HoughLinesP(edges,1,np.pi/1800,threshold=max(30,int(floor*.045)),
                         minLineLength=int(floor*.115),maxLineGap=max(5,int(floor*.012)))
    if lines is None:
        return gray,0.
    lines=lines.reshape(-1,4)
    vectors=lines[:,2:]-lines[:,:2]
    angles=(np.degrees(np.arctan2(vectors[:,1],vectors[:,0]))+45)%90-45
    weights=np.linalg.norm(vectors,axis=1)
    keep=np.abs(angles)<6
    if not keep.any():
        return gray,0.
    indices=np.argsort(angles[keep])
    theta=float(angles[keep][indices][np.searchsorted(np.cumsum(weights[keep][indices]),weights[keep].sum()/2)])
    if abs(theta)<.07:
        return gray,0.
    matrix=cv2.getRotationMatrix2D((gray.shape[1]/2,gray.shape[0]/2),theta,1.)
    return cv2.warpAffine(gray,matrix,gray.shape[::-1],flags=cv2.INTER_LINEAR,borderValue=255),theta


def ocr_once(image,job,lang,tessdata,variant,rotation=0,psm=11):
    suffix=f'{variant}-{rotation}'
    ok,png=cv2.imencode('.png',image)
    if not ok:
        raise RuntimeError(f'Unable to encode OCR input {suffix}')
    # The image goes through stdin, so no file path has to survive the OCR program's argument handling.
    args=[TESSERACT,'stdin','stdout','-l',lang,'--psm',str(psm)]
    if tessdata:
        args+=['--tessdata-dir',str(tessdata)]
    output=run_tool(args+['-c','tessedit_create_tsv=1'],stdin=png.tobytes())
    if not output.startswith('level\tpage_num\t'):
        raise RuntimeError(f'Tesseract did not return TSV for {suffix}')
    reader=csv.DictReader(io.StringIO(output),delimiter='\t',quoting=csv.QUOTE_NONE)
    rows=[]
    for item in reader:
        value=item.get('text','').strip()
        if not value or float(item['conf'])<25:
            continue
        x,y,w,h=(int(item[k]) for k in ('left','top','width','height'))
        if rotation==-90:
            x,y,w,h=image.shape[0]-y-h,x,h,w
        elif rotation==90:
            x,y,w,h=y,image.shape[1]-x-w,h,w
        value=value.strip('.,·•<>[]{}|')
        if value:
            rows.append(Word(value,(x,y,w,h),float(item['conf']),bool(rotation)))
    return rows


_RAPID=None


def rapid_available():
    """RapidOCR usable offline: the package imports and the three pinned model files are in the runtime cache."""
    if not all((RAPID_MODEL_DIR / name).is_file() for name in RAPID_MODELS):
        return False
    try:
        quiet_onnxruntime()
        import rapidocr  # noqa: F401
        return True
    except ImportError:
        return False


def quiet_onnxruntime():
    """Imports onnxruntime with its usage events off: the variable at the top of this file works from the import on, this
    call is the library's own switch (absent from builds without telemetry)."""
    import onnxruntime
    if hasattr(onnxruntime,'disable_telemetry_events'):
        onnxruntime.disable_telemetry_events()


def rapid_engine():
    """RapidOCR (Apache-2.0) with the PaddleOCR PP-OCRv5 Korean recogniser, run by onnxruntime (MIT)."""
    global _RAPID
    if _RAPID is None:
        quiet_onnxruntime()
        from rapidocr import RapidOCR, LangRec, OCRVersion, ModelType
        params={'Global.log_level':'error','Rec.lang_type':LangRec.KOREAN,'Rec.ocr_version':OCRVersion.PPOCRV5,
                'Rec.model_type':ModelType.MOBILE}
        params['Global.model_root_dir']=str(RAPID_MODEL_DIR)
        _RAPID=RapidOCR(params=params)
    return _RAPID


def clean_label(value):
    return re.sub(r'^[^0-9A-Za-z가-힣(<]+|[^0-9A-Za-z가-힣)>%]+$','',value.strip())


def ink_box(gray,x,y,w,h):
    """Shrink a detector box to the ink inside it. RapidOCR boxes are padded (unclipped) around the text, while the
    scale measurement expects word boxes as tight as Tesseract's. Rows or columns that are almost all ink are lines
    crossing the padded box (dimension or wall lines), not text, and are ignored."""
    x,y=max(0,x),max(0,y)
    crop=gray[y:y+h,x:x+w]
    if crop.size==0:
        return x,y,w,h
    level,_=cv2.threshold(crop,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    ink=crop<min(level,170)
    ink[ink.mean(1)>.8,:]=False
    ink[:,ink.mean(0)>.8]=False
    ys,xs=np.nonzero(ink)
    if len(xs)<4:
        return x,y,w,h
    return x+int(xs.min()),y+int(ys.min()),int(xs.max()-xs.min()+1),int(ys.max()-ys.min()+1)


def rapid_words(gray):
    """Words from RapidOCR on overlapping tiles at full resolution; tall boxes are re-read turned 90 degrees."""
    engine=rapid_engine()
    h,w=gray.shape
    tap=detector_tap(engine)
    TEXT_MAP[0]=np.zeros((h,w),np.float32) if tap is not None else None
    size,overlap=1800,240
    found=[]
    ys=list(range(0,max(1,h-overlap),size-overlap)) or [0]
    xs=list(range(0,max(1,w-overlap),size-overlap)) or [0]
    for y0 in ys:
        for x0 in xs:
            tile=gray[y0:y0+size,x0:x0+size]
            if tile.size==0 or tile.min()>200:
                continue
            result=engine(cv2.cvtColor(tile,cv2.COLOR_GRAY2BGR),use_det=True,use_cls=True,use_rec=True,text_score=0.)
            if tap is not None:
                pred=np.asarray(tap.last[0] if isinstance(tap.last,(list,tuple)) else tap.last)
                if pred.ndim==4:
                    th,tw=tile.shape
                    part=cv2.resize(pred[0,0].astype(np.float32),(tw,th),interpolation=cv2.INTER_LINEAR)
                    np.maximum(TEXT_MAP[0][y0:y0+th,x0:x0+tw],part,out=TEXT_MAP[0][y0:y0+th,x0:x0+tw])
                tap.last=None
            if getattr(result,'boxes',None) is None or getattr(result,'txts',None) is None:
                continue
            for box,text,score in zip(result.boxes,result.txts,result.scores):
                box=np.asarray(box,float)
                bx0,by0=box.min(0); bx1,by1=box.max(0)
                bw,bh=bx1-bx0,by1-by0
                if score<.5:
                    continue   # the recogniser is unsure: no word (as before; text_score 0 keeps the box for the map tap)
                th,tw=tile.shape
                # A box touching an inner tile edge is cut off there; the neighbouring tile, which overlaps by more
                # than a text height, holds the whole word.
                if ((y0>0 and by0<=2) or (x0>0 and bx0<=2) or (y0+th<h and by1>=th-3) or
                        (x0+tw<w and bx1>=tw-3)):
                    continue
                gx,gy=int(round(bx0))+x0,int(round(by0))+y0
                if bh>1.3*bw and bh>12:
                    pad=3
                    crop=gray[max(0,gy-pad):gy+int(bh)+pad,max(0,gx-pad):gx+int(bw)+pad]
                    best=(0.,'')
                    for code in (cv2.ROTATE_90_CLOCKWISE,cv2.ROTATE_90_COUNTERCLOCKWISE):
                        turned=cv2.cvtColor(cv2.rotate(crop,code),cv2.COLOR_GRAY2BGR)
                        read=engine(turned,use_det=False,use_cls=False,use_rec=True)
                        if read.txts and read.scores[0]>best[0]:
                            best=(float(read.scores[0]),read.txts[0])
                    score,text,vertical=best[0],best[1],True
                else:
                    vertical=False
                value=clean_label(str(text))
                if value and score>=.5:
                    found.append(Word(value,ink_box(gray,gx,gy,int(round(bw)),int(round(bh))),float(score)*100,
                                      vertical))
    return found


REREAD_MAX=40     # free text places read again per page, about 4 ms each


@lru_cache(maxsize=1)
def reread_stamp():
    """One hash over what decides a second reading: engine version, model files, reading parameters. None without RapidOCR."""
    import hashlib
    if not rapid_available():
        return None
    models={name:sha256_file(RAPID_MODEL_DIR/name) for name in sorted(RAPID_MODELS)}
    facts=[RAPID_PACKAGE,models,{'cls':False,'det':False,'map':DETECTOR_VETO,'min':[8,6],'tall':1.3,'pad':[4,3],
                                 'max':REREAD_MAX,'score':.5,'version':1}]
    return hashlib.sha256(json.dumps(facts,sort_keys=True).encode()).hexdigest()[:16]


def reread_places(gray,taken):
    """Raw second reads of the places where the detector map saw text and no box of `taken` lies: recogniser alone, angle
    classifier off (on small labels it turns some upside down). Only learning uses it. None without a detector map."""
    prob=TEXT_MAP[0]
    if prob is None or prob.shape!=gray.shape:
        return None
    count,labels,stats,_=cv2.connectedComponentsWithStats((prob>=DETECTOR_VETO).astype(np.uint8))
    places=[]
    for i in range(1,count):
        x,y,w,h=(int(v) for v in stats[i][:4])
        if w<8 or h<6 or h>1.3*w or any(x<a+c and a<x+w and y<b+d and b<y+h for a,b,c,d in taken):
            continue
        part=prob[y:y+h,x:x+w]
        places.append((-round(float(part[labels[y:y+h,x:x+w]==i].max()),4),y,x,w,h))
    items=[]
    for _,y,x,w,h in sorted(places)[:REREAD_MAX]:
        pad=max(4,min(w,h)//3)
        crop=gray[max(0,y-pad):y+h+pad,max(0,x-pad):x+w+pad]
        read=rapid_engine()(cv2.cvtColor(crop,cv2.COLOR_GRAY2BGR),use_det=False,use_cls=False,use_rec=True,text_score=0.)
        text=clean_label(str(read.txts[0])) if read.txts and read.scores else ''
        if text and read.scores[0]>=.5 and len(re.findall('[가-힣A-Za-z0-9]',text))>=2:
            items.append({'t':text,'conf':round(float(read.scores[0])*100,2),'box':[int(v) for v in ink_box(gray,x,y,w,h)]})
    return items


# Words that are real labels although they hold no digit and no Hangul (stairs, lifts, shafts, rooms).
LATIN_LABELS = {'UP','DN','EV','PS','DS','AD','WC','PD','EPS','TPS','EL','FL','GL','CH','SL'}
OCR_STATS={}   # per page: words removed by the detector veto and the script filter
TEXT_MAP=[None]   # per page: the detector's text probability map (page pixels), taken from RapidOCR's own pass
DETECTOR_VETO=.3  # a Tesseract fallback word is kept when the text probability somewhere in its box reaches this
LEARN=[None]      # learning session of this conversion (scripts/learn.py); None when learning is off


class _MapTap:
    """Wraps the onnxruntime session of RapidOCR's text detector and keeps its last output (the probability map), so
    the map RapidOCR computes anyway is reused instead of running the detector a second time."""
    def __init__(self,inner):
        self.inner,self.last=inner,None

    def __call__(self,*args,**kwargs):
        self.last=self.inner(*args,**kwargs)
        return self.last

    def __getattr__(self,name):
        return getattr(self.inner,name)


def detector_tap(engine):
    """The tap on RapidOCR's detector (rapidocr 3.10.1 internals); None when they are not as expected."""
    try:
        det=engine._load_det_model()
        if not isinstance(det.session,_MapTap):
            det.session=_MapTap(det.session)
        return det.session
    except Exception:
        return None


def text_likely(box):
    """True when the detector's probability map reaches DETECTOR_VETO somewhere inside the box."""
    prob=TEXT_MAP[0]
    x,y,w,h=box
    if prob is None or w<=0 or h<=0:
        return True
    part=prob[max(0,y):y+h,max(0,x):x+w]
    return bool(part.size) and float(part.max())>=DETECTOR_VETO


def text_probability(box):
    """Highest detector text probability inside the box (the value text_likely compares); None without a map."""
    prob=TEXT_MAP[0]
    x,y,w,h=box
    if prob is None or w<=0 or h<=0:
        return None
    part=prob[max(0,y):y+h,max(0,x):x+w]
    return float(part.max()) if part.size else 0.


def junk_script(value):
    """OCR read from hatching or line work: no digit, no Hangul, not a known label, and either shorter than four
    letters or not written in capitals (English drawing labels are written in capitals: STUDIO, OFFICE)."""
    if re.search('[0-9가-힣]',value) or value.upper() in LATIN_LABELS:
        return False
    letters=re.sub('[^A-Za-z]','',value)
    return len(letters)<4 or letters!=letters.upper()


# Room names for one-syllable OCR corrections: headwords of the Standard Korean Language Dictionary (국립국어원
# 표준국어대사전) and terms of the Building Act Enforcement Decree (건축법 시행령 제2조 제14호, 제46조). General
# vocabulary only; sources and definitions are listed in docs/ROOM_NAMES.md.
ROOM_NAMES = ('안방','주방','부엌','현관','욕실','화장실','다용도실','세탁실','식당','침실','거실','발코니','창고','서재',
              '보일러실','다락','베란다','계단실','복도','로비','주차장','대피공간')


def room_name(value):
    """A Hangul word one syllable away from exactly one room name of the same length becomes that name
    (연관 -> 현관); a trailing room number is kept (방-1, 침실2). Only a whole text item that is one short word is
    corrected: anything with a space or other characters stays as read (see standalone_words for Tesseract words)."""
    m=re.fullmatch(r'([가-힣](?:[-–]?[가-힣]){1,4})([-–]?[0-9]{1,2})?',value)
    if not m:
        return value
    stem=re.sub('[-–]','',m.group(1))
    if stem in ROOM_NAMES:
        return value
    near=[name for name in ROOM_NAMES if len(name)==len(stem) and sum(a!=b for a,b in zip(name,stem))==1]
    return near[0]+(m.group(2) or '') if len(near)==1 else value


def standalone_words(words):
    """Indexes of words with no other word on the same text line within one text height (Tesseract returns single
    words, so '현장' out of '현장 확인 후 시공' has neighbours and is not a standalone room name)."""
    alone=set()
    for i,word in enumerate(words):
        x,y,w,h=word.box
        m=min(w,h) if word.vertical else h
        near=False
        for j,other in enumerate(words):
            if i==j or other.vertical!=word.vertical:
                continue
            a,b,c,d=other.box
            if word.vertical:
                same=min(x+w,a+c)-max(x,a)>0 and b-m<=y+h and b+d+m>=y
            else:
                same=min(y+h,b+d)-max(y,b)>0 and a-m<=x+w and a+c+m>=x
            if same:
                near=True; break
        if not near:
            alone.add(i)
    return alone


def read_labels(gray,job,lang,tessdata,engine='tesseract'):
    """engine: 'tesseract', 'rapid', or 'both' (RapidOCR first; Tesseract words are added only where RapidOCR found
    nothing, because the detector misses some small figures that Tesseract reads)."""
    OCR_STATS.clear()
    if engine=='tesseract':
        words=read_labels_tesseract(gray,job,lang,tessdata)
        OCR_STATS['script_dropped']=sum(junk_script(word.value) for word in words)
        kept=[word for word in words if not junk_script(word.value)]
        if LEARN[0] is not None:
            LEARN[0].ocr(kept,['tesseract']*len(kept),[(w,'tesseract','script') for w in words if junk_script(w.value)],
                         text_probability)
        return kept
    unique=[]
    for word in sorted(rapid_words(gray),key=lambda item:item.confidence,reverse=True):
        x,y,w,h=word.box
        if any(word.vertical==other.vertical and abs(x+w/2-(a+c/2))<min(w,c)*.35 and
               abs(y+h/2-(b+d/2))<min(h,d)*.35 for other in unique for a,b,c,d in [other.box]):
            continue
        unique.append(word)
    if engine=='both':
        rapid=list(unique)
        def free(box):
            x,y,w,h=box
            cx,cy=x+w/2,y+h/2
            return not any(a-2<=cx<=a+c+2 and b-2<=cy<=b+d+2 or x<=a+c/2<=x+w and y<=b+d/2<=y+h
                           for a,b,c,d in (o.box for o in rapid))
        extra=[word for word in read_labels_tesseract(gray,job,lang,tessdata) if free(word.box)]
        if TEXT_MAP[0] is not None:
            # Tesseract reads digits and letters out of tile hatching; the text detector RapidOCR ran on the same
            # tiles sees no text there. Words where its probability map stays below DETECTOR_VETO are dropped.
            keep=[word for word in extra if text_likely(word.box)]
            OCR_STATS['detector_vetoed']=len(extra)-len(keep)
            if LEARN[0] is not None:
                vetoed=[(w,'tesseract','veto') for w in extra if not text_likely(w.box)]
            extra=keep
        else:
            OCR_STATS['detector_vetoed']=None
        unique+=extra
    if LEARN[0] is not None:
        engines=['tesseract' if engine=='both' and i>=len(rapid) else 'rapid' for i in range(len(unique))]
        dropped=(vetoed if engine=='both' and TEXT_MAP[0] is not None else [])+[
            (w,e,'script') for w,e in zip(unique,engines) if junk_script(w.value)]
        engines=[e for w,e in zip(unique,engines) if not junk_script(w.value)]
    before=len(unique)
    unique=[word for word in unique if not junk_script(word.value)]
    OCR_STATS['script_dropped']=before-len(unique)
    alone=standalone_words(unique)
    snapped=[Word(room_name(word.value) if i in alone else word.value,word.box,word.confidence,word.vertical)
             for i,word in enumerate(unique)]
    OCR_STATS['room_names_corrected']=sum(a.value!=b.value for a,b in zip(unique,snapped))
    if LEARN[0] is not None:
        LEARN[0].ocr(snapped,engines,dropped,text_probability)
    return snapped


def read_labels_tesseract(gray,job,lang,tessdata):
    ink=cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,31,9)
    h,w=ink.shape
    hor=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,max(35,int(w*.023))),np.uint8))
    ver=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((max(35,int(h*.023)),1),np.uint8))
    cleaned=gray.copy()
    cleaned[(hor|ver)>0]=255
    found=[]
    for variant,image in [('gray',gray),('clean',cleaned)]:
        found.extend(ocr_once(image,job,lang,tessdata,variant))
        rotated=cv2.rotate(image,cv2.ROTATE_90_COUNTERCLOCKWISE)
        found.extend(ocr_once(rotated,job,lang,tessdata,variant,-90))
        clockwise=cv2.rotate(image,cv2.ROTATE_90_CLOCKWISE)
        found.extend(ocr_once(clockwise,job,lang,tessdata,variant,90))
    found.extend(boxed_labels(gray,ink,job,lang,tessdata,'native'))
    scale=1.22
    larger=cv2.resize(gray,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC)
    large_ink=cv2.adaptiveThreshold(larger,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,31,9)
    for word in boxed_labels(larger,large_ink,job,lang,tessdata,'expanded'):
        found.append(Word(word.value,tuple(round(v/scale) for v in word.box),word.confidence))
    unique=[]
    for word in sorted(found,key=lambda item:item.confidence,reverse=True):
        x,y,w,h=word.box
        if any(word.vertical==other.vertical and abs(x+w/2-(a+c/2))<min(w,c)*.35 and
               abs(y+h/2-(b+d/2))<min(h,d)*.35 for other in unique for a,b,c,d in [other.box]):
            continue
        unique.append(word)
    return unique


def boxed_labels(gray,ink,job,lang,tessdata,variant):
    width=gray.shape[1]
    minimum=max(15,round(width*.008))
    maximum=max(70,round(width*.058))
    boxes=[]
    contours=cv2.findContours(ink,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]
    for contour in contours:
        x,y,w,h=cv2.boundingRect(contour)
        if not (minimum<=w<=maximum and minimum*.48<=h<=minimum*2.6 and 1.12<=w/h<=5.):
            continue
        if cv2.contourArea(contour)<w*h*.70:
            continue
        polygon=cv2.approxPolyDP(contour, .055*cv2.arcLength(contour,True),True)
        if len(polygon)!=4:
            continue
        if any(abs(x-a)<=6 and abs(y-b)<=6 and abs(w-c)<=10 and abs(h-d)<=8 for a,b,c,d in boxes):
            continue
        boxes.append((x,y,w,h))
    if not boxes:
        return []
    boxes=sorted(boxes,key=lambda b:(b[1],b[0]))[:180]
    row_height=92
    atlas=np.full((row_height*len(boxes),340),255,np.uint8)
    for i,(x,y,w,h) in enumerate(boxes):
        margin=max(2,round(h*.12))
        crop=gray[y+margin:y+h-margin,x+margin:x+w-margin]
        if not crop.size:
            continue
        zoom=min(50/crop.shape[0],300/crop.shape[1])
        scaled=cv2.resize(crop,None,fx=zoom,fy=zoom,interpolation=cv2.INTER_CUBIC)
        scaled=cv2.threshold(scaled,0,255,cv2.THRESH_BINARY|cv2.THRESH_OTSU)[1]
        atlas[i*row_height+14:i*row_height+14+scaled.shape[0],16:16+scaled.shape[1]]=scaled
    found=ocr_once(atlas,job,lang,tessdata,f'boxed-{variant}',psm=6)
    groups={}
    for word in found:
        i=(word.box[1]+word.box[3]//2)//row_height
        if i<len(boxes):
            groups.setdefault(i,[]).append(word)
    result=[]
    for i,words in sorted(groups.items()):
        ordered=sorted(words,key=lambda word:word.box[0])
        label=''.join(word.value for word in ordered)
        if re.fullmatch(r'[가-힣]+(?:[-–]?[0-9]+)?',label) and len(label)>=2:
            result.append(Word(label,boxes[i],sum(word.confidence for word in ordered)/len(ordered)))
    return result


def number(value):
    clean=re.sub(r'[,\s]', '', value)
    return int(clean) if re.fullmatch(r'[1-9]\d{2,4}',clean) and int(clean)>=500 else None


def axis_calibration(gray,words,vertical,paper_factor):
    work=gray.T if vertical else gray
    ink=cv2.threshold(work,170,255,cv2.THRESH_BINARY_INV)[1]
    crossing=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((13,1),np.uint8))
    candidates=[]
    for word in words:
        value=number(word.value)
        if value is None or word.vertical!=vertical:
            continue
        x,y,w,h=word.box
        if vertical:
            x,y,w,h=y,x,h,w
        cx=x+w/2
        radius=int(min(work.shape[1]*.48,value/max(paper_factor,1)*.92+w))
        for row in range(max(6,y-h),min(work.shape[0]-6,y+h*2+5)):
            if y<=row<y+h:
                continue
            lo=max(0,int(cx-radius))
            hi=min(work.shape[1],int(cx+radius))
            ticks=np.flatnonzero(np.count_nonzero(crossing[row-6:row+7,lo:hi],axis=0)>=6)+lo
            if len(ticks)<2:
                continue
            groups=np.split(ticks,np.flatnonzero(np.diff(ticks)>2)+1)
            edges=np.array([np.median(g) for g in groups])
            left=edges[edges<cx-w*.45][-4:]
            right=edges[edges>cx+w*.45][:4]
            for a in left:
                for b in right:
                    gap=b-a
                    ratio=value/gap
                    if gap<max(18,w*1.10) or abs((a+b)/2-cx)>max(8,gap*.09):
                        continue
                    if not paper_factor*.45<=ratio<=paper_factor*3.2:
                        continue
                    support=np.count_nonzero(ink[row,int(a):int(b)])/max(1,int(b-a))
                    if support<.51:
                        continue
                    weight=support*(1+min(gap,450)/140)*word.confidence/100
                    candidates.append((ratio,weight,word.value,round(gap,1),word.box))
    if not candidates:
        return None,[]
    groups={}
    for candidate in candidates:
        groups.setdefault(candidate[4],[]).append(candidate)
    def support(mid):
        return sum(max((v[1] for v in group if abs(math.log(v[0]/mid))<.05),default=0.)
                   for group in groups.values())
    peak=max(candidates,key=lambda item:support(item[0]))
    accepted={}
    for candidate in candidates:
        ratio,weight,_,_,box=candidate
        if abs(math.log(ratio/peak[0]))<.05 and (box not in accepted or weight>accepted[box][1]):
            accepted[box]=candidate
    if len(accepted)<2:
        return None,list(accepted.values())
    ratios=np.array(list(accepted.values()),dtype=object)[:,0].astype(float)
    return float(np.median(ratios)),list(accepted.values())


def skeleton_paths(mask):
    points={tuple(p) for p in np.argwhere(mask)}
    if not points:
        return
    shifts=((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1))
    def adjacent(a):
        y,x=a
        for dy,dx in shifts:
            q=(y+dy,x+dx)
            if q in points and (not (dy and dx) or ((y+dy,x) not in points and (y,x+dx) not in points)):
                yield q
    graph={p:tuple(adjacent(p)) for p in points}
    visited=set()
    for start in sorted(points,key=lambda p:(len(graph[p])==2,p)):
        for first in graph[start]:
            edge=tuple(sorted((start,first)))
            if edge in visited:
                continue
            chain=[start,first]
            visited.add(edge)
            prev,cur=start,first
            while len(graph[cur])==2 and cur!=start:
                nxt=next(p for p in graph[cur] if p!=prev)
                edge=tuple(sorted((cur,nxt)))
                if edge in visited:
                    break
                visited.add(edge)
                chain.append(nxt)
                prev,cur=cur,nxt
            if len(chain)>2:
                yield np.array(chain,dtype=np.float32)[:,::-1].copy()


def extracted_polylines(gray,words,dpi):
    floor=min(gray.shape)
    window=max(21,int(dpi*.17)|1)
    ink=cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,window,11)
    threshold=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)[0]
    strong=cv2.threshold(gray,min(180,max(100,threshold+16)),255,cv2.THRESH_BINARY_INV)[1]
    short=max(3,round(dpi/82))
    hor=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((1,short),np.uint8))
    ver=cv2.morphologyEx(ink,cv2.MORPH_CLOSE,np.ones((short,1),np.uint8))
    span=max(9,round(dpi*.057))
    continuous=(cv2.morphologyEx(hor,cv2.MORPH_OPEN,np.ones((1,span),np.uint8)) |
                cv2.morphologyEx(ver,cv2.MORPH_OPEN,np.ones((span,1),np.uint8)))
    for word in words:
        if word.confidence>=60 and (number(word.value) is not None or
                                  len(re.findall('[가-힣]',word.value))>=2):
            x,y,w,h=word.box
            strong[max(0,y-1):y+h+1,max(0,x-1):x+w+1]=0
    skeleton=skeletonize((continuous|strong)>0)
    for chain in skeleton_paths(skeleton):
        length=float(cv2.arcLength(chain,False))
        if length<max(5,dpi*.023):
            continue
        points=cv2.approxPolyDP(chain,max(.70,dpi/385),False).reshape(-1,2)
        if len(points)<2:
            continue
        diff=points[-1]-points[0]
        distance=float(np.linalg.norm(diff))
        if distance<max(3,dpi*.015) and len(points)<5:
            continue
        if len(points)==2 and distance>=max(8,dpi*.045):
            if abs(diff[1])<=1.45:
                points[:,1]=np.mean(points[:,1])
            elif abs(diff[0])<=1.45:
                points[:,0]=np.mean(points[:,0])
        if length>floor*.72 and len(points)<=3:
            # The outer paper border remains visibly separate from plan geometry.
            layer='TITLE_FRAME'
        else:
            layer='SCAN_LINE' if len(points)==2 else 'SCAN_CURVE'
        yield points,layer



def mark_parallel_edges(paths,sx,sy):
    """Flag plausible wall edge pairs by span and metric separation."""
    paired=set()
    for axis,factors in [(0,(sx,sy)),(1,(sy,sx))]:
        long_scale,cross_scale=factors
        rows=[]
        for i,(points,layer) in enumerate(paths):
            if layer!='SCAN_LINE':
                continue
            a,b=points
            if a[1-axis]!=b[1-axis]:
                continue
            lo,hi=sorted([float(a[axis]),float(b[axis])])
            if (hi-lo)*long_scale>=420:
                rows.append((float(a[1-axis]),lo,hi,i))
        rows.sort()
        for j,(cross,lo,hi,i) in enumerate(rows):
            for k in range(j+1,len(rows)):
                other,left,right,idx=rows[k]
                gap=(other-cross)*cross_scale
                if gap>330:
                    break
                overlap=min(hi,right)-max(lo,left)
                if gap>=65 and overlap>=.66*min(hi-lo,right-left):
                    paired.update((i,idx))
    return paired


def raster_page(msp,gray,dpi,args,x_offset,job):
    gray,angle=deskew(gray)
    progress(args._pct(.15),'ocr',*args._page)
    words=[] if args.no_ocr else read_labels(gray,job,args.lang,args.tessdata,args.ocr_engine_resolved)
    fallback=25.4/dpi*(args.paper_scale or 100)
    if args.mm_per_pixel:
        sx=sy=args.mm_per_pixel
        mode='user-mm-per-pixel'
        x_samples=y_samples=[]
    else:
        sx,x_samples=axis_calibration(gray,words,False,fallback)
        sy,y_samples=axis_calibration(gray,words,True,fallback)
        mode='OCR consensus' if sx or sy else 'nominal paper scale; model scale unverified'
        if not (sx or sy):
            if args.paper_scale:
                mode='user paper scale (OCR found no scale)'
            elif not args.allow_unverified_scale:
                # Never fall back silently to an assumed 1:100 sheet: the drawing would come out at a wrong size.
                raise ScaleUnverified(
                    'the scale could not be measured: OCR did not read two dimensions that match their dimension '
                    'lines' + (' (OCR is off: --no-ocr)' if args.no_ocr else '') + '. Nothing was written. '
                    'Run again with the drawing scale, e.g. --paper-scale 100 for a 1:100 sheet, or with '
                    f'--mm-per-pixel <mm per pixel at {dpi} dpi>; or add --allow-unverified-scale to write the '
                    'drawing at an assumed 1:100 sheet scale and fix it in CAD (AutoCAD: PDF2DWGSCALE, '
                    'two points and their real length).')
        sx,sy=sx or sy or fallback,sy or sx or fallback
    heights=gray.shape[0]
    progress(args._pct(.65),'lines',*args._page)
    paths=list(extracted_polylines(gray,words,dpi))
    paired=mark_parallel_edges(paths,sx,sy)
    for i,(points,layer) in enumerate(paths):
        if i in paired:
            layer='POSSIBLE_WALL_EDGE'
        coords=[(x_offset+float(x)*sx,(heights-float(y))*sy) for x,y in points]
        if len(coords)==2:
            msp.add_line(*coords,dxfattribs={'layer':layer})
        else:
            msp.add_lwpolyline(coords,format='xy',dxfattribs={'layer':layer})
    ocr_words=len(words)
    learning=LEARN[0]
    if learning is not None:
        # Learned rules act on the texts only, after the scale and the line work were taken from the raw OCR words.
        words=learning.raster(words,gray.shape,dpi,sx,sy,x_offset,None if args.no_ocr else args.ocr_engine_resolved)
        import time
        started=time.perf_counter()
        second=[] if args.no_ocr or args.ocr_engine_resolved=='tesseract' else learning.reread(
            lambda taken:reread_places(gray,taken),reread_stamp())
        learning.reread_seconds+=time.perf_counter()-started
    kept=[]
    # what a learned second reading adds comes last: it never replaces a word of the page pass
    for word in sorted(words,key=lambda item:item.confidence,reverse=True)+(second if learning is not None else []):
        x,y,w,h=word.box
        label=word.value
        if not re.search('[가-힣a-zA-Z0-9]',label) or len(label)<2 or word.confidence<40:
            if learning is not None:
                learning.dropped(word,'conf' if re.search('[가-힣a-zA-Z0-9]',label) and len(label)>=2 else 'chars')
            continue
        if any(abs(x+w/2-(a+c/2))<max(8,min(w,c)*.42) and abs(y+h/2-(b+d/2))<
               max(8,min(h,d)*.42) for a,b,c,d in kept):
            if learning is not None:
                learning.dropped(word,'dedupe')
            continue
        kept.append(word.box)
        num=number(label)
        normalized=re.sub(r'(?<=[가-힣])[-–](?=[가-힣0-9])','',label)
        height=max(25,(w*sx if word.vertical else h*sy)*.84)
        insert=(x_offset+(x+w/2)*sx,(heights-y-h/2)*sy)
        msp.add_text(str(num) if num else normalized,dxfattribs={'layer':'DIM_TEXT' if num else 'TEXT',
                     'style':'PDF_OCR','height':height,
                     'rotation':90 if word.vertical else 0}).set_placement(
                     insert,align=TextEntityAlignment.MIDDLE_CENTER)
        if learning is not None:
            learning.emitted(word,str(num) if num else normalized,'DIM_TEXT' if num else 'TEXT',insert,height)
    info={'deskew_degrees':angle,'mm_per_pixel_xy':[sx,sy],'scale_source':mode,
                           'scale_observations_x':x_samples,'scale_observations_y':y_samples,
                           'ocr_words':ocr_words,'ocr_filtered':dict(OCR_STATS),'ocr_engine':None if args.no_ocr else args.ocr_engine_resolved,'emitted_text':len(kept),'possible_wall_edges':len(paired),
                           'processing_dpi':dpi,'scale_verified':mode!='nominal paper scale; model scale unverified'}
    if learning is not None:
        info['learning']=learning.page_report()
    return gray.shape[1]*sx,info



def choose_dpi(args, source_ppi):
    """Processing dpi for a PDF scan page and where it came from. --dpi always wins."""
    # Choosing 372 dpi for sources of 187 ppi or more was measured and rejected: line F1 rose slightly but room
    # names fell (bench, win-1224/BENCH.md), so the processing dpi stays 248 unless --dpi is given.
    if args.dpi:
        return args.dpi, 'user --dpi'
    return DEFAULT_DPI, 'default'


def resolution_check(page_no, source_ppi, warnings):
    if source_ppi and min(source_ppi) < LOW_PPI:
        text = (f'page {page_no}: the scanned image is only about {min(source_ppi):.0f} ppi. Lines and '
                f'Korean text come out better from a scan of 300 ppi or more; rescan the paper if you can.')
        print('pdf2dwg: warning: '+text, file=sys.stderr)
        warnings.append(text)


def environment_facts(tessdata, langs, engines):
    """What produced this output: needed to compare results between computers."""
    import hashlib
    import platform
    from importlib import metadata
    packages = {}
    for name in ('ezdxf', 'numpy', 'opencv-python', 'pypdfium2', 'scikit-image', 'scipy', 'pillow', 'pymupdf'):
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    try:
        import pypdfium2
        pdfium = str(pypdfium2.PDFIUM_INFO)
    except (ImportError, AttributeError):
        pdfium = None
    version = tesseract_version_line(TESSERACT) if TESSERACT else None
    models = {}
    for lang in langs:
        model = Path(tessdata)/f'{lang}.traineddata' if tessdata else None
        models[lang] = hashlib.sha256(model.read_bytes()).hexdigest() if model and model.is_file() else None
    return {'os': platform.platform(), 'machine': platform.machine(), 'python': platform.python_version(),
            'packages': packages, 'pdfium': pdfium,
            'tesseract': {'path': TESSERACT, 'version': version},
            'tessdata_dir': str(tessdata) if tessdata else None, 'traineddata_sha256': models,
            'dwg_writers_available': [e[0] for e in engines],
            'converter_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def positive_float(value):
    n=float(value)
    if n<=0 or not math.isfinite(n):
        raise argparse.ArgumentTypeError('must be a positive finite number')
    return n


def work_parent(out_dir):
    """Folder for intermediate files. External CAD/OCR programs on Windows may mishandle non-ASCII paths,
    so there an ASCII-only location is preferred when the output folder is not ASCII-only."""
    if os.name!='nt' or str(out_dir).isascii():
        return out_dir
    for candidate in (CACHE_ROOT/'work', Path(tempfile.gettempdir())):
        if str(candidate).isascii():
            candidate.mkdir(parents=True,exist_ok=True)
            return candidate
    return out_dir


def publish(product, dest):
    """Place a finished file without ever overwriting an existing one."""
    try:
        os.link(product,dest)
    except OSError:
        with product.open('rb') as source, dest.open('xb') as target:
            shutil.copyfileobj(source,target)


def main():
    global TESSERACT
    if any(a.split('=')[0] in LEARN_COMMANDS for a in sys.argv[1:]):
        return learn_main(sys.argv[1:])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.epilog = ('First-time setup: run this script with --setup and nothing else '
                     '(--setup --with-pymupdf also installs the optional AGPL-3.0 PyMuPDF back end). '
                     '--check lists missing tools. Exit codes: 0 ok, 1 conversion error, 2 usage or missing tool, '
                     f'3 runtime not set up, {EXIT_SCALE_UNVERIFIED} scale not measured (see --allow-unverified-scale).')
    parser.add_argument('pdf',type=Path,help='PDF, or a PNG/JPG/TIFF/BMP image of a plan')
    parser.add_argument('--out-dir',type=Path,default=Path.cwd())
    parser.add_argument('--stem',help='Output base name, default is the input stem')
    parser.add_argument('--template',help='DXF/DWG settings and explicitly marked paper frames, '
                        'or "korean-autocad" for the built-in Korean AutoCAD text style (off unless given)')
    parser.add_argument('--korean-font',default=KOREAN_AUTOCAD_FONT,help='SHX font for --template korean-autocad')
    parser.add_argument('--korean-bigfont',default=KOREAN_AUTOCAD_BIGFONT,help='Big font for --template korean-autocad')
    parser.add_argument('--page',type=int,help='One-based page number, default is all pages')
    parser.add_argument('--mode',choices=['auto','raster','vector'],default='auto')
    parser.add_argument('--pdf-backend',choices=['pdfium','pymupdf'],default='pdfium',
                        help='Library used to read PDFs: pypdfium2/PDFium (default, BSD-3-Clause/Apache-2.0) or the '
                        'optional PyMuPDF (AGPL-3.0, installed only by --setup --with-pymupdf)')
    parser.add_argument('--paper-scale',type=positive_float,default=None,
                        help='Model-to-paper ratio, e.g. 100 for 1:100. Without it the scale is measured from the '
                             'dimensions; when that fails, vector PDFs keep their paper size (with a warning).')
    parser.add_argument('--no-auto-scale',action='store_true',
                        help='vector PDFs: do not measure the scale from the dimension numbers; keep the paper size')
    parser.add_argument('--no-upright',action='store_true',
                        help='vector PDFs: do not turn a drawing whose text runs sideways or upside down')
    parser.add_argument('--no-join-text',action='store_true',
                        help='vector PDFs: keep every piece of text of the PDF as its own TEXT')
    parser.add_argument('--mm-per-pixel',type=positive_float,help='Measured raster calibration at --dpi')
    parser.add_argument('--dpi',choices=[124,186,248,300,372],type=int,default=None,
                        help='PDF scan processing resolution (default 248). Images keep their own pixels; their DPI tag '
                        'is used, else this value. The resolution of the scan inside the PDF is measured and reported.')
    parser.add_argument('--allow-unverified-scale',action='store_true',
                        help='When OCR cannot measure the scale and no --paper-scale/--mm-per-pixel is given, still '
                        f'write the drawing at an assumed 1:100 sheet scale (exit code {EXIT_SCALE_UNVERIFIED}) instead of stopping')
    parser.add_argument('--text-font',default=TEXT_FONT,help='Font file of the PDF_OCR text style (default malgun.ttf)')
    parser.add_argument('--no-auto-template',action='store_true',
                        help='Do not turn on --template korean-autocad automatically when AutoCAD writes the DWG')
    parser.add_argument('--lang',default='kor+eng')
    parser.add_argument('--tessdata',type=Path)
    parser.add_argument('--no-ocr',action='store_true')
    parser.add_argument('--layers',choices=['auto','single'],default='auto',
                        help='vector PDFs: auto = one layer per PDF layer, or per colour when the PDF has none; '
                             'single = everything on PDF_VECTOR (as in v1.0.0)')
    parser.add_argument('--ocr-engine',choices=['auto','both','rapid','tesseract'],default='auto',
                        help='OCR for scans: rapid (RapidOCR, PaddleOCR Korean model, no separate program), '
                             'tesseract, both (RapidOCR, plus Tesseract words where RapidOCR found none), or auto '
                             '(both when both are installed, else whichever is)')
    parser.add_argument('--dwg-engine',choices=['auto','autocad','oda','libredwg','none'],default='auto',
                        help='auto tries AutoCAD, then ODA File Converter, then LibreDWG, else writes DXF only')
    parser.add_argument('--learn-store',type=Path,default=None,
                        help=f'Learning on: apply what was learned and record this conversion in this folder (default '
                             f'off; env {LEARN_ENV}). Learning itself happens only with --teach or --self-check')
    parser.add_argument('--learn-readonly',action='store_true',
                        help='With a learning store: apply the learned state but record nothing and write nothing')
    args=parser.parse_args()
    if args.tessdata is None and TESSDATA_DIR.is_dir():
        args.tessdata=TESSDATA_DIR
    try:
        args.pdf=args.pdf.resolve(strict=True)
    except OSError:
        parser.error(f'input not found: {args.pdf}')
    if args.pdf.suffix.lower() not in ('.pdf',)+IMAGE_SUFFIXES:
        parser.error('input must be a PDF or a PNG/JPG/TIFF/BMP image')
    args.out_dir=args.out_dir.resolve()
    builtin_template=args.template=='korean-autocad'
    if args.template and not builtin_template:
        args.template=Path(args.template).resolve()
        if not args.template.is_file():
            parser.error(f'template not found: {args.template}')
        if args.template.suffix.lower() not in ('.dwg','.dxf'):
            parser.error('template must be a DXF, a DWG or "korean-autocad"')
    if args.tessdata:
        args.tessdata=args.tessdata.resolve(strict=True)
    if args.pdf_backend=='pymupdf' and args.pdf.suffix.lower()=='.pdf':
        import importlib.util
        if importlib.util.find_spec('pymupdf') is None:
            parser.error('--pdf-backend pymupdf needs the optional PyMuPDF package (AGPL-3.0), which is not '
                         f'installed. Install it with: python "{Path(__file__).resolve()}" --setup --with-pymupdf '
                         '-- or use the default --pdf-backend pdfium')
    stem=args.stem or args.pdf.stem
    if Path(stem).name!=stem or stem in ('.','..'):
        parser.error('stem must be a file name')
    args.out_dir.mkdir(parents=True,exist_ok=True)
    output=[args.out_dir/f'{stem}.{ext}' for ext in ('dxf','dwg','json')]
    if any(p.exists() for p in output):
        parser.error('output already exists; choose a new --stem or --out-dir')
    try:
        engines=dwg_engines(args.dwg_engine)
    except ToolMissing as exc:
        parser.error(str(exc))
    TESSERACT=find_tesseract()
    tesseract_ready=bool(TESSERACT) and (not args.tessdata or all(
        (args.tessdata/f'{lang}.traineddata').is_file() for lang in args.lang.split('+')))
    if args.ocr_engine in ('rapid','both') and not rapid_available():
        parser.error('RapidOCR is not installed in this runtime; run --setup, or choose --ocr-engine tesseract')
    if args.ocr_engine=='auto':
        args.ocr_engine_resolved=(('both' if tesseract_ready else 'rapid') if rapid_available() else 'tesseract')
    else:
        args.ocr_engine_resolved=args.ocr_engine
    if args.ocr_engine_resolved in ('tesseract','both') and args.mode!='vector' and not args.no_ocr and args.tessdata:
        missing=[lang for lang in args.lang.split('+') if not (args.tessdata/f'{lang}.traineddata').is_file()]
        if missing:
            parser.error(f'OCR model(s) {missing} not in {args.tessdata}; run --setup or pass --tessdata')
    if args.ocr_engine_resolved in ('tesseract','both') and not args.no_ocr and args.mode!='vector' and not TESSERACT:
        parser.error('Tesseract OCR not found. Install: '+install_hint('tesseract')+' -- or choose --no-ocr')
    doc=ezdxf.new('R2010',units=4)
    msp=doc.modelspace()
    for name,color in LAYERS.items():
        doc.layers.new(name,dxfattribs={'color':color})
    doc.styles.new('PDF_OCR',dxfattribs={'font':args.text_font})
    report={'source':str(args.pdf),'pages':[],'units':'mm','template':None,
            'pdf_backend':None if args.pdf.suffix.lower() in IMAGE_SUFFIXES else args.pdf_backend,
            'environment':environment_facts(args.tessdata,args.lang.split('+'),engines),'warnings':[]}
    auto_template=(not args.template and not args.no_auto_template and bool(engines) and engines[0][0]=='autocad')
    learn_dir=args.learn_store or (Path(os.environ[LEARN_ENV]) if os.environ.get(LEARN_ENV) else None)
    LEARN[0]=None
    learn=None
    if learn_dir:
        try:
            learn=learn_module()
        except ImportError as exc:
            # an install that copied only this file (older AutoCAD command set-ups): convert without learning
            warning=f'learning is off: its module learn.py is not installed next to pdf2dwg.py ({exc})'
            print(f'pdf2dwg: warning: {warning}', file=sys.stderr)
            report['warnings'].append(warning)
    if learn is not None:
        store,warning=learn.Store.open(learn_dir.expanduser().resolve())
        if warning:
            print(f'pdf2dwg: warning: {warning}', file=sys.stderr)
            report['warnings'].append(warning)
        else:
            options={k:str(getattr(args,k)) for k in ('mode','paper_scale','mm_per_pixel','dpi','lang','no_ocr','layers',
                                                       'pdf_backend','ocr_engine_resolved','page')}
            LEARN[0]=learn.Session(store,args.learn_readonly,ROOM_NAMES,Word,sha256_file(args.pdf),options,
                                   [args.page] if args.page else 'all')
    source=open_source(args.pdf,args.pdf_backend)
    source.want_runs=not (args.no_join_text and (args.no_auto_scale or args.paper_scale))
    try:
        with tempfile.TemporaryDirectory(prefix='.pdf2dwg-',dir=work_parent(args.out_dir)) as tmp:
            work=Path(tmp)
            if args.tessdata and os.name=='nt' and not str(args.tessdata).isascii() and str(work).isascii():
                args.tessdata=Path(shutil.copytree(args.tessdata,work/'tessdata'))
            if args.page is not None and not 1<=args.page<=len(source):
                parser.error('page is outside the PDF')
            if builtin_template or auto_template:
                report['template']=korean_autocad_template(doc,args.korean_font,args.korean_bigfont,auto_template)
            elif args.template:
                report['template']=apply_template(doc,args.template,work)
            indices=[args.page-1] if args.page is not None else range(len(source))
            x_offset=0.
            for n,i in enumerate(indices):
                args._page=(n+1,len(indices))
                args._pct=lambda f,n=n,total=len(indices): 5+85*(n+f)/total
                progress(args._pct(0),'page',*args._page)
                count=len(msp)
                folder=work/f'page-{i+1}'
                folder.mkdir()
                if isinstance(source,ImageSource):
                    mode,coverage='raster',1.
                    if LEARN[0] is not None:
                        LEARN[0].begin_page(i+1,mode)
                    dpi=source.dpi or args.dpi or DEFAULT_DPI
                    resolution_check(i+1,(source.dpi,source.dpi) if source.dpi else None,report['warnings'])
                    width,info=raster_page(msp,source.gray,dpi,args,x_offset,folder)
                    info['dpi_source']='image DPI tag' if source.dpi else ('user --dpi' if args.dpi else 'default')
                else:
                    page=source.page(i)
                    detected,paths,coverage=pdf_mode(page)
                    mode=detected if args.mode=='auto' else args.mode
                    if LEARN[0] is not None:
                        LEARN[0].begin_page(i+1,mode)
                    if mode=='vector':
                        if args.layers=='single':
                            page.path_styles=None
                            page.span_layers=None
                        view,ratio,facts=prepare_vector(page,paths,args)
                        width,info=vector_page(msp,view,view.paths,ratio,x_offset)
                        info.update(facts)
                        if facts.get('scale_warning'):
                            warning=f'page {i+1}: {facts["scale_warning"]}'
                            print(f'pdf2dwg: warning: {warning}',file=sys.stderr)
                            report['warnings'].append(warning)
                        if LEARN[0] is not None:
                            LEARN[0].vector(page)
                            info['learning']=LEARN[0].page_report()
                    else:
                        dpi,why=choose_dpi(args,page.image_ppi)
                        resolution_check(i+1,page.image_ppi,report['warnings'])
                        width,info=raster_page(msp,page.render(dpi),dpi,args,x_offset,folder)
                        info['dpi_source']=why
                        info['source_image_ppi_xy']=list(page.image_ppi) if page.image_ppi else None
                report['pages'].append({'page':i+1,'mode':mode,'raster_coverage_estimate':coverage,
                                        'entities':len(msp)-count,**info})
                x_offset+=width*1.05
            if not len(msp):
                raise ValueError('No editable drawing entities were recovered')
            progress(90,'save')
            report['dxf_audit']=audit_doc(doc)
            staged=[work/p.name for p in output]
            if LEARN[0] is not None and not LEARN[0].readonly:
                doc.header['$FINGERPRINTGUID']=LEARN[0].guid    # lets a corrected copy be matched to its record
            doc.saveas(staged[0])
            report['dwg_reopen']={'exporter':None,'note':'no DWG writer available; DXF only'}
            failures=[]
            progress(94,'dwg')
            for engine in engines:
                try:
                    report['dwg_reopen']=dwg_output(staged[0],staged[1],engine,work)
                    break
                except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
                    staged[1].unlink(missing_ok=True)
                    failures.append({'exporter':engine[0],'error':str(exc)[-1000:]})
                    print(f'pdf2dwg: DWG writer {engine[0]} failed: {exc}', file=sys.stderr)
            if failures:
                report['dwg_writer_failures']=failures
                if len(failures)==len(engines):
                    report['dwg_reopen']={'exporter':None,'note':'every DWG writer failed; DXF only'}
            staged[2].write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            published=[]
            try:
                # The JSON report is placed last, so its presence means the conversion finished.
                for product,dest in zip(staged,output):
                    if product.exists():
                        publish(product,dest)
                        published.append(dest)
            except OSError:
                for dest in published:
                    dest.unlink()
                raise
    finally:
        source.close()
    if LEARN[0] is not None:
        import time
        session=LEARN[0]
        changes=sum(len(p['applied']) for p in session.pages)
        started=time.perf_counter()
        try:
            session.finish()
        except (OSError, RuntimeError, ValueError) as exc:
            print(f'pdf2dwg: warning: learning record not saved: {exc}', file=sys.stderr)
        print(f'pdf2dwg: learning: state {session.state["id"] or "none"}, {changes} learned change(s) applied; '
              f'apply {session.seconds*1000:.1f} ms, second reading {session.reread_seconds*1000:.1f} ms, '
              f'record {(time.perf_counter()-started)*1000:.1f} ms',
              file=sys.stderr)
        LEARN[0]=None
    progress(100,'done')
    print(json.dumps({'dxf':str(output[0]),'dwg':str(output[1]) if output[1].exists() else None,'report':str(output[2])},
                     ensure_ascii=False))
    if engines and not output[1].exists():
        raise RuntimeError('no DWG was written (see dwg_writer_failures in the JSON report); the DXF is complete')
    if any(page.get('scale_verified') is False for page in report['pages']):
        print('pdf2dwg: warning: the scale is NOT measured (assumed 1:100 sheet). Scale the drawing in CAD before '
              'measuring anything (AutoCAD: PDF2DWGSCALE).', file=sys.stderr)
        return EXIT_SCALE_UNVERIFIED
    return 0


TESSERACT=None
DEFAULT_DPI=248
LEARN_ENV='PDF2DWG_LEARN_DIR'
LEARN_COMMANDS=('--teach','--self-check','--learn-undo','--learn-reset','--learn-status','--learn-export','--learn-import')


def learn_module():
    """scripts/learn.py (imported only when learning is used; the runtime runs this file with -I, so its folder is
    put on the path here)."""
    here=str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0,here)
    # The runtime runs with -I, which ignores PYTHONDONTWRITEBYTECODE: no __pycache__ in the program folder.
    before,sys.dont_write_bytecode=sys.dont_write_bytecode,True
    try:
        import learn
    finally:
        sys.dont_write_bytecode=before
    return learn


def learn_main(argv):
    """Learning commands. Each prints one JSON line. Exit 0 done (also when the guard rejected what was given),
    1 not matched or failed, 2 usage."""
    parser=argparse.ArgumentParser(prog='pdf2dwg',description='Learning commands (the conversion itself never learns)')
    parser.add_argument('--learn-store',type=Path,default=None,help=f'Learning folder (or env {LEARN_ENV})')
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--teach',type=Path,metavar='CORRECTED.dxf',help='Learn from a corrected copy of our DXF')
    group.add_argument('--self-check',type=Path,metavar='PDF',help='Learn from a PDF with real text: render it like a '
                       'scan, read it with OCR and compare with its true text (once per new drawing style)')
    group.add_argument('--learn-undo',action='store_true',help='Go back to the state before the last learning')
    group.add_argument('--learn-reset',action='store_true',help='Delete everything learned in the store')
    group.add_argument('--learn-status',action='store_true')
    group.add_argument('--learn-export',type=Path,metavar='PACK.json',help='Write the learned rules (no drawings)')
    group.add_argument('--learn-import',type=Path,metavar='PACK.json',help='Add a rules file; the guard checks it')
    parser.add_argument('--page',type=int,help='--self-check: one-based page number (default: every page)')
    parser.add_argument('--force',action='store_true',help='--self-check: also when the style was checked before')
    parser.add_argument('--time-cap',type=positive_float,default=90.,help='--self-check: seconds (default 90)')
    parser.add_argument('--ocr-engine',choices=['auto','both','rapid','tesseract'],default='auto')
    parser.add_argument('--lang',default='kor+eng')
    parser.add_argument('--tessdata',type=Path)
    args=parser.parse_args(argv)
    folder=args.learn_store or (Path(os.environ[LEARN_ENV]) if os.environ.get(LEARN_ENV) else None)
    if not folder:
        parser.error(f'a learning store is needed: --learn-store DIR or {LEARN_ENV}')
    try:
        learn=learn_module()
    except ImportError as exc:
        reason=f'learning module learn.py is not installed next to pdf2dwg.py ({exc})'
        print(json.dumps({'verdict':'failed','code':'failed','reason_code':'learning_not_installed','reason':reason,
                          'rules_added':0,'rules_total':0},ensure_ascii=False))
        return 1
    store,warning=learn.Store.open(folder.expanduser().resolve())
    if args.learn_reset:
        store=store or learn.Store(folder.expanduser().resolve())
        store.reset()
        print(json.dumps({'reset':True,'store':str(store.root)},ensure_ascii=False))
        return 0
    if warning:
        print(json.dumps({'error':warning},ensure_ascii=False))
        return 1
    if args.learn_status:
        result=store.status()
    elif args.learn_undo:
        before,after=store.undo()
        result={'undone':before,'active':after}
    elif args.learn_export:
        pack=learn.export_pack(store,args.learn_export.expanduser().resolve())
        result={'exported':str(args.learn_export),'rules':len(pack['rules']),'vocab':len(pack['vocab'])}
    elif args.learn_import:
        result=learn.import_pack(store,args.learn_import.expanduser().resolve(),ROOM_NAMES,stamp=reread_stamp())
    elif args.teach:
        path=args.teach.expanduser().resolve()
        if not path.is_file():
            parser.error(f'not found: {path}')
        if path.suffix.lower()=='.dwg':
            with tempfile.TemporaryDirectory(prefix='.pdf2dwg-teach-') as tmp:
                dxf=Path(tmp)/'corrected.dxf'
                decoder=None if HIDE_SYSTEM_TOOLS else shutil.which('dwg2dxf')
                oda=find_oda()
                if decoder:
                    run_tool([decoder,'-o',dxf,path])
                elif oda:
                    (Path(tmp)/'read').mkdir()
                    oda_transcode(oda,path,dxf,'DXF',Path(tmp)/'read')
                else:
                    print(json.dumps(learn.coded({'verdict':'unreadable','reason_code':'no_dwg_reader',
                                      'edits':{'changed':0,'deleted':0,'added':0},
                                      'message':'No DWG reader is installed. Save the drawing '
                                      'as DXF and give that file.','message_ko':'DWG를 읽을 프로그램이 없습니다. '
                                      'DXF로 저장해서 다시 넣어 주세요.'},dict(store.active()['rules'])),
                                     ensure_ascii=False))
                    return 2
                result=learn.teach(store,dxf,ROOM_NAMES,stamp=reread_stamp())
        else:
            result=learn.teach(store,path,ROOM_NAMES,stamp=reread_stamp())
        print(json.dumps(result,ensure_ascii=False))
        return 1 if result.get('verdict')=='unmatched' else 0
    else:
        result=self_check(args,store,learn)
        print(json.dumps(result,ensure_ascii=False))
        return 1 if result.get('verdict')=='failed' else 0
    print(json.dumps(result,ensure_ascii=False))
    return 0


def noisy_scan(gray,seed):
    """A poor-scan copy: slight blur and seeded grey noise (the same seed gives the same image)."""
    rng=np.random.default_rng(seed)
    blurred=cv2.GaussianBlur(gray,(3,3),0.8).astype(np.float32)
    return np.clip(blurred+rng.normal(0,14,gray.shape),0,255).astype(np.uint8)


def self_check(args,store,learn):
    """R3b: render each text-bearing vector page at 150 and 200 ppi plus one seeded noisy copy, read it with the scan
    OCR path (no deskew) and pair the words with the page's true text spans. Learns through the guard. The style is
    marked as checked even when this fails or runs out of time."""
    global TESSERACT
    import time
    start=time.monotonic()
    pdf=args.self_check.expanduser().resolve()
    if not pdf.is_file() or pdf.suffix.lower()!='.pdf':
        return learn.coded({'verdict':'failed','reason_code':'not_a_pdf','message':f'not a PDF: {pdf.name}'},
                           dict(store.active()['rules']))
    TESSERACT=find_tesseract()
    tessdata=args.tessdata.resolve() if args.tessdata else (TESSDATA_DIR if TESSDATA_DIR.is_dir() else None)
    tess_ok=bool(TESSERACT) and (not tessdata or all((tessdata/f'{l}.traineddata').is_file() for l in args.lang.split('+')))
    if args.ocr_engine=='auto':
        engine=('both' if tess_ok else 'rapid') if rapid_available() else 'tesseract'
    else:
        engine=args.ocr_engine
    if engine in ('tesseract','both') and not tess_ok:
        return learn.coded({'verdict':'failed','reason_code':'tesseract_missing','message':'Tesseract OCR not found'},
                           dict(store.active()['rules']))
    sha=sha256_file(pdf)
    stamp=reread_stamp() if engine!='tesseract' else None
    PdfiumSource.want_boxes=True
    source=PdfiumSource(pdf)
    cases,styles,skipped,timed_out=[],[],[],False
    try:
        indices=[args.page-1] if args.page else list(range(len(source)))
        with tempfile.TemporaryDirectory(prefix='.pdf2dwg-check-') as tmp:
            for i in indices:
                page=source.page(i)
                if pdf_mode(page)[0]!='vector' or not page.has_text:
                    skipped.append({'page':i+1,'why':'no real text'})
                    continue
                fp=learn.vector_fingerprint(page)
                if store.meta['seen_styles'].get(fp,{}).get('selfchecked') and not args.force:
                    skipped.append({'page':i+1,'why':'style already checked'})
                    continue
                styles.append(fp)
                spans=[(t.strip(),box,rot) for (t,_,_,rot),box in zip(page.spans,page.span_boxes) if t.strip()]
                for n,(dpi,noise) in enumerate(((150,False),(200,False),(200,True))):
                    if time.monotonic()-start>args.time_cap:
                        timed_out=True
                        break
                    gray=page.render(dpi)
                    if noise:
                        gray=noisy_scan(gray,int(fp[:8],16))
                    session=learn.Session(store,True,ROOM_NAMES,Word,sha,{},[])
                    session.begin_page(i+1,'raster')
                    LEARN[0]=session
                    try:
                        folder=Path(tmp)/f'p{i+1}-{n}'
                        folder.mkdir()
                        words=read_labels(gray,folder,args.lang,tessdata,engine)
                        dicts=session.words_of(words,engine)
                        second=reread_places(gray,[dicts[j]['box'] for j,_,_ in learn.select(dicts)]) if stamp else None
                    finally:
                        LEARN[0]=None
                    k=dpi/72
                    truths=[]
                    for text,(x0,y0,x1,y1),rot in spans:
                        upright=abs(((rot+45)%180)-45)>45
                        w,h=((y1-y0)*k,(x1-x0)*k) if upright else ((x1-x0)*k,(y1-y0)*k)
                        truths.append({'t':learn.emit_text(text),'x':(x0+x1)/2*k,'y':(y0+y1)/2*k,'h':max(h,1.),'w':w})
                    cases.append({'id':f'self-{sha[:12]}-p{i+1}-{dpi}{"n" if noise else ""}','source':'selfcheck',
                                  'fp':fp,'img':[int(gray.shape[1]),int(gray.shape[0])],
                                  'style':learn.reread_style(gray.shape[1],gray.shape[0],dpi,engine),
                                  'src':f'{sha[:12]}-p{i+1}',
                                  'rereads':None if second is None else {'stamp':stamp,'items':second},
                                  'words':dicts+session.page['words_dropped'],'truths':truths})
                if timed_out:
                    break
        if cases:
            result=learn.learn(store,cases,ROOM_NAMES,f'selfcheck:{sha[:12]}',stamp=stamp)
        else:
            why=('timed_out' if timed_out else 'style_already_checked'
                 if any(s['why']=='style already checked' for s in skipped) else 'no_real_text')
            result=learn.coded({'verdict':'nothing to learn','reason_code':why,'reason':{
                'timed_out':'the time cap was reached before a page was read',
                'style_already_checked':'every text page has a style that was already checked',
                'no_real_text':'no page holds real (vector) text'}[why]},dict(store.active()['rules']))
    finally:
        source.close()
        PdfiumSource.want_boxes=False
        for fp in styles:
            try:
                store.mark_style(fp,selfchecked=True)
            except (OSError, RuntimeError, ValueError) as exc:
                print(f'pdf2dwg: warning: style not marked: {exc}', file=sys.stderr)
    return {**result,'cases':[c['id'] for c in cases],'skipped':skipped,'timed_out':timed_out,'engine':engine,
            'seconds_total':round(time.monotonic()-start,2)}


def run_cli():
    """main() with the documented exit codes; also the entry of the packaged GUI app (pdf2dwg --engine ...)."""
    try:
        return main()
    except ScaleUnverified as exc:
        print(f'pdf2dwg: stopped: {exc}', file=sys.stderr)
        return EXIT_SCALE_UNVERIFIED
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        if os.environ.get('PDF2DWG_DEBUG'):
            raise
        print(f'pdf2dwg: error: {exc}', file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(run_cli())
