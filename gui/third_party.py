#!/usr/bin/env python3
"""Write THIRD_PARTY_NOTICES.md and the licences/ folder for the desktop app, from what the build really contains.

Every native library (.dll .dylib .so .pyd .exe) in the built app must match a row below, or the build stops: no file
ships without a known licence. Python packages are listed from the build environment's metadata, and their own
licence files are copied. Licence texts for the native components are in third_party/licenses/native/ (copied from
each project's own release files; see the notes column for where each was read).

Usage:
  python gui/third_party.py --dist dist/PDF2DWG.app  (or dist/PDF2DWG)  --out build/notices
      -> build/notices/THIRD_PARTY_NOTICES.md and build/notices/licenses/
  python gui/third_party.py --dist ... --out ... --windows-wheels DIR --repo-copy THIRD_PARTY_NOTICES.md
      -> also writes the repository copy, with a section for the Windows app worked out from the Windows wheels.
"""
import argparse
import importlib.metadata as md
from pathlib import Path
import platform
import re
import shutil
import sys
import sysconfig
import zipfile

ROOT = Path(__file__).resolve().parent.parent
NATIVE_TEXTS = ROOT / 'third_party' / 'licenses' / 'native'
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tesseract_bundle  # noqa: E402  (pins: MAC_BOTTLES, MAC_FILES, WIN_FILES)

