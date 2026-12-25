#!/usr/bin/env python3
"""Put a pinned Tesseract OCR (program, the libraries it loads, Korean+English models) into build/tesseract/ for the
desktop app, so the app reads text exactly like the command-line install with nothing else to set up.

Every download is pinned by SHA-256. Only the files tesseract itself loads are kept (no training tools).
  macOS  : Homebrew bottles of Tesseract 5.5.6 and its libraries (built for macOS 15+, arm64). Library paths are
           rewritten to @loader_path so the folder works anywhere, then every file is signed ad hoc.
  Windows: the official tesseract-ocr installer that install.ps1 pins (unpacked with 7-Zip, never run).
  Both   : kor/eng models from tessdata_fast 4.1.0 with the SHA-256 pins of scripts/pdf2dwg.py (OCR_MODELS).
The licence of every kept file is listed in THIRD_PARTY_NOTICES.md (see gui/third_party.py).
Usage: python gui/tesseract_bundle.py   (build_app.py calls it)
"""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'build' / 'tesseract'
CACHE = ROOT / 'build' / 'tesseract-downloads'
TESSDATA_URL = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/{}.traineddata'

# formula: (version as Homebrew names the keg, sha256 of the arm64_sequoia bottle)
MAC_BOTTLES = {
    'tesseract': ('5.5.6', '381c605ebb95dceebbdaf75e889b71d96f479c5cf37bf59ca9e6a6239239dbc9'),
    'leptonica': ('1.87.0', '305a35821bb0d618e614c791e7fcd9e58e92b08d5763b4b4e1dbdcf69619d034'),
    'libarchive': ('3.8.12', '59dd5c6f3b2a0db25c166150046d517b1c64ea8c7d46c7929a2f1b067ea6febb'),
    'libb2': ('0.98.1', 'cc4304b760722128b914944f85788795f1f02de3072d1fd8e921b836b508776f'),
    'lz4': ('1.11.1', '69c0c38e660f81b36bbd165a77d7619d2b8b6b175bf670a4840aaaaddd86a520'),
    'xz': ('5.8.5', 'b0519a63e2489668884ccf7260a35a8357f65c72b44659ef993f424bcdd428bd'),
    'zstd': ('1.6.0', '7c49194de54641895c5c965446472552d4619e30170eb8fd9d10eef223919730'),
    'giflib': ('6.1.3', 'cfd0ce71b021f10c57fe01270b77703a82c56032afd078a48d7ad48c603ae0de'),
    'jpeg-turbo': ('3.2.2', '547c7e2f314deaf41889c8f331770dc8a988a0e02f00d6f8884face966d0c1c3'),
    'libpng': ('1.6.59', '6461c4dde6a693b559c531357b32126bd649ab67f53db5a5b70c25a5c12de4f1'),
    'libtiff': ('4.7.2', 'e971adc15ce3387a9c68a10ff1cf431755faf0e86b9d3a6daf668efc2f6f31d8'),
    'openjpeg': ('2.5.4_1', '5f2c17c1be495ddc03d00c721b7144f63e9f5098cbee3147cb67610f3875a516'),
    'webp': ('1.6.0', '3f5c1ccc592312b2170bc1ea673f902aa65fc479aa9a4c308ff0b1b1a35315fe'),
}
# what the closure of bin/tesseract must come to (checked, so a changed bottle cannot slip in an unlisted library)
MAC_FILES = {
    'tesseract': 'tesseract', 'libtesseract.5.dylib': 'tesseract', 'libleptonica.6.dylib': 'leptonica',
    'libarchive.13.dylib': 'libarchive', 'libb2.1.dylib': 'libb2', 'liblz4.1.dylib': 'lz4', 'liblzma.5.dylib': 'xz',
    'libzstd.1.dylib': 'zstd', 'libgif.dylib': 'giflib', 'libjpeg.8.dylib': 'jpeg-turbo',
    'libpng16.16.dylib': 'libpng', 'libtiff.6.dylib': 'libtiff', 'libopenjp2.7.dylib': 'openjpeg',
    'libwebp.7.dylib': 'webp', 'libwebpmux.3.dylib': 'webp', 'libsharpyuv.0.dylib': 'webp',
}
# tesseract.exe and the DLLs it loads from the installer folder (closure measured with objdump -p; the rest of
# Windows' own DLLs are not copied). Component names follow the installer's sbom.spdx.json.
WIN_FILES = {
    'tesseract.exe': 'tesseract', 'libtesseract-5.dll': 'tesseract', 'libleptonica-6.dll': 'leptonica',
    'libarchive-13.dll': 'libarchive', 'libcurl-4.dll': 'curl', 'libtiff-6.dll': 'libtiff', 'libc++.dll': 'libc++',
    'libgif-7.dll': 'giflib', 'libjpeg-8.dll': 'libjpeg-turbo', 'libopenjp2-7.dll': 'openjpeg2',
    'libpng16-16.dll': 'libpng', 'zlib1.dll': 'zlib', 'libz-1.dll': 'zlib', 'libwebpmux-3.dll': 'libwebp',
    'libwebp-7.dll': 'libwebp', 'libsharpyuv-0.dll': 'libwebp', 'libiconv-2.dll': 'libiconv',
    'libbz2-1.dll': 'bzip2', 'liblzma-5.dll': 'xz', 'libb2-1.dll': 'libb2', 'liblz4.dll': 'lz4',
    'libzstd.dll': 'zstd', 'libssh2-1.dll': 'libssh2', 'libidn2-0.dll': 'libidn2', 'libbrotlidec.dll': 'brotli',
    'libbrotlicommon.dll': 'brotli', 'libpsl-5.dll': 'libpsl', 'libLerc.dll': 'lerc', 'libdeflate.dll': 'libdeflate',
    'libunistring-5.dll': 'libunistring', 'libintl-8.dll': 'gettext-runtime',
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def fetch(url, dest, expected, headers=None):
    if dest.is_file() and sha256(dest) == expected:
        return dest
    print(f'+ download {url}', flush=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(Request(url, headers=headers or {}), timeout=300) as response:
        dest.with_suffix('.pending').write_bytes(response.read())
    if sha256(dest.with_suffix('.pending')) != expected:
        raise SystemExit(f'checksum mismatch for {dest.name}')
    dest.with_suffix('.pending').replace(dest)
    return dest


def pinned_tessdata():
    src = (ROOT / 'scripts' / 'pdf2dwg.py').read_text(encoding='utf-8')
    block = re.search(r'OCR_MODELS = \{(.*?)\n\}', src, re.S).group(1)
    pins = dict(re.findall(r"'(\w+)': '([0-9a-f]{64})'", block))
    if set(pins) != {'eng', 'kor'}:
        raise SystemExit(f'expected eng and kor OCR model pins, found {sorted(pins)}')
    return pins


def add_tessdata():
    (OUT / 'tessdata').mkdir(parents=True, exist_ok=True)
    for lang, expected in pinned_tessdata().items():
        shutil.copy2(fetch(TESSDATA_URL.format(lang), CACHE / f'{lang}.traineddata', expected),
                     OUT / 'tessdata' / f'{lang}.traineddata')


def otool_deps(path):
    lines = subprocess.run(['otool', '-L', str(path)], capture_output=True, text=True, check=True).stdout.splitlines()
    return [line.strip().split(' (')[0] for line in lines[1:]]


def macos():
    kegs = CACHE / 'kegs'
    for formula, (version, expected) in MAC_BOTTLES.items():
        # 'QQ==' is base64 of 'A': the public anonymous header that Homebrew itself sends to ghcr.io for bottles
        # (constant in Homebrew/brew Library/Homebrew/utils/curl.sh line 12); it only allows public reads.
        bottle = fetch(f'https://ghcr.io/v2/homebrew/core/{formula}/blobs/sha256:{expected}',
                       CACHE / f'{formula}-{version}.arm64_sequoia.bottle.tar.gz', expected,
                       {'Authorization': 'Bearer QQ=='})
        if not (kegs / formula / version).is_dir():
            with tarfile.open(bottle) as tar:
                tar.extractall(kegs, filter='data')

    def locate(ref, owner):
        name = ref.rsplit('/', 1)[1]
        match = re.match(r'@@HOMEBREW_(?:PREFIX@@/opt|CELLAR@@)/([^/]+)/', ref)
        formulas = [match.group(1)] if match else [owner] + list(MAC_BOTTLES)
        for formula in formulas:
            candidate = kegs / formula / MAC_BOTTLES[formula][0] / 'lib' / name
            if candidate.exists():
                return name, formula, candidate.resolve()
        raise SystemExit(f'cannot find {ref} (needed by a {owner} file)')

    files, todo = {}, [('tesseract', 'tesseract', kegs / 'tesseract' / MAC_BOTTLES['tesseract'][0] / 'bin' / 'tesseract')]
    while todo:
        name, formula, real = todo.pop()
        if name in files:
            continue
        files[name] = (formula, real)
        for ref in otool_deps(real):
            if ref.startswith(('@@HOMEBREW', '@rpath/')):
                todo.append(locate(ref, formula))
            elif not ref.startswith(('/usr/lib/', '/System/Library/')):
                raise SystemExit(f'{name} loads {ref}, which is neither bundled nor part of macOS')
    found = {name: formula for name, (formula, _) in files.items()}
    if found != MAC_FILES:
        raise SystemExit(f'tesseract closure changed: {sorted(set(found.items()) ^ set(MAC_FILES.items()))}')
    for name, (_, real) in files.items():
        target = OUT / name
        shutil.copy2(real, target)
        target.chmod(0o755)
        if name != 'tesseract':
            subprocess.check_call(['install_name_tool', '-id', f'@loader_path/{name}', str(target)])
        for ref in otool_deps(target):
            if ref.startswith(('@@HOMEBREW', '@rpath/')):
                subprocess.check_call(['install_name_tool', '-change', ref, '@loader_path/' + ref.rsplit('/', 1)[1],
                                       str(target)])
        rpaths = re.findall(r'cmd LC_RPATH\n\s+cmdsize \d+\n\s+path (\S+)',
                            subprocess.run(['otool', '-l', str(target)], capture_output=True, text=True).stdout)
        for rpath in rpaths:
            subprocess.check_call(['install_name_tool', '-delete_rpath', rpath, str(target)])
        subprocess.check_call(['codesign', '--force', '--sign', '-', str(target)])
    for name in files:
        left = [ref for ref in otool_deps(OUT / name) if '@@HOMEBREW' in ref or ref.startswith('@rpath/')]
        if left:
            raise SystemExit(f'{name} still has unrelocated paths: {left}')


def windows():
    src = (ROOT / 'install.ps1').read_text(encoding='utf-8')
    version = re.search(r"\$tessVersion = '([^']+)'", src).group(1)
    filename = re.search(r"\$tessFile = '([^']+)'", src).group(1)
    expected = re.search(r"\$tessSha256 = '([0-9a-f]{64})'", src).group(1)
    installer = fetch(f'https://github.com/tesseract-ocr/tesseract/releases/download/{version}/{filename}',
                      CACHE / filename, expected)
    seven = shutil.which('7z') or shutil.which('7zz') or r'C:\Program Files\7-Zip\7z.exe'
    unpacked = CACHE / 'installer'
    shutil.rmtree(unpacked, ignore_errors=True)
    subprocess.check_call([seven, 'x', '-y', f'-o{unpacked}', str(installer)], stdout=subprocess.DEVNULL)
    for name in WIN_FILES:
        shutil.copy2(unpacked / name, OUT / name)
    for name in ('LICENSE', 'sbom.spdx.json'):   # the installer's own licence and SBOM, kept as evidence
        shutil.copy2(unpacked / 'doc' / name, OUT / f'installer-{name}')


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    if sys.platform == 'darwin':
        macos()
    elif sys.platform == 'win32':
        windows()
    else:
        raise SystemExit('the desktop app bundles Tesseract on macOS and Windows only')
    add_tessdata()
    exe = OUT / ('tesseract.exe' if os.name == 'nt' else 'tesseract')
    done = subprocess.run([str(exe), '--version'], capture_output=True, text=True, timeout=60)
    first = (done.stdout or done.stderr).splitlines()[:1]
    if done.returncode != 0 or not first or '5.5.6' not in first[0]:
        raise SystemExit(f'bundled tesseract does not run: exit {done.returncode} {first}')
    langs = subprocess.run([str(exe), '--tessdata-dir', str(OUT / 'tessdata'), '--list-langs'], capture_output=True,
                           text=True, timeout=60).stdout.split()
    if not {'eng', 'kor'} <= set(langs):
        raise SystemExit(f'bundled tessdata incomplete: {langs}')
    print(f'bundled {first[0]} with {len(list(OUT.iterdir()))} entries in {OUT}', flush=True)


if __name__ == '__main__':
    main()
