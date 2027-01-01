# pdf2dwg: notes for Claude Code

This folder is the source of a local converter: PDF or scanned drawing in, editable DXF/DWG out. How it is used:

1. **The user converts in the PDF2DWG window**, opened from this folder. Results land next to the original.
2. **You look at the result and change the program**, so that the next conversion in the window is better.

The user is usually not a programmer: answer in their language, run the commands yourself, explain in plain words.

## Install

"Install this" means the source install below, not the release app that the README starts with: changes made here do not reach that app. Ask before installing system programs (Python, Tesseract, a DWG writer) and say what each is for.

**Mac**
1. Python 3.12-3.14, or `uv`. Apple's own `python3` is 3.9: too old alone, fine when `uv` is installed. Otherwise `brew install python` or python.org.
2. Tesseract (reads text in scans): `brew install tesseract`. **`tesseract --version` must say 5.5.6 or newer, otherwise `brew upgrade tesseract`.** With 5.5.3 some scans fail after minutes ("timed out after 180 seconds"). `--check` prints a `[WARNING]` for an older version, but still exits 0.
3. A DWG writer, or only DXF is made: ODA File Converter (free, the user accepts its terms; it may appear for a moment while converting) or `brew install libredwg` (no window).
4. `python3 scripts/pdf2dwg.py --setup`, then `python3 scripts/pdf2dwg.py --check` (must exit 0, without a `[WARNING]`).
5. `./open-window.command --prepare` downloads the window parts.

**Windows** (the setup is tested on GitHub's Windows machines; steps 4 and 5 and a real PC are not tested yet)
1. Python 3.12-3.14: `winget install Python.Python.3.12` or python.org.
2. In PowerShell: `$env:PDF2DWG_NO_PAUSE='1'; .\install.bat`. Without that variable it waits for a key and your command hangs. It also installs Tesseract 5.5.6; Windows may ask the user for permission.
3. DWG writer: AutoCAD if present, else `winget install --id ODA.ODAFileConverter` (the user accepts its terms).
4. `.\pdf2dwg.bat --check`
5. `.\open-window.bat --prepare`

Setup downloads about 155 MB and keeps about 450 MB in `~/.cache/pdf2dwg` or `%LOCALAPPDATA%\pdf2dwg`, not in this folder.

## Open the window

The user double-clicks `open-window.command` (Mac) or `open-window.bat` (Windows) in this folder. You may start it for them when they ask; run it in the background, it ends when the window is closed.

`plan.pdf` gives `plan.dxf`, `plan.dwg` and `plan.json` in the same folder; the next conversion gives `plan (2).…`. Each conversion starts the converter afresh, so a change in `scripts/` counts from the next conversion. After a change in `gui/`, the window must be closed and opened again.

## "결과를 보고 고쳐줘": look at a result, change the program

```sh
PY="${XDG_CACHE_HOME:-$HOME/.cache}/pdf2dwg/venv/bin/python"    # Windows: %LOCALAPPDATA%\pdf2dwg\venv\Scripts\python.exe -X utf8
```

1. **Read the result.** The `.json` next to the DXF/DWG: `source` (the original), `mode` (scan or vector), `scale_source`, `warnings`, text counts. No `.json` means the conversion stopped.
2. **Look at it.** Say that you will open the drawing (see Privacy), then make pictures in a temporary folder and view them. `--zoom 0 0 0.5 0.5` shows the top left quarter.
   `"$PY" scripts/show_result.py "/path/plan.json" --out-dir "$(mktemp -d)"`
   It writes the input page, the result and, for a scan, an overlay (red: missing in the result, blue: added by it).
3. **Agree on the defect** with the user, in one sentence.
4. **Find the cause** in `scripts/pdf2dwg.py`. Scans: `read_labels` (text), `extracted_polylines` (lines), `axis_calibration` (scale), `raster_page` (all together). Fix the general cause. Never write in this drawing's own words, coordinates or file name.
5. **Change it** on a branch: `git status` must be clean, then `git switch -c my-changes` (later: `git switch my-changes`). Smallest change that does the job.
6. **Convert the same file again** into a temporary folder (`"$PY" scripts/pdf2dwg.py FILE --out-dir TMP --dwg-engine none`), make the pictures again and compare.
7. **Run all checks** below. Never weaken or skip a test.
8. **Commit** on the branch. If git has no name set, set a placeholder for this folder only (`git config user.name`, `user.email`).
9. **Tell the user** what changed and ask them to convert again in the window.

Fix the result file itself only when the user asks for that; save it under a new name.

### Checks after every change

```sh
"$PY" scripts/test_room_names.py
"$PY" scripts/test_tesseract_version.py
"$PY" scripts/test_learn.py
"$PY" scripts/test_vector_fix.py
"$PY" scripts/test_learn_e2e.py        # the long one: about 10 minutes; the others take seconds
OUT=$(mktemp -d)                       # bench: convert the demo and score it
"$PY" scripts/pdf2dwg.py demo/plan.pdf --out-dir "$OUT" --dwg-engine none
"$PY" bench/score.py "$OUT/plan.dxf" --reference demo/reference.dxf --evidence "$OUT/score.json"
```

Every test must exit 0. Run the bench before and after: no score may get worse. The long test can run in the background, but do not edit the source while it runs. If `gui/` changed, also run `gui/test_*.py`.

## Undo

- Not committed: look with `git diff`, then `git restore <file>`.
- Committed: `git revert <commit>`.
- The original program: `git switch main`; the user's branch stays.
- Never `git reset --hard` or `git clean`: they can delete the user's files.

## Get a new version

`git switch main`, `git pull --ff-only`, run setup and `--prepare` again (Windows: `install.bat`), then `git switch my-changes`, `git merge main`, all checks. Explain a conflict to the user before resolving it.

## Privacy

- The converter works on this computer only. What you open yourself (a PDF, a picture of it, its texts, the JSON) is sent to Claude for processing. Tell the user before you open a drawing.
- Drawings, results and pictures of them stay local: never commit them. Keep them outside this folder, or in `outputs/`, which git ignores.
- `demo/reference.dxf` and other reference files are for scoring only, never a source of shapes, words or rules.
- Do not push, open a pull request or post an issue unless the user asks. Issues are public.