GNU = 'https://ftp.gnu.org/gnu/'
MSYS2 = 'https://github.com/msys2/MINGW-packages (build recipe; sources: https://repo.msys2.org/mingw/sources/)'
# component: (licence as read from its licence file, primary source, licence text file(s) in NATIVE_TEXTS)
COMPONENTS = {
    'tesseract': ('Apache-2.0', 'https://github.com/tesseract-ocr/tesseract', ['tesseract-Apache-2.0.txt']),
    'tessdata_fast': ('Apache-2.0', 'https://github.com/tesseract-ocr/tessdata_fast', ['tessdata_fast-Apache-2.0.txt']),
    'leptonica': ('BSD-2-Clause', 'https://github.com/DanBloomberg/leptonica', ['leptonica-BSD-2-Clause.txt']),
    'libarchive': ('BSD-2-Clause', 'https://github.com/libarchive/libarchive', ['libarchive-BSD-2-Clause.txt']),
    'libb2': ('CC0-1.0', 'https://github.com/BLAKE2/libb2', ['libb2-CC0-1.0.txt']),
    'lz4': ('BSD-2-Clause (lib/ directory; only the library is shipped)', 'https://github.com/lz4/lz4',
            ['lz4-LICENSE.txt']),
    'xz': ('0BSD (liblzma; only the library is shipped)', 'https://github.com/tukaani-project/xz',
           ['xz-COPYING.txt', 'xz-0BSD.txt']),
    'zstd': ('BSD-3-Clause (dual BSD-3-Clause OR GPL-2.0; used under BSD-3-Clause)', 'https://github.com/facebook/zstd',
             ['zstd-BSD-3-Clause.txt']),
    'giflib': ('MIT', 'https://sourceforge.net/projects/giflib/', ['giflib-MIT.txt']),
    'libjpeg-turbo': ('IJG AND BSD-3-Clause AND Zlib', 'https://github.com/libjpeg-turbo/libjpeg-turbo',
                      ['libjpeg-turbo-LICENSE.md']),
    'libpng': ('libpng-2.0', 'https://github.com/pnggroup/libpng', ['libpng-LICENSE.txt']),
    'libtiff': ('libtiff', 'https://gitlab.com/libtiff/libtiff', ['libtiff-LICENSE.md']),
    'openjpeg': ('BSD-2-Clause', 'https://github.com/uclouvain/openjpeg', ['openjpeg-BSD-2-Clause.txt']),
    'libwebp': ('BSD-3-Clause', 'https://chromium.googlesource.com/webm/libwebp', ['libwebp-BSD-3-Clause.txt']),
    'curl': ('curl', 'https://github.com/curl/curl', ['curl-COPYING.txt']),
    'libc++': ('Apache-2.0 WITH LLVM-exception', 'https://github.com/llvm/llvm-project',
               ['libc++-Apache-2.0-WITH-LLVM-exception.txt']),
    'zlib': ('Zlib', 'https://github.com/madler/zlib', ['zlib-Zlib.txt']),
    'bzip2': ('bzip2-1.0.6', 'https://sourceware.org/bzip2/', ['bzip2-LICENSE.txt']),
    'libssh2': ('BSD-3-Clause', 'https://github.com/libssh2/libssh2', ['libssh2-BSD-3-Clause.txt']),
    'brotli': ('MIT', 'https://github.com/google/brotli', ['brotli-MIT.txt']),
    'libpsl': ('MIT', 'https://github.com/rockdaboot/libpsl', ['libpsl-MIT.txt']),
    'lerc': ('Apache-2.0', 'https://github.com/Esri/lerc', ['lerc-Apache-2.0.txt']),
    'libdeflate': ('MIT', 'https://github.com/ebiggers/libdeflate', ['libdeflate-MIT.txt']),
    'libiconv': ('LGPL-2.1-or-later (library)', GNU + 'libiconv/libiconv-1.19.1.tar.gz', ['libiconv-LGPL-2.1.txt']),
    'gettext-runtime': ('LGPL-2.1-or-later (libintl)', GNU + 'gettext/gettext-1.0.tar.gz', ['libintl-LGPL-2.1.txt']),
    'libidn2': ('LGPL-3.0-or-later (dual GPL-2.0-or-later OR LGPL-3.0-or-later; used under LGPL)',
                GNU + 'libidn/libidn2-2.3.8.tar.gz', ['libidn2-LGPL-3.0.txt', 'GPL-3.0-referenced-by-LGPL-3.0.txt']),
    'libunistring': ('LGPL-3.0-or-later (dual LGPL-3.0-or-later OR GPL-2.0-or-later; used under LGPL)',
                     GNU + 'libunistring/libunistring-1.5.tar.gz',
                     ['libunistring-LGPL-3.0.txt', 'GPL-3.0-referenced-by-LGPL-3.0.txt']),
    'mingw-w64-runtime': ('ZPL-2.1 (parts compiled into the Windows Tesseract files)',
                          'https://github.com/mingw-w64/mingw-w64', ['mingw-w64-runtime-COPYING.txt']),
    'rapidocr-models': ('Apache-2.0', 'https://github.com/RapidAI/RapidOCR (weights from '
                        'https://github.com/PaddlePaddle/PaddleOCR)', ['PaddleOCR-models-Apache-2.0.txt']),
    'webview2-sdk': ('BSD-3-Clause', 'https://www.nuget.org/packages/Microsoft.Web.WebView2 (version 1.0.3856.49)',
                     ['webview2-sdk-BSD-3-Clause.txt', 'webview2-sdk-NOTICE.txt']),
}
LGPL = {'libiconv', 'gettext-runtime', 'libidn2', 'libunistring'}
# Exact source archives of every LGPL piece, attached to the same GitHub release as the app zips (checked by signature
# or against the upstream release file; list with SHA-256 kept outside the repository with the release assets).
RELEASE_SOURCES = {
    'mac': ['ffmpeg-9.0.2.tar.xz (FFmpeg)', 'geos-3.14.1.tar.bz2 (GEOS, in shapely)',
            'gcc-13.4.0.tar.xz (libquadmath, in scipy)'],
    'win': ['ffmpeg-9.0.2.tar.xz (FFmpeg)', 'opencv_3rdparty-11bef4e1575a7f3c1577e726c1d7845ea02bce45.tar.gz (build '
            'scripts of the FFmpeg plug-in DLL)', 'geos-3.14.1.tar.bz2 (GEOS, in shapely)',
            'libiconv-1.19.1.tar.gz', 'gettext-1.0.tar.gz (libintl)', 'libidn2-2.3.8.tar.gz', 'libunistring-1.5.tar.gz'],
}
VERSIONS_WIN = {   # from the installer's sbom.spdx.json (tesseract-ocr-w64-setup-5.5.6.20261219)
    'tesseract': '5.5.6', 'leptonica': '1.87.0', 'libarchive': '3.8.11', 'curl': '8.24.0', 'libtiff': '4.7.2',
    'libc++': '23.1.8', 'giflib': '6.1.3', 'libjpeg-turbo': '3.2.2', 'openjpeg2': '2.5.4', 'libpng': '1.6.59',
    'zlib': '1.4', 'libwebp': '1.6.0', 'libiconv': '1.19.1', 'bzip2': '1.0.8', 'xz': '5.8.5', 'libb2': '0.98.1',
    'lz4': '1.11.1', 'zstd': '1.6.0', 'libssh2': '1.11.1', 'libidn2': '2.3.8', 'brotli': '1.2.1', 'libpsl': '0.23.3',
    'lerc': '4.3.1', 'libdeflate': '1.27', 'libunistring': '1.5', 'gettext-runtime': '1.0'}
ALIAS = {'jpeg-turbo': 'libjpeg-turbo', 'webp': 'libwebp', 'openjpeg2': 'openjpeg'}

