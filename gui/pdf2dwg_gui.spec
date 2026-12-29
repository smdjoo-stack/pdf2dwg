# PyInstaller spec for the PDF -> DWG desktop app (Windows portable folder, macOS .app).
# Build (from the repository root, in a Python 3.12-3.14 environment holding the GUI requirements):
#   python gui/build_app.py            # fetches the RapidOCR models and Tesseract (sha256-checked), then runs this spec
# The app converts in a child process: the same executable started with --engine runs scripts/pdf2dwg.py.
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
MODELS = ROOT / 'build' / 'rapidocr-models'

datas = [(str(ROOT / 'gui' / 'ui' / 'index.html'), 'ui'),
         (str(ROOT / 'LICENSE'), '.'), (str(ROOT / 'THIRD_PARTY.md'), '.'),
         # the converter's own source: its report records the source's SHA-256 (environment facts)
         (str(ROOT / 'scripts' / 'pdf2dwg.py'), '.'),
         # learning: the module (imported by pdf2dwg only when it is used) and the drawings its guard replays
         (str(ROOT / 'scripts' / 'learn.py'), '.'), (str(ROOT / 'learn' / 'guard_set.json'), 'learn')]
datas += [(str(p), 'rapidocr-models') for p in sorted(MODELS.glob('*.onnx'))]
# Tesseract is NOT listed here: PyInstaller would relink its libraries to other packages' copies. build_app.py copies
# build/tesseract/ (already relocated and signed by gui/tesseract_bundle.py) into the finished app instead.
datas += collect_data_files('rapidocr')            # its YAML configs and dictionaries
datas += collect_data_files('ezdxf')
hidden = ['pdf2dwg', 'learn', 'engine'] + collect_submodules('rapidocr') + collect_submodules('skimage.morphology')

a = Analysis([str(ROOT / 'gui' / 'app.py')], pathex=[str(ROOT / 'scripts'), str(ROOT / 'gui')], datas=datas,
             hiddenimports=hidden, excludes=['tkinter', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'matplotlib',
                                             'IPython', 'pytest', 'fitz', 'pymupdf'],
             noarchive=False)
pyz = PYZ(a.pure)
icon = ROOT / 'gui' / ('icon.ico' if sys.platform == 'win32' else 'icon.icns')
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='PDF2DWG', console=False, upx=False,
          icon=str(icon) if icon.is_file() else None)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='PDF2DWG')
if sys.platform == 'darwin':
    app = BUNDLE(coll, name='PDF2DWG.app', icon=str(icon) if icon.is_file() else None,
                 bundle_identifier='io.github.pdf2dwg',
                 info_plist={'CFBundleDisplayName': 'PDF → DWG', 'NSHighResolutionCapable': True,
                             'CFBundleShortVersionString': '1.1.0',
                             'CFBundleDocumentTypes': [{'CFBundleTypeName': 'PDF', 'CFBundleTypeRole': 'Viewer',
                                                        'LSItemContentTypes': ['com.adobe.pdf']}]})
