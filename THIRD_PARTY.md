# Third-party software and data

This repository and the Windows release zip contain only this project's own source files and a generated synthetic demo. They bundle **no** third-party code, binaries or model data. Everything below is installed or downloaded on the user's machine, by `scripts/pdf2dwg.py --setup` (also run by `install.ps1`), by `install.ps1` itself (Tesseract on Windows) or by the user.

This project itself is licensed under the MIT License (see `LICENSE`). The default install contains no AGPL-licensed package. PyMuPDF (AGPL-3.0) is an optional back end that is installed only on explicit request (see the note at the end). Whoever distributes or deploys the tool should still check the terms below.

## How the licences were checked

- Python packages: read from the package metadata (`License`, `License-Expression`, classifiers) and the bundled licence files in an environment created by `--setup` (Python 3.14.8, macOS arm64, 2026-12-24). The default environment (without `--with-pymupdf`) was checked again after PyMuPDF became optional: its complete package list and every package's licence metadata are recorded in `DEFAULT_ENV_LICENSES.txt`, outside the repository; no package declares AGPL. For the current pins the metadata was read again from the environments that `--setup` created on CPython 3.10.22, 3.11.17 and 3.14.8 (macOS arm64, 2026-12-24), which covers all three pin sets.
- Homebrew tools and data (Tesseract, tessdata_fast, LibreDWG, Potrace, uv): read from the local Homebrew formula metadata (`brew info --json=v2`).
- ODA File Converter and AutoCAD: no licence document was checked; see their entries.

## Installed by `--setup` (pinned in `scripts/pdf2dwg.py`)

Some packages have a separate pin for Python 3.10, because no single release has wheels for 3.10 through 3.14.

| Package | Version | Licence (as declared by the package) | Role |
|---|---|---|---|
| pypdfium2 | 5.16.0 (PDFium 161.0.8216.0) | "BSD-3-Clause, Apache-2.0, dependency licenses". The wheel ships the licence texts of PDFium (BSD-style, "The PDFium Authors") and of its bundled libraries (FreeType, HarfBuzz, ICU, libjpeg-turbo, libpng, libtiff, OpenJPEG, LCMS, zlib, abseil and others) under `licenses/BUILD_LICENSES/` | PDF reading and rendering (default `--pdf-backend pdfium`); demo generator and benchmark controls |
| ezdxf | 1.4.5 | MIT | DXF writing, reading and audit |
| opencv-python (OpenCV) | 5.1.0.95 | Wrapper: MIT. OpenCV library in `cv2/`: Apache-2.0. The macOS wheel also bundles FFmpeg and other libraries under LGPL-2.1 / LGPL-3.0 and other terms, listed in its `LICENSE-3RD-PARTY.txt`. | Image processing, line detection |
| scikit-image | 0.26.0 (0.25.2 on 3.10) | BSD-3-Clause | Skeletonization |
| numpy | 2.4.6 (2.2.6 on 3.10) | 2.4.6: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0. 2.2.6: classifier "BSD License" (no SPDX expression) | Arrays |
| scipy | 1.17.1 (1.15.3 on 3.10) | BSD (classifier "BSD License") | Used by scikit-image and the benchmark scorer |
| pillow | 12.3.0 | MIT-CMU | Images |
| networkx | 3.7 / 3.6.1 / 3.4.2 | 3.7 and 3.6.1: BSD-3-Clause. 3.4.2: classifier "BSD License" | Dependency of scikit-image |
| imageio | 2.39.0 (2.38.0 on 3.10) | BSD-2-Clause | Dependency of scikit-image |
| tifffile | 2026.12.12 / 2026.3.3 / 2025.5.10 | BSD-3-Clause | Dependency of scikit-image |
| lazy-loader | 0.6 | BSD-3-Clause | Dependency of scikit-image |
| fonttools | 4.69.1 (4.65.0 on 3.10) | MIT | Dependency of ezdxf |
| pyparsing | 3.3.4 | MIT | Dependency of ezdxf |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | Dependency of scikit-image |
| typing-extensions | 4.16.0 | PSF-2.0 | Dependency of ezdxf |

