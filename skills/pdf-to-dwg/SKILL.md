---
name: pdf-to-dwg
description: Convert a local vector or scanned PDF drawing, or a plan image (PNG/JPG/TIFF), to editable DXF and DWG, and verify the result, scale, layers and OCR. Use when asked to turn a PDF drawing, scanned floor plan or plan photo into CAD files.
---

# PDF to DWG

The converter is `scripts/pdf2dwg.py` at the root of this plugin (two folders above this file). Below, `PDF2DWG` stands for its absolute path, for example `"${CLAUDE_PLUGIN_ROOT}/scripts/pdf2dwg.py"` when that variable is set, or the path inside the cloned repository otherwise.

1. Inspect the PDF with `pdfimages -list`, `pdffonts`, and a page preview. Use path extraction for vector PDFs and raster vectorization for scans. A scanned page may have a few incidental vector paths. For a mixed page, inspect the outputs of explicit `--mode vector` or `--mode raster` if auto selection omits material.
2. Run the local converter with a new output path. It runs inside its own Python environment under the user cache folder (`$XDG_CACHE_HOME/pdf2dwg` or `~/.cache/pdf2dwg`; `%LOCALAPPDATA%\pdf2dwg` on Windows), with Korean/English OCR data. A new install needs one setup command. Setup needs Python 3.10–3.14 (3.11–3.14 on macOS); it uses uv when present, otherwise `python -m venv` and pip. It downloads the pinned packages and the SHA-256-checked OCR models. Once setup succeeds, conversion runs locally. `--check` lists missing tools. On Windows, `install.bat` does the setup and `pdf2dwg.bat` wraps the converter.

```sh
python3 "$PDF2DWG" --setup
python3 "$PDF2DWG" --check
python3 "$PDF2DWG" "/absolute/input.pdf" --out-dir "/absolute/output"
```

   Use `--page N` for one page. For a vector plot the scale is measured from the dimensions; check `scale_source`, `scale_ratio` and `warnings` in the JSON, and supply the known `--paper-scale` denominator when `scale_source` is `paper`. Use `--mm-per-pixel` at the chosen `--dpi` if independent measurement establishes a uniform scan scale. The scan path can derive separate x/y calibration from OCR witness marks. Read the JSON metadata and validate each axis against marked dimensions before relying on scale. `--no-ocr` deliberately excludes recognized labels and OCR calibration. DWG output needs one writer installed by the user. `--dwg-engine auto` tries AutoCAD's `accoreconsole.exe` (Windows, untested), then ODA File Converter, then GNU LibreDWG (`dxf2dwg`/`dwg2dxf`). Without any of them only DXF is written. OCR needs the `tesseract` command. PDFs are read with pypdfium2 (`--pdf-backend pdfium`, the default). PyMuPDF (AGPL-3.0) is optional: install it with `--setup --with-pymupdf` and select it with `--pdf-backend pymupdf`; the two gave the same vector geometry in testing. Converted text uses the `PDF_OCR` style with `malgun.ttf` (Windows' Korean font; `--text-font` changes it). The Korean template is applied automatically when AutoCAD writes the DWG. When OCR cannot measure a scan's scale and no `--paper-scale`/`--mm-per-pixel` is given, the converter stops with exit code 4 and writes nothing; `--allow-unverified-scale` writes it at an assumed 1:100 (still exit 4, `scale_verified: false`). The JSON `environment` block records OS, package, PDFium and Tesseract versions and OCR model hashes. Exit codes: 0 ok, 1 conversion error, 2 usage or missing tool, 3 setup missing, 4 scale not measured.
3. Optionally pass `--template /absolute/settings.dxf`, a local DWG, or `--template korean-autocad`. The last one gives the `Standard` style the Korean font too (default `malgun.ttf`; SHX via `--korean-font`/`--korean-bigfont`, unverified). The converter imports layer, text-style and dimension-style settings, plus explicitly named closed paperspace `TITLE_FRAME` or `SHEET_BORDER` polylines. Source modelspace objects are never imported. Verify the intended fonts, dimstyles and frame in the output viewer.
4. Verify the DXF and independently decode the DWG. The JSON records conversion mode, inferred scale, entity count and reader audit. Open the DXF in a CAD viewer such as LibreCAD, use **View → Auto Zoom**, check that the plan is editable, and compare it to the input at wall corners, openings and dimension marks. Spot-check two known spans in each axis. Give the user the DXF, DWG, JSON, and any visualization or benchmark requested.

## Limits

Scanned output is an editable tracing draft. It can contain gaps, duplicate-looking edges, letter outlines and low-confidence OCR labels. `POSSIBLE_WALL_EDGE` is a geometric hypothesis. Check wall topology, doors, stairs, room names, and real dimensions manually. Numbers on `DIM_TEXT` are editable text and carry no associative dimension geometry. The converter creates no native DIMENSION, INSERT (block) or HATCH entities. Korean font substitution and scale need viewer verification. Treat the fallback nominal paper scale as unverified.

For measured results and repeatable evaluation, see the repository `README.md` and `bench/`. Reference geometry used for scoring belongs to the scorer only. Do not use it as conversion input or as a library of shapes.