# Native libraries that Python wheels carry. (pattern on the file name, component, licence, source, where read)
VENDORED = [
    # FFmpeg version: the dylibs' own configure string (--prefix=.../ffmpeg-lgpl/9.0.2_1, no --enable-gpl/--enable-nonfree)
    # and libavcodec 63.1.102; the Windows DLL's MD5 equals FFMPEG_FILE_HASH_BIN64 in OpenCV 5.1.0
    # 3rdparty/ffmpeg/ffmpeg.cmake, whose binaries commit pins FFmpeg n9.0.2, libvpx v1.17.0, aom v3.15.0 (download_src.sh).
    (r'^lib(avcodec|avdevice|avfilter|avformat|avutil|swresample|swscale)\.', 'FFmpeg 9.0.2 (in opencv-python 5.1.0.95)',
     'LGPL-2.1-or-later (LGPL build: no --enable-gpl, no --enable-nonfree)',
     'https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz (tag n9.0.2 of https://git.ffmpeg.org/ffmpeg.git); build recipe: '
     'https://github.com/opencv/opencv-python/blob/95/travis_config.sh (generate_ffmpeg_formula)',
     'licenses/native/ffmpeg-9.0.2-LICENSE.md, ffmpeg-9.0.2-COPYING.LGPLv2.1.txt; opencv-python: cv2/LICENSE-3RD-PARTY.txt'),
    (r'^opencv_videoio_ffmpeg', 'FFmpeg 9.0.2 with libvpx 1.17.0 and libaom 3.15.0 in one plug-in DLL (in opencv-python '
     '5.1.0.95)', 'LGPL-2.1-or-later (FFmpeg, LGPL build); BSD-3-Clause (libvpx); BSD-2-Clause (libaom)',
     'https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz; build scripts and pins: '
     'https://github.com/opencv/opencv_3rdparty/tree/11bef4e1575a7f3c1577e726c1d7845ea02bce45/ffmpeg',
     'licenses/native/ffmpeg-9.0.2-LICENSE.md, ffmpeg-9.0.2-COPYING.LGPLv2.1.txt; opencv-python: cv2/LICENSE-3RD-PARTY.txt'),
    (r'^libdav1d\.', 'dav1d (in opencv-python)', 'BSD-2-Clause', 'https://code.videolan.org/videolan/dav1d',
     'opencv-python: cv2/LICENSE-3RD-PARTY.txt'),
    (r'^libvpx\.', 'libvpx (in opencv-python)', 'BSD-3-Clause', 'https://chromium.googlesource.com/webm/libvpx',
     'opencv-python: cv2/LICENSE-3RD-PARTY.txt'),
    (r'^lib(ssl|crypto)[.-]', 'OpenSSL', 'Apache-2.0', 'https://github.com/openssl/openssl',
     'opencv-python: cv2/LICENSE-3RD-PARTY.txt (macOS); Python runtime licence (Windows)'),
    (r'^lib(X11|Xau|xcb|Xdmcp)\.', 'X.Org libraries (X11, Xau, xcb, Xdmcp)', 'MIT', 'https://gitlab.freedesktop.org/xorg',
     'the wheel\'s third-party licence file'),
    (r'^liblzma\.', 'liblzma (XZ Utils)', '0BSD', 'https://github.com/tukaani-project/xz',
     'the wheel\'s third-party licence file'),
    (r'^libavif\.', 'libavif (in Pillow)', 'BSD-2-Clause', 'https://github.com/AOMediaCodec/libavif',
     'pillow: LICENSE'),
    (r'^libbrotli(common|dec)\.', 'brotli (in Pillow)', 'MIT', 'https://github.com/google/brotli', 'pillow: LICENSE'),
    (r'^libfreetype\.', 'FreeType (in Pillow)', 'FTL (dual FTL OR GPL-2.0-or-later; used under FTL)',
     'https://gitlab.freedesktop.org/freetype/freetype', 'pillow: LICENSE'),
    (r'^libharfbuzz\.', 'HarfBuzz (in Pillow)', 'MIT-Modern-Variant (Old MIT)', 'https://github.com/harfbuzz/harfbuzz',
     'pillow: LICENSE'),
    (r'^libjpeg\.62', 'libjpeg-turbo (in Pillow)', 'IJG AND BSD-3-Clause AND Zlib',
     'https://github.com/libjpeg-turbo/libjpeg-turbo', 'pillow: LICENSE'),
    (r'^liblcms2\.', 'Little-CMS (in Pillow)', 'MIT', 'https://github.com/mm2/Little-CMS', 'pillow: LICENSE'),
    (r'^libopenjp2\.', 'OpenJPEG (in Pillow)', 'BSD-2-Clause', 'https://github.com/uclouvain/openjpeg',
     'pillow: LICENSE'),
    (r'^libpng16\.', 'libpng (in Pillow)', 'libpng-2.0', 'https://github.com/pnggroup/libpng', 'pillow: LICENSE'),
    (r'^lib(sharpyuv|webp|webpdemux|webpmux)\.', 'libwebp (in Pillow)', 'BSD-3-Clause',
     'https://chromium.googlesource.com/webm/libwebp', 'pillow: LICENSE'),
    (r'^libtiff\.', 'libtiff (in Pillow)', 'libtiff', 'https://gitlab.com/libtiff/libtiff', 'pillow: LICENSE'),
    (r'^libz\..*zlib-ng', 'zlib-ng (in Pillow)', 'Zlib', 'https://github.com/zlib-ng/zlib-ng', 'pillow: LICENSE'),
    (r'^lib(gfortran|gcc_s)\.', 'GCC runtime library (in scipy)', 'GPL-3.0-or-later WITH GCC-exception-3.1',
     'https://gcc.gnu.org/git/?p=gcc.git', 'scipy: LICENSE.txt; licenses/native/gcc-runtime-library-exception-3.1.txt, '
     'GPL-3.0-referenced-by-LGPL-3.0.txt'),
    (r'^libquadmath\.', 'libquadmath (in scipy)', 'LGPL-2.1-or-later', 'https://gcc.gnu.org/git/?p=gcc.git',
     'scipy: LICENSE.txt'),
    (r'^libscipy_openblas', 'OpenBLAS with LAPACK (in numpy/scipy; contains the GCC runtime)',
     'BSD-3-Clause AND BSD-3-Clause-Open-MPI AND GPL-3.0-or-later WITH GCC-exception-3.1',
     'https://github.com/OpenMathLib/OpenBLAS', 'numpy/scipy: LICENSE.txt; licenses/native/gcc-runtime-library-exception-3.1.txt'),
    (r'^(lib)?geos(_c)?[.-]', 'GEOS (in shapely)', 'LGPL-2.1-or-later', 'https://github.com/libgeos/geos',
     'shapely: LICENSE_GEOS'),
    (r'(?i)^(msvcp140|vcruntime140)', 'Microsoft Visual C++ runtime', 'Microsoft Visual C++ redistributable terms',
     'https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist', 'shapely: LICENSE_win32'),
    (r'^(lib)?onnxruntime', 'ONNX Runtime', 'MIT', 'https://github.com/microsoft/onnxruntime',
     'onnxruntime: LICENSE, ThirdPartyNotices.txt'),
    (r'^(lib)?pdfium\.', 'PDFium (in pypdfium2)', 'BSD-3-Clause AND Apache-2.0 (and its dependencies)',
     'https://pdfium.googlesource.com/pdfium/', 'pypdfium2: its licence files'),
    # python.org's macOS build (actions/setup-python) ships CPython as Python.framework/Versions/3.x/Python
    (r'^libpython3|^python3\d*\.dll$|^Python$', 'CPython', 'PSF-2.0', 'https://github.com/python/cpython', 'Python LICENSE.txt'),
    # python.org's Windows build carries the Universal C Runtime and its API-set forwarders; PyInstaller collects them
    (r'(?i)^api-ms-win-[a-z0-9-]+\.dll$|^ucrtbase\.dll$', 'Microsoft Universal C Runtime (UCRT) and API-set forwarders (from the Python runtime)',
     'Microsoft Distributable Code (redistribution terms of the Windows SDK)',
     'https://learn.microsoft.com/cpp/windows/universal-crt-deployment',
     'Python LICENSE.txt, Windows build addendum (PC/crtlicense.txt: Microsoft Distributable Code; the DLLs are not named there)'),
    (r'^libffi-8\.dll$', 'libffi (Python runtime)', 'MIT', 'https://github.com/libffi/libffi', 'Python LICENSE.txt'),
    (r'^sqlite3\.dll$', 'SQLite (Python runtime)', 'blessing (public domain)', 'https://sqlite.org/src',
     'Python LICENSE.txt'),
    (r'^Microsoft\.Web\.WebView2\.|^WebView2Loader\.dll$', 'WebView2 SDK (in pywebview)', 'BSD-3-Clause',
     'https://www.nuget.org/packages/Microsoft.Web.WebView2', 'the NuGet package LICENSE.txt'),
    (r'^WebBrowserInterop\.', 'pywebview', 'BSD-3-Clause', 'https://github.com/r0x0r/pywebview', 'pywebview: LICENSE'),
    (r'^Python\.Runtime\.dll$', 'pythonnet', 'MIT', 'https://github.com/pythonnet/pythonnet', 'pythonnet: LICENSE'),
    (r'^ClrLoader\.dll$', 'clr-loader', 'MIT', 'https://github.com/pythonnet/clr-loader', 'clr-loader: LICENSE'),
]
BUILD_ONLY = {'pyinstaller', 'pyinstaller-hooks-contrib', 'altgraph', 'macholib', 'pefile', 'pywin32-ctypes',
              'setuptools', 'pip', 'wheel'}
