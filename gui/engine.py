"""Runs the pdf2dwg converter for the GUI: one conversion at a time, in a child process, with progress and
plain-language errors (Korean and English) that say what to do next."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

HERE = Path(__file__).resolve().parent
FROZEN = bool(getattr(sys, 'frozen', False))
SCRIPT = (Path(getattr(sys, '_MEIPASS', HERE)) / 'pdf2dwg.py') if FROZEN else HERE.parent / 'scripts' / 'pdf2dwg.py'
EXIT_SCALE_UNVERIFIED = 4
ODA_URL = 'https://www.opendesign.com/guestfiles/oda_file_converter'

STAGES = {   # converter stage -> (Korean, English)
    'page': ('도면을 읽는 중', 'Reading the drawing'),
    'ocr': ('글자와 치수를 읽는 중', 'Reading text and dimensions'),
    'lines': ('선을 따라 그리는 중', 'Tracing lines'),
    'save': ('DXF로 저장하는 중', 'Saving DXF'),
    'dwg': ('DWG로 바꾸는 중', 'Converting to DWG'),
    'done': ('끝났습니다', 'Done'),
}


def command(args):
    """Command line that runs the converter: the packaged app runs itself with --engine, a source checkout runs
    the script with the current Python (the script then switches to its own runtime)."""
    if FROZEN:
        return [sys.executable, '--engine', *args]
    return [sys.executable, str(SCRIPT), *args]


def dwg_writer_available():
    """True when the converter would find a DWG writer (AutoCAD, ODA File Converter or LibreDWG)."""
    try:
        out = subprocess.run(command(['--check']), capture_output=True, text=True, timeout=120,
                             **_hidden()).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(re.search(r'\[OK\] DWG writer', out))


def _hidden():
    if os.name == 'nt':
        return {'creationflags': 0x08000000}   # CREATE_NO_WINDOW: no black console window behind the GUI
    return {}


def free_stem(folder, stem):
    """Output name that does not overwrite anything: plan, plan (2), plan (3) ..."""
    candidate, n = stem, 1
    while any((folder / f'{candidate}{ext}').exists() for ext in ('.dxf', '.dwg', '.json')):
        n += 1
        candidate = f'{stem} ({n})'
    return candidate


def build_args(pdf, options):
    pdf = Path(pdf)
    out_dir = Path(options.get('out_dir') or pdf.parent)
    stem = free_stem(out_dir, pdf.stem)
    args = [str(pdf), '--out-dir', str(out_dir), '--stem', stem]
    scale = options.get('scale', 'auto')
    if scale == 'assume100':
        args.append('--allow-unverified-scale')
    elif scale not in (None, '', 'auto'):
        args += ['--paper-scale', str(float(scale))]
    if options.get('layers') == 'single':
        args += ['--layers', 'single']
    if not options.get('dwg', True):
        args += ['--dwg-engine', 'none']
    return args, out_dir, stem


def explain(code, stderr, lang):
    """(title, what to do) for a failed conversion, in the chosen language."""
    ko = lang == 'ko'
    text = stderr or ''
    if code == EXIT_SCALE_UNVERIFIED:
        return (('축척을 확인하지 못했습니다', '도면에서 치수 두 개를 읽어 축척을 재는데, 이번 도면에서는 읽지 못했습니다. '
                 '아래 [축척 고르기]에서 도면의 축척(예: 1:100)을 고르고 다시 변환하세요. 축척을 모르면 '
                 '"모름 — 1:100으로 가정"을 고르고, CAD에서 길이를 아는 두 점으로 크기를 맞추세요.') if ko else
                ('The scale could not be measured', 'The scale is measured from two dimensions on the drawing, and '
                 'none could be read here. Choose the drawing scale (e.g. 1:100) under [Choose scale] and convert '
                 'again. If you do not know it, choose "Unknown — assume 1:100" and fix the size in CAD with two '
                 'points of known distance.'))
    if 'encrypted PDF' in text:
        return (('암호가 걸린 PDF입니다', 'PDF 보기 프로그램에서 암호를 풀어 새로 저장한 뒤, 그 파일을 넣어 주세요.') if ko else
                ('The PDF is encrypted', 'Open it in a PDF viewer, remove the protection, save a copy and '
                 'use that copy.'))
    if 'No editable drawing entities' in text:
        return (('도면에서 선을 찾지 못했습니다', '빈 페이지이거나, 스캔이 너무 흐리거나 작을 수 있습니다. 300dpi 이상으로 '
                 '다시 스캔해 보세요.') if ko else
                ('No drawing lines were found', 'The page may be empty, or the scan too faint or too small. Try a '
                 'scan at 300 dpi or more.'))
    if 'cannot read image' in text or 'Failed to load' in text or 'Data format error' in text:
        return (('파일을 열 수 없습니다', 'PDF 또는 그림 파일(PNG, JPG, TIFF)인지 확인하세요. 파일이 손상되었을 수도 '
                 '있습니다.') if ko else
                ('The file cannot be opened', 'Check that it is a PDF or an image (PNG, JPG, TIFF). The file may be '
                 'damaged.'))
    if 'Tesseract OCR not found' in text:
        return (('글자 인식 프로그램이 없습니다', '설치 프로그램을 다시 실행하거나, 고급 설정에서 글자 인식 없이 변환하세요.')
                if ko else ('The text recogniser is missing', 'Run the installer again.'))
    if 'Permission denied' in text or 'PermissionError' in text:
        return (('저장할 수 없습니다', '저장 폴더에 쓸 권한이 없습니다. [저장 위치]에서 다른 폴더(예: 문서)를 고르세요.') if ko
                else ('Cannot save', 'No permission to write to the output folder. Choose another folder.'))
    last = [line for line in text.splitlines() if line.strip() and not line.startswith('@@')][-3:]
    detail = ' / '.join(last)[-400:]
    return (('변환하지 못했습니다', f'문제 내용: {detail}') if ko else ('Conversion failed', f'Details: {detail}'))


class Job:
    """One conversion. on_progress(percent, stage_text); on_done(result dict)."""

    def __init__(self, pdf, options, lang, on_progress, on_done):
        self.pdf, self.options, self.lang = pdf, options, lang
        self.on_progress, self.on_done = on_progress, on_done
        self.proc = None
        self.cancelled = False

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def cancel(self):
        self.cancelled = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()

    def _run(self):
        args, out_dir, stem = build_args(self.pdf, self.options)
        env = {**os.environ, 'PDF2DWG_PROGRESS': '1', 'PYTHONIOENCODING': 'utf-8'}
        lines = []
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            self.proc = subprocess.Popen(command(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                         encoding='utf-8', errors='replace', env=env, **_hidden())
            def read_out():
                lines.append(self.proc.stdout.read())
            reader = threading.Thread(target=read_out, daemon=True)
            reader.start()
            for line in self.proc.stderr:
                lines.append(line)
                m = re.match(r'@@progress (\d+) (\w+)(?: (\d+)/(\d+))?', line)
                if m:
                    ko, en = STAGES.get(m.group(2), (m.group(2), m.group(2)))
                    label = ko if self.lang == 'ko' else en
                    if m.group(3) and m.group(4) != '1':
                        label += f' ({m.group(3)}/{m.group(4)}{"쪽" if self.lang == "ko" else ""})'
                    self.on_progress(int(m.group(1)), label)
            code = self.proc.wait()
            reader.join(timeout=5)
        except OSError as exc:
            self.on_done({'ok': False, 'title': '실행하지 못했습니다' if self.lang == 'ko' else 'Could not start',
                          'detail': str(exc)})
            return
        stderr = ''.join(line for line in lines if line)
        if self.cancelled:
            self.on_done({'ok': False, 'cancelled': True,
                          'title': '취소했습니다' if self.lang == 'ko' else 'Cancelled', 'detail': ''})
            return
        dxf, dwg, report = out_dir / f'{stem}.dxf', out_dir / f'{stem}.dwg', out_dir / f'{stem}.json'
        info = {}
        if report.is_file():
            try:
                info = json.loads(report.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                info = {}
        pages = info.get('pages') or []
        scale_unverified = any(p.get('scale_verified') is False for p in pages)
        finished = dxf.is_file() and report.is_file()
        result = {'ok': finished and (code in (0, EXIT_SCALE_UNVERIFIED) or 'no DWG was written' in stderr),
                  'code': code, 'folder': str(out_dir), 'dxf': str(dxf) if dxf.is_file() else None,
                  'dwg': str(dwg) if dwg.is_file() else None, 'pages': len(pages),
                  'entities': sum(p.get('entities', 0) for p in pages),
                  'mode': sorted({p.get('mode') for p in pages if p.get('mode')}),
                  'scale_unverified': scale_unverified}
        if not result['ok']:
            result['title'], result['detail'] = explain(code, stderr, self.lang)
            result['scale_problem'] = code == EXIT_SCALE_UNVERIFIED
        else:
            notes = []
            if not result['dwg']:
                notes.append('dwg_missing')
            if scale_unverified:
                notes.append('scale_assumed')
            result['notes'] = notes
        self.on_done(result)


def open_folder(path):
    path = str(path)
    if sys.platform == 'darwin':
        subprocess.Popen(['open', path])
    elif os.name == 'nt':
        os.startfile(path)   # noqa: S606 - opens Explorer on the result folder
    else:
        subprocess.Popen(['xdg-open', path])


def reveal(path):
    """Open the folder with the file selected."""
    path = str(path)
    if sys.platform == 'darwin':
        subprocess.Popen(['open', '-R', path])
    elif os.name == 'nt':
        subprocess.Popen(['explorer', '/select,', path])
    else:
        open_folder(Path(path).parent)
