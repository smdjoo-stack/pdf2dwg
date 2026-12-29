#!/usr/bin/env python3
"""Licence rows for the native files python.org's Python brings into the app (CI runners use it via
actions/setup-python). Run: python gui/test_third_party.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import third_party as T  # noqa: E402

CASES = {
    'Contents/Frameworks/Python.framework/Versions/3.12/Python': 'CPython',
    'Contents/Frameworks/libpython3.12.dylib': 'CPython',
    '_internal/python312.dll': 'CPython',
    '_internal/api-ms-win-core-console-l1-1-0.dll': 'Microsoft Universal C Runtime',
    '_internal/api-ms-win-crt-runtime-l1-1-0.dll': 'Microsoft Universal C Runtime',
    '_internal/ucrtbase.dll': 'Microsoft Universal C Runtime',
    '_internal/MSVCP140_1.dll': 'Microsoft Visual C++ runtime',
    '_internal/msvcp140.dll': 'Microsoft Visual C++ runtime',
    '_internal/VCRUNTIME140_1.dll': 'Microsoft Visual C++ runtime',
}
UNKNOWN = ['_internal/unknownvendor.dll', 'Contents/Frameworks/Pythonista', '_internal/api-ms-win-core-console.txt.dll.bak']
bad = 0
for rel, want in CASES.items():
    got = T.classify(rel, {}, {})
    ok = got is not None and got[0] == 'vendored' and got[1][0].startswith(want)
    bad += not ok
    print('ok  ' if ok else 'FAIL', rel, '->', got and got[1][0])
for rel in UNKNOWN:  # must still be reported as missing a licence row
    got = T.classify(rel, {}, {})
    bad += got is not None
    print('ok  ' if got is None else 'FAIL', rel, '-> no row' if got is None else got)
# every Python package of the Windows build venv on CI (run 52412955367, pip-freeze) needs a licence row
WIN_VENV = ('altgraph bottle certifi cffi charset-normalizer clr_loader colorama colorlog ezdxf flatbuffers fonttools idna '
            'ImageIO lazy-loader networkx numpy omegaconf onnxruntime opencv-python packaging pefile pillow pip protobuf '
            'proxy_tools pyclipper pycparser pyinstaller-hooks-contrib pyinstaller pyparsing pypdfium2 pythonnet pywebview '
            'pywin32-ctypes PyYAML rapidocr requests scikit-image scipy setuptools shapely six tifffile tqdm '
            'typing_extensions urllib3').split()
missing = [n for n in WIN_VENV if T.norm(n) not in T.PACKAGES and T.norm(n) not in T.BUILD_ONLY]
print('ok  ' if not missing else 'FAIL', f'Windows venv packages with a licence row: {len(WIN_VENV) - len(missing)} of {len(WIN_VENV)}',
      missing or '')
bad += len(missing)
print(f'third-party rows: {len(CASES) + len(UNKNOWN) - bad} of {len(CASES) + len(UNKNOWN)} file cases passed, '
      f'{len(missing)} packages without a row')
sys.exit(1 if bad else 0)