# package: (licence as its own licence file states, primary source) -- metadata fields are not consistent enough
PACKAGES = {
    'bottle': ('MIT', 'https://github.com/bottlepy/bottle'),
    'certifi': ('MPL-2.0', 'https://github.com/certifi/python-certifi'),
    'cffi': ('MIT-0', 'https://github.com/python-cffi/cffi'),   # Windows: pythonnet -> clr-loader -> cffi
    'charset-normalizer': ('MIT', 'https://github.com/jawah/charset_normalizer'),
    'clr-loader': ('MIT', 'https://github.com/pythonnet/clr-loader'),
    'colorama': ('BSD-3-Clause', 'https://github.com/tartley/colorama'),   # Windows: colorlog's dependency
    'colorlog': ('MIT', 'https://github.com/borntyping/python-colorlog'),
    'ezdxf': ('MIT', 'https://github.com/mozman/ezdxf'),
    'flatbuffers': ('Apache-2.0', 'https://github.com/google/flatbuffers'),
    'fonttools': ('MIT', 'https://github.com/fonttools/fonttools'),
    'idna': ('BSD-3-Clause', 'https://github.com/kjd/idna'),
    'imageio': ('BSD-2-Clause', 'https://github.com/imageio/imageio'),
    'lazy-loader': ('BSD-3-Clause', 'https://github.com/scientific-python/lazy-loader'),
    'networkx': ('BSD-3-Clause', 'https://github.com/networkx/networkx'),
    'numpy': ('BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0', 'https://github.com/numpy/numpy'),
    'omegaconf': ('BSD-3-Clause', 'https://github.com/omry/omegaconf'),
    'onnxruntime': ('MIT', 'https://github.com/microsoft/onnxruntime'),
    'opencv-python': ('Apache-2.0 (plus the LGPL/BSD/MIT libraries listed in cv2/LICENSE-3RD-PARTY.txt)',
                      'https://github.com/opencv/opencv-python'),
    'packaging': ('Apache-2.0 OR BSD-2-Clause', 'https://github.com/pypa/packaging'),
    'pillow': ('MIT-CMU (plus the libraries listed in its LICENSE)', 'https://github.com/python-pillow/Pillow'),
    'protobuf': ('BSD-3-Clause', 'https://github.com/protocolbuffers/protobuf'),
    'proxy-tools': ('BSD-2-Clause (its metadata says MIT; the repository LICENSE.txt is BSD-2-Clause)',
                    'https://github.com/jtushman/proxy_tools'),
    'pyclipper': ('MIT', 'https://github.com/fonttools/pyclipper'),
    'pycparser': ('BSD-3-Clause', 'https://github.com/eliben/pycparser'),   # Windows: cffi's dependency
    'pyobjc-core': ('MIT', 'https://github.com/ronaldoussoren/pyobjc'),
    'pyobjc-framework-cocoa': ('MIT', 'https://github.com/ronaldoussoren/pyobjc'),
    'pyobjc-framework-quartz': ('MIT', 'https://github.com/ronaldoussoren/pyobjc'),
    'pyobjc-framework-security': ('MIT', 'https://github.com/ronaldoussoren/pyobjc'),
    'pyobjc-framework-uniformtypeidentifiers': ('MIT', 'https://github.com/ronaldoussoren/pyobjc'),
    'pyobjc-framework-webkit': ('MIT', 'https://github.com/ronaldoussoren/pyobjc'),
    'pyparsing': ('MIT', 'https://github.com/pyparsing/pyparsing'),
    'pypdfium2': ('BSD-3-Clause AND Apache-2.0 (PDFium and its dependencies: see its licence files)',
                  'https://github.com/pypdfium2-team/pypdfium2'),
    'pythonnet': ('MIT', 'https://github.com/pythonnet/pythonnet'),
    'pywebview': ('BSD-3-Clause', 'https://github.com/r0x0r/pywebview'),
    'pyyaml': ('MIT', 'https://github.com/yaml/pyyaml'),
    'rapidocr': ('Apache-2.0', 'https://github.com/RapidAI/RapidOCR'),
    'requests': ('Apache-2.0', 'https://github.com/psf/requests'),
    'scikit-image': ('BSD-3-Clause', 'https://github.com/scikit-image/scikit-image'),
    'scipy': ('BSD-3-Clause (plus the libraries listed in its LICENSE.txt)', 'https://github.com/scipy/scipy'),
    'shapely': ('BSD-3-Clause (GEOS: LGPL-2.1-or-later)', 'https://github.com/shapely/shapely'),
    'six': ('MIT', 'https://github.com/benjaminp/six'),
    'tifffile': ('BSD-3-Clause', 'https://github.com/cgohlke/tifffile'),
    'tqdm': ('MPL-2.0 AND MIT', 'https://github.com/tqdm/tqdm'),
    'typing-extensions': ('PSF-2.0', 'https://github.com/python/typing_extensions'),
    'urllib3': ('MIT', 'https://github.com/urllib3/urllib3'),
}
# packages whose wheel holds no licence file: the project's own licence text (pyobjc: one MIT licence for all parts)
EXTRA_TEXTS = {'proxy-tools': ['proxy_tools-BSD-2-Clause.txt'], 'pyobjc-core': ['pyobjc-core-MIT.txt'],
               'pyobjc-framework-security': ['pyobjc-core-MIT.txt'],
               'pyobjc-framework-uniformtypeidentifiers': ['pyobjc-core-MIT.txt']}