## RapidOCR (Korean OCR), installed by `--setup` on Python 3.11–3.14 for Windows x64/arm64 and Apple-silicon macOS

Versions pinned in `scripts/pdf2dwg.py` (`RAPID_DEPS`, `RAPID_PACKAGE`); licences read from the installed package metadata (2026-12-25).
`rapidocr` is installed with `--no-deps`, because it asks for `opencv-python-headless`, which would replace the `cv2` of `opencv-python`.

| Package | Version | Licence (as declared) | Role |
|---|---|---|---|
| rapidocr | 3.10.1 | Apache-2.0 | Runs the PaddleOCR models |
| onnxruntime | 1.32.0 | MIT | Model inference |
| flatbuffers | 26.12.11 | Apache-2.0 | Dependency of onnxruntime |
| protobuf | 7.37.1 | BSD-3-Clause | Dependency of onnxruntime |
| pyclipper | 1.4.0 | MIT | Text-box geometry (rapidocr) |
| shapely | 2.2.0 | BSD-3-Clause | Text-box geometry (rapidocr) |
| omegaconf | 2.4.0 | BSD (classifier) | rapidocr configuration |
| pyyaml | 6.0.5 | MIT | rapidocr configuration |
| six | 1.17.0 | MIT | rapidocr |
| tqdm | 4.70.2 | MPL-2.0 AND MIT | rapidocr (model download progress; unused here) |
| colorlog | 6.12.0 | MIT | rapidocr logging |
| requests | 2.34.2 | Apache-2.0 | rapidocr (model download; unused, models are fetched by `--setup`) |
| certifi | 2026.11.20 | MPL-2.0 | Dependency of requests |
| charset-normalizer | 3.5.3 | MIT | Dependency of requests |
| idna | 3.22 | BSD-3-Clause | Dependency of requests |
| urllib3 | 2.8.1 | MIT | Dependency of requests |

Model files, downloaded by `--setup` from `modelscope.cn/models/RapidAI/RapidOCR` (tag v3.10.0) and checked against the SHA-256 pins that rapidocr 3.10.1 itself carries (`RAPID_MODELS` in the script):
`PP-OCRv6_det_small.onnx` (text detection), `ch_ppocr_mobile_v2.0_cls_mobile.onnx` (text direction), `korean_PP-OCRv5_rec_mobile.onnx` (Korean recognition).
They are ONNX conversions of PaddleOCR models. Licence: Apache-2.0, read from the primary sources: the PaddleOCR repository's LICENSE (tag v3.8.0; the same text ships in the app as `licenses/native/PaddleOCR-models-Apache-2.0.txt`), the ModelScope RapidAI/RapidOCR model card at v3.10.0 ("license: Apache License 2.0"; that repository has no LICENSE file), and PaddlePaddle's own model cards for korean_PP-OCRv5_mobile_rec and PP-OCRv6_small_det (apache-2.0).

## Desktop app (`gui/`, built by `gui/build_app.py`)

The source repository contains no third-party code or binaries; `third_party/licenses/native/` holds only licence texts. The **app zips** built by `gui/build_app.py`, which are not in this repository, do contain third-party code: CPython (PSF), every runtime package above, the three RapidOCR model files, the window packages below, and a pinned Tesseract OCR with the libraries it loads and its kor/eng models. Every file of the app and its licence is listed in **`THIRD_PARTY_NOTICES.md`** (generated by `gui/third_party.py` from the built app, which stops the build if any native library has no licence row); each app carries its own copy plus a `licenses/` folder with the texts.

| Package | Version | Licence (as declared) | Role |
|---|---|---|---|
| pywebview | 6.2.1 | BSD-3-Clause | Window (system web view: Edge WebView2 on Windows, WebKit on macOS) |
| proxy-tools | 0.1.0 | MIT | Dependency of pywebview |
| bottle | 0.13.5 | MIT | Dependency of pywebview (its local web server is not started: the page is loaded from a file URL) |
| pythonnet / clr-loader (Windows) | 3.2.1 / 0.3.1 | MIT | WebView2 access |
| pyobjc-core and pyobjc-framework-Cocoa, -Quartz, -WebKit, -security, -UniformTypeIdentifiers (macOS) | 13.1 | MIT | WebKit access |
| PyInstaller (build tool, its bootloader is in the app) | 6.22.3 | GPL-2.0-or-later with the bootloader exception that allows distributing the built app under any licence | Packaging |