NATIVE_SUFFIX = re.compile(r'\.(dll|dylib|so|pyd|exe)$|\.so\.\d', re.I)


def norm(name):
    return re.sub(r'[-_.]+', '-', name).lower()


def is_macho_or_pe(path):
    with open(path, 'rb') as handle:
        head = handle.read(4)
    return head[:2] == b'MZ' or head in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xce\xfa\xed\xfe')


def native_files(dist):
    """(relative path, file) for every native file in the app, symlinks skipped (counted once)."""
    for path in sorted(dist.rglob('*')):
        if path.is_symlink() or not path.is_file():
            continue
        if NATIVE_SUFFIX.search(path.name) or (path.suffix == '' and is_macho_or_pe(path)):
            yield path.relative_to(dist).as_posix(), path


def package_of_module_dirs():
    owners = {}
    for top, dists in md.packages_distributions().items():
        owners[top] = norm(dists[0])
    return owners


def classify(rel, owners, tess_files):
    name = rel.rsplit('/', 1)[-1]
    parts = rel.split('/')
    if 'tesseract' in parts and name in tess_files:
        return ('tesseract', tess_files[name])
    for pattern, component, licence, source, read in VENDORED:
        if re.search(pattern, name):
            return ('vendored', (component, licence, source, read))
    if re.search(r'\.(cpython-\d+.*\.so|abi3\.so|pyd)$', name) or name.endswith('.so'):
        for part in parts:
            top = part.split('.')[0]
            if top in owners:
                return ('extension', owners[top])
            if top.endswith('libs') and top[:-5] in owners:
                return ('extension', owners[top[:-5]])
        if 'lib-dynload' in parts or re.match(r'^_', name) or name.split('.')[0] in sys.stdlib_module_names:
            return ('extension', 'python-stdlib')
    if name in ('PDF2DWG', 'PDF2DWG.exe'):
        return ('app', None)
    return None


def md_row(*cells):
    return '| ' + ' | '.join(str(c).replace('|', '\\|') for c in cells) + ' |'


def tesseract_rows(files, versions):
    rows = []
    for name, comp in files.items():
        key = ALIAS.get(comp, comp)
        licence, source, _ = COMPONENTS[key]
        rows.append(md_row(f'`{name}`', key, versions.get(comp, versions.get(key, '')), licence, source))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--dist', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--windows-wheels', type=Path)
    ap.add_argument('--repo-copy', type=Path)
    a = ap.parse_args(argv)
    mac = sys.platform == 'darwin'
    tess_files = tesseract_bundle.MAC_FILES if mac else tesseract_bundle.WIN_FILES
    owners = package_of_module_dirs()
    found, unmapped = [], []
    for rel, _ in native_files(a.dist):
        kind = classify(rel, owners, tess_files)
        (found if kind else unmapped).append((rel, kind))
    missing = sorted(set(tess_files) - {rel.rsplit('/', 1)[-1] for rel, kind in found if kind[0] == 'tesseract'})
    if missing:
        raise SystemExit(f'pinned Tesseract files missing from the app: {missing}')
    if unmapped:
        print('native files without a licence row (add them to gui/third_party.py):', file=sys.stderr)
        for rel, _ in unmapped:
            print('  ' + rel, file=sys.stderr)
        raise SystemExit(2)

    out_lic = a.out / 'licenses'
    shutil.rmtree(a.out, ignore_errors=True)
    (out_lic / 'native').mkdir(parents=True)
    (out_lic / 'python').mkdir()
    for text in sorted(NATIVE_TEXTS.iterdir()):
        shutil.copy2(text, out_lic / 'native' / text.name)

    dists = {}
    for dist in md.distributions():
        name = norm(dist.metadata['Name'])
        if name in BUILD_ONLY or name in dists:
            continue
        if name not in PACKAGES:
            raise SystemExit(f'python package {name} has no licence row in gui/third_party.py')
        dists[name] = dist
        target = out_lic / 'python' / name
        target.mkdir()
        copied = 0
        for f in dist.files or []:
            low = str(f).lower()
            if ('.dist-info/licenses/' in low or ('.dist-info/' in low and re.search(r'(licen[cs]e|copying|notice|authors)',
                                                                       low.rsplit('/', 1)[-1]))) or \
                    low.endswith(('cv2/license-3rd-party.txt', 'cv2/license.txt', 'onnxruntime/thirdpartynotices.txt',
                                  'rapidocr/model_licenses.md')):
                src = Path(dist.locate_file(f))
                if src.is_file():
                    shutil.copy2(src, target / re.sub(r'[\\/]', '__', str(f).split('.dist-info/')[-1]))
                    copied += 1
        for extra in EXTRA_TEXTS.get(name, []):
            shutil.copy2(NATIVE_TEXTS / extra, target / extra)
            copied += 1
        if not copied:
            raise SystemExit(f'no licence file found for python package {name}')
    py_licence = Path(sysconfig.get_paths()['stdlib']) / 'LICENSE.txt'
    if not py_licence.is_file():
        py_licence = Path(sys.base_prefix) / 'LICENSE.txt'
    shutil.copy2(py_licence, out_lic / 'python' / 'CPython-LICENSE.txt')
    pyi = md.distribution('pyinstaller')
    for f in pyi.files or []:
        if str(f).lower().endswith('copying.txt'):
            shutil.copy2(pyi.locate_file(f), out_lic / 'python' / 'PyInstaller-COPYING.txt')

    plat = f"{'macOS' if mac else 'Windows'} {platform.machine()}"
    L = ['# Third-party notices / 제3자 구성요소 고지', '',
         f'This file lists every third-party component inside the PDF → DWG desktop app ({plat}), with its version, '
         'licence and primary source. The licence texts are in the `licenses/` folder next to this file. '
         'Generated by `gui/third_party.py` from the files the build really contains.', '',
         '이 문서는 PDF → DWG 데스크톱 앱에 들어 있는 모든 제3자 구성요소와 그 버전·라이선스·원본 저장소를 적은 것입니다. '
         '라이선스 전문은 이 파일 옆 `licenses/` 폴더에 있습니다.', '',
         '## LGPL components / LGPL 구성요소', '',
         'The LGPL libraries below are separate dynamic libraries (DLL / dylib) that the app loads at run time; none is '
         'linked statically into the app. You may replace any of them with your own build of the same release (same '
         'file name and interface): put your file in place of ours inside the app folder. '
         + ('macOS: the FFmpeg libraries are in `PDF2DWG.app/Contents/Frameworks/cv2/__dot__dylibs/`; after replacing a '
            'file, sign the app again on your Mac with `codesign --force --deep --sign - PDF2DWG.app`. ' if mac else
            'Windows: OpenCV loads the FFmpeg plug-in `_internal/cv2/opencv_videoio_ffmpeg*.dll` at run time and works '
            'without it. ')
         + 'Their exact complete source code is attached to the same release as this app (the pdf2dwg GitHub release '
         'page you downloaded it from): ' + '; '.join(RELEASE_SOURCES['mac' if mac else 'win']) + '. The tables also '
         'link each upstream release. The LGPL texts are in `licenses/native/` (FFmpeg: '
         '`ffmpeg-9.0.2-COPYING.LGPLv2.1.txt` and `ffmpeg-9.0.2-LICENSE.md`).', '',
         '아래 LGPL 라이브러리는 앱이 실행 중에 불러오는 별도의 동적 라이브러리이며, 앱에 정적으로 합쳐 넣은 것은 없습니다. 같은 버전을 '
         '직접 빌드해 앱 폴더 안의 같은 이름 파일과 바꿔 쓸 수 있습니다(맥은 바꾼 뒤 위 codesign 명령으로 다시 서명). 해당 버전의 전체 '
         '소스 묶음은 이 앱을 내려받은 pdf2dwg GitHub 릴리스 페이지에 함께 올려 두었습니다(위 영어 문단의 파일 목록). 라이선스 전문은 '
         '`licenses/native/`에 있습니다.', '']
    lgpl_rows = []
    for rel, (kind, info) in found:
        if kind == 'vendored' and 'LGPL' in info[1]:
            lgpl_rows.append(md_row(f'`{rel.rsplit("/", 1)[-1]}`', info[0], info[1], info[2]))
        if kind == 'tesseract' and ALIAS.get(info, info) in LGPL:
            key = ALIAS.get(info, info)
            lgpl_rows.append(md_row(f'`{rel.rsplit("/", 1)[-1]}`', key, COMPONENTS[key][0],
                                    COMPONENTS[key][1] + '; Windows build recipe: ' + MSYS2))
    L += [md_row('File', 'Component', 'Licence', 'Source'), md_row('---', '---', '---', '---')] + lgpl_rows + ['']

    L += ['## OCR models / 글자 인식 모델', '',
          md_row('Files', 'Component', 'Version', 'Licence', 'Source', 'Where the licence was read'),
          md_row('---', '---', '---', '---', '---', '---'),
          md_row('`rapidocr-models/*.onnx` (PP-OCRv6 det small, ch_ppocr_mobile_v2.0_cls, korean_PP-OCRv5_rec_mobile)',
                 'RapidOCR / PaddleOCR models', 'pinned by SHA-256 in scripts/pdf2dwg.py', 'Apache-2.0',
                 COMPONENTS['rapidocr-models'][1], 'PaddleOCR LICENSE at tag v3.8.0 (https://github.com/PaddlePaddle/PaddleOCR); ModelScope RapidAI/RapidOCR model card '
                 '(v3.10.0, no LICENSE file there): Apache License 2.0; PaddlePaddle model cards for korean_PP-OCRv5_mobile_rec and '
                 'PP-OCRv6_small_det: apache-2.0'),
          md_row('`tesseract/tessdata/kor.traineddata`, `eng.traineddata`', 'tessdata_fast', '4.1.0', 'Apache-2.0',
                 COMPONENTS['tessdata_fast'][1], 'tessdata_fast LICENSE at tag 4.1.0'), '']

    L += ['## Tesseract OCR and the libraries it loads / Tesseract와 그 라이브러리', '',
          ('macOS: Homebrew bottles (arm64_sequoia), each pinned by SHA-256 in `gui/tesseract_bundle.py`; licence texts '
           'read from each bottle.' if mac else
           'Windows: files from the official installer tesseract-ocr-w64-setup-5.5.6.20261219.exe (SHA-256 pinned in '
           'install.ps1); versions from its sbom.spdx.json. Built with llvm-mingw; the mingw-w64 runtime parts compiled '
           'in are ZPL-2.1.'), '',
          md_row('File', 'Component', 'Version', 'Licence', 'Source'), md_row('---', '---', '---', '---', '---')]
    versions = ({f: v[0] for f, v in tesseract_bundle.MAC_BOTTLES.items()} if mac else VERSIONS_WIN)
    L += tesseract_rows(tess_files, versions) + ['']

    L += ['## Native libraries from Python packages / 파이썬 패키지에 든 네이티브 라이브러리', '',
          md_row('File', 'Component', 'Licence', 'Source', 'Licence text in this app'),
          md_row('---', '---', '---', '---', '---')]
    seen = set()
    for rel, (kind, info) in found:
        if kind == 'vendored':
            key = (rel.rsplit('/', 1)[-1], info[0])
            if key not in seen:
                seen.add(key)
                L.append(md_row(f'`{rel}`', info[0], info[1], info[2], info[3]))
    L += ['', 'Python extension modules (`.so` / `.pyd`) are covered by the licence of the package they belong to.', '']

    L += ['## Python packages / 파이썬 패키지', '',
          md_row('Package', 'Version', 'Licence', 'Source'), md_row('---', '---', '---', '---')]
    for name in sorted(dists):
        licence, source = PACKAGES[name]
        L.append(md_row(name, dists[name].version, licence, source))
    L += ['', f'Python {platform.python_version()} (PSF-2.0, https://github.com/python/cpython). '
          + ('This build uses python-build-standalone (https://github.com/astral-sh/python-build-standalone), which '
             'compiles in: OpenSSL (Apache-2.0), libffi (MIT), SQLite (public domain), expat (MIT), mpdecimal '
             '(BSD-2-Clause), bzip2 (bzip2-1.0.6), xz (0BSD), zlib (Zlib), zstd (BSD-3-Clause), libedit '
             '(BSD-3-Clause), ncurses (X11), uuid (BSD-3-Clause) - licences from its pythonbuild/downloads.json.'
             if mac else 'The python.org runtime; its LICENSE.txt lists the libraries it includes.'),
          '', 'The app starts through the PyInstaller bootloader (GPL-2.0-or-later with the Bootloader Exception, which '
          'allows distributing it inside other programs; run-time hooks Apache-2.0). Text: '
          '`licenses/python/PyInstaller-COPYING.txt`.', '',
          '## GPL-family files / GPL 계열 파일', '',
          'No file in this app is under the GPL alone. These carry a GPL licence with an exception that allows '
          'distribution inside other programs:', '']
    gpl = sorted({(rel.rsplit('/', 1)[-1], info[1]) for rel, (kind, info) in found
                  if kind == 'vendored' and 'GPL-3.0' in info[1] and 'LGPL' not in info[1]})
    L += [f'- `{name}`: {licence}' for name, licence in gpl] + ['- PyInstaller bootloader: GPL-2.0-or-later with the '
                                                               'Bootloader Exception', '',
          'Texts: GCC Runtime Library Exception 3.1 in `licenses/native/gcc-runtime-library-exception-3.1.txt` (from '
          'COPYING.RUNTIME in https://gcc.gnu.org/git/?p=gcc.git), GPL-3.0 in '
          '`licenses/native/GPL-3.0-referenced-by-LGPL-3.0.txt`, the Bootloader Exception in '
          '`licenses/python/PyInstaller-COPYING.txt`.', '']
    text = '\n'.join(L)
    (a.out / 'THIRD_PARTY_NOTICES.md').write_text(text, encoding='utf-8')
    print(f'notices: {len(found)} native files mapped, {len(dists)} python packages, '
          f'{sum(1 for _ in out_lic.rglob("*") if _.is_file())} licence files -> {a.out}', flush=True)

    if a.repo_copy:
        extra = ['', '---', '', '## Windows app (Windows x64)', '',
                 'The Windows app regenerates this file from its own contents at build time (CI); the tables below '
                 'are what the pinned Windows inputs contain.', '',
                 'LGPL source archives attached to the release for the Windows app: '
                 + '; '.join(RELEASE_SOURCES['win']) + '.', '',
                 'Tesseract files (official installer tesseract-ocr-w64-setup-5.5.6.20261219.exe, versions from its '
                 'sbom.spdx.json; built with llvm-mingw, mingw-w64 runtime parts ZPL-2.1):', '',
                 md_row('File', 'Component', 'Version', 'Licence', 'Source'), md_row('---', '---', '---', '---', '---')]
        extra += tesseract_rows(tesseract_bundle.WIN_FILES, VERSIONS_WIN)
        if a.windows_wheels:
            extra += ['', 'Native libraries in the Windows wheels:', '',
                      md_row('File', 'Component', 'Licence', 'Source', 'Licence text'),
                      md_row('---', '---', '---', '---', '---')]
            for wheel in sorted(a.windows_wheels.glob('*.whl')):
                if norm(wheel.name.split('-')[0]) in BUILD_ONLY:
                    continue
                for member in zipfile.ZipFile(wheel).namelist():
                    if member.lower().endswith('.dll'):
                        hit = classify(member, {}, {})
                        if not hit:
                            raise SystemExit(f'windows wheel file without a licence row: {member}')
                        extra.append(md_row(f'`{member}`', *hit[1]))
        extra += ['', 'Python runtime DLLs from python.org (python3*.dll, vcruntime140*.dll, libcrypto-3*.dll, '
                  'libssl-3*.dll, libffi-8.dll, sqlite3.dll) are matched by the same rules when the Windows app is built.',
                  '']
        a.repo_copy.write_text(text + '\n'.join(extra), encoding='utf-8')
        print(f'repository copy -> {a.repo_copy}', flush=True)


if __name__ == '__main__':
    main()