Not in the app:
- **ODA File Converter** (proprietary; its terms do not allow bundling). The app uses it when the user has installed it.
- **AutoCAD.**

Inside the app (details, versions and sources in `THIRD_PARTY_NOTICES.md`):
- **Tesseract OCR 5.5.6** and only the libraries it loads (`gui/tesseract_bundle.py`, every download SHA-256 pinned): macOS from Homebrew bottles, Windows from the official installer that `install.ps1` pins. All are Apache-2.0, BSD, MIT, Zlib or similar, except four Windows DLLs used under the LGPL: libiconv, libintl (LGPL-2.1-or-later), libidn2 and libunistring (dual-licensed; LGPL-3.0-or-later chosen). No Tesseract file is under the GPL alone.
- **LGPL dynamic libraries from the Python wheels:** FFmpeg 9.0.2 (opencv-python; an LGPL build without `--enable-gpl`), GEOS (shapely), libquadmath (scipy, macOS). They stay separate, replaceable libraries. `THIRD_PARTY_NOTICES.md` gives the exact source release of each (FFmpeg: `ffmpeg-9.0.2.tar.xz` and the opencv-python / opencv_3rdparty build recipes), how to replace them, and ships the LGPL texts. The exact source archive of every LGPL piece (FFmpeg 9.0.2, GEOS 3.14.1, GCC 13.4.0 for libquadmath; on Windows also libiconv 1.19.1, gettext 1.0, libidn2 2.3.8, libunistring 1.5 and the FFmpeg plug-in's build scripts) is attached to the same GitHub release as the app zips.
- **GPL with a distribution exception:** the GCC runtime (libgfortran, libgcc_s) in scipy and in the OpenBLAS of numpy/scipy (GPL-3.0-or-later WITH GCC-exception-3.1), and the PyInstaller bootloader (GPL-2.0-or-later with its bootloader exception).

## Optional, installed only by `--setup --with-pymupdf` (Windows: `install.bat -WithPyMuPDF`)

| Package | Version | Licence (as declared by the package) | Role |
|---|---|---|---|
| PyMuPDF (`pymupdf`) | 1.28.2 | Dual: GNU AGPL-3.0 or Artifex commercial licence | Optional PDF reading and rendering (`--pdf-backend pymupdf`). Not needed by anything else in this repository. |

Removed from the earlier package because nothing here imports them: pymupdf-layout, pymupdf4llm, tabulate, psutil (onnxruntime, pyyaml, protobuf and flatbuffers are back, as RapidOCR requirements; see the RapidOCR section above). They were requirements of PyMuPDF 2.x only. PyMuPDF 1.28.2 has no dependencies.

## Downloaded by `--setup` (OCR model data)

| Data | Source | Licence | Integrity |
|---|---|---|---|
| `eng.traineddata`, `kor.traineddata` | `tesseract-ocr/tessdata_fast`, tag 4.1.0, from `raw.githubusercontent.com` | Apache-2.0 (Homebrew formula `tesseract-lang` 4.1.0, which packages the same repository and tag) | SHA-256 pinned in `scripts/pdf2dwg.py`; the download is rejected on mismatch |

The model files are stored in the user cache folder and are never committed to this repository.

## Downloaded and installed by `install.ps1` on Windows (pinned, not bundled)

| Software | Version and source | Licence | Integrity |
|---|---|---|---|
| Tesseract OCR for Windows (64-bit installer) | 5.5.6, `tesseract-ocr-w64-setup-5.5.6.20261219.exe` from the official release https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.6 | Tesseract itself: Apache-2.0 (the release's SPDX document, `tesseract-ocr-w64-setup-5.5.6.20261219.spdx.json`, SHA-256 a6c07334b7b1c1ace36bf34e449d35eb6425d49f344f92d506df080050ed9bc7, declares "Apache-2.0"). The installer also contains 47 other components. Their declared licences include MIT, BSD-2/3-Clause, Zlib, ICU and libtiff, and also LGPL-2.1-or-later (for example pango, fribidi, libiconv), LGPL-3.0-or-later/GPL (for example libidn2, libunistring) and "GPL-3.0-or-later AND LGPL-2.1-or-later" (gettext-runtime). | SHA-256 094084a2c183be3b2d834ae5e15a942ebb85695ea164b1364e50d650c931d7e8, pinned in `install.ps1` (equal to the digest GitHub reports for the release asset); the file is deleted and nothing is installed on mismatch |

Because of those GPL/LGPL components this project does **not** redistribute the installer: it is downloaded from the official release on the user's PC. Tesseract is called only as an external program (the scan image goes in on standard input); nothing is linked. `install.bat -NoTesseract` skips it. (The Windows desktop app is different: it carries only the 31 files Tesseract loads, taken from this installer, none of them GPL-only; see `THIRD_PARTY_NOTICES.md`.)

Tried and **not** shipped: Real-ESRGAN ncnn Vulkan (BSD-3-Clause, release v0.2.5.0) was measured as an optional image-upscaling step and rejected (no bench gain; see README). Nothing of it is in the repository or the zip.

## Installed by the user (not bundled, not downloaded by this tool)

| Tool | Licence | How it is used |
|---|---|---|
| Tesseract OCR (`tesseract`) on macOS and Linux | Apache-2.0 (Homebrew formula `tesseract`) | Called as an external program for OCR. Needed unless `--no-ocr` is used. On Windows see the pinned install above; a Tesseract the user installed elsewhere is used only with `-NoTesseract` or when the pinned copy is missing. |
| AutoCAD (Autodesk) | Proprietary, licensed by Autodesk to the user | Optional. When installed on Windows, its `accoreconsole.exe` is called as an external program to save the DWG. Never bundled. |
| ODA File Converter (Open Design Alliance) | Proprietary. ODA offers it as a free download from its website; the app shows "(C) 2002-2026, Open Design Alliance". Its licence terms were **not** reviewed for this package. Read ODA's terms before use. | Optional. Called as an external program to write DWG and read it back. Never bundled or redistributed here. The GitHub workflow installs it only when started by hand with `try_oda`. |
| GNU LibreDWG (`dxf2dwg`, `dwg2dxf`) | GPL-3.0-or-later (Homebrew formula `libredwg`) | Optional. Called only as an external command-line tool to write DWG and to decode it for verification. Not linked or imported. |
| Potrace | GPL-2.0-or-later (Homebrew formula `potrace`) | Optional. Only `bench/make_controls.py --potrace` calls it, as an external command, to build a baseline. |
| uv | Apache-2.0 OR MIT (Homebrew formula `uv`) | Optional. Creates the runtime environment during `--setup` when it is on PATH; otherwise `python -m venv` and pip are used. |

Without any DWG writer (AutoCAD, ODA File Converter or LibreDWG) the converter writes DXF only and says so.

## Note on PyMuPDF (AGPL-3.0)

PyMuPDF is offered under the GNU AGPL-3.0 or a commercial licence from Artifex. Using it under the AGPL has obligations that may affect the licence choice for this project and any network service built on it.

PyMuPDF is **not** part of the default install. `--setup` and `install.bat` do not install it, and the default back end is `--pdf-backend pdfium` (pypdfium2). PyMuPDF is installed only when you ask for it with `--setup --with-pymupdf` (Windows: `install.bat -WithPyMuPDF`), and the converter imports it only with `--pdf-backend pymupdf`. Without that install, `--pdf-backend pymupdf` stops with exit code 2 and the install hint. `demo/generate.py` and `bench/make_controls.py` use pypdfium2 and do not import PyMuPDF. If you install the optional back end, that environment is subject to PyMuPDF's AGPL-3.0 (or a commercial licence from Artifex). A measured comparison of the two back ends is kept next to the repository in `BACKEND_COMPARISON.md`.

This note is not legal advice.
