# pdf-to-dwg

[한국어](#한국어) · [English](#english)

---

## 한국어

### 처음 쓰는 분께 — 프로그램으로 바로 쓰기 (설치 없음, 명령어 없음)

<img src="docs/screenshots/light-ko-start.png" width="420" alt="PDF → DWG 변환 첫 화면">

1. GitHub의 **Releases** 페이지에서 내 컴퓨터에 맞는 파일을 받습니다.
   - Windows 10·11 (64비트): `PDF2DWG-windows-x64.zip`
   - Mac (Apple 칩, M1 이후): `PDF2DWG-macos-arm64.zip`
2. 받은 zip을 풉니다(더블클릭). Python 같은 다른 프로그램은 필요 없습니다.
   - Windows: 풀린 `PDF2DWG` 폴더를 원하는 곳(예: 문서)에 두고 `PDF2DWG.exe`를 실행합니다. "Windows의 PC 보호" 창이 뜨면 **추가 정보 → 실행**을 누릅니다(서명하지 않은 프로그램이라 뜨는 창입니다).
   - Mac: `PDF2DWG.app`을 '응용 프로그램' 폴더로 옮깁니다. 이 앱은 Apple의 확인(공증)을 받지 않았으므로, 처음 한 번은 아래 순서로 열어야 합니다(macOS 15 Sequoia부터는 예전 방법인 Control-클릭(오른쪽 클릭) → 열기로는 열리지 않습니다).
     1. `PDF2DWG.app`을 더블클릭합니다. macOS가 앱을 열지 못하게 막는 경고 창이 뜨면 그 창을 닫습니다.
     2. Apple 메뉴 > **시스템 설정**을 선택한 다음, 사이드바에서 **개인정보 보호 및 보안**을 클릭합니다(아래로 스크롤해야 할 수 있습니다).
     3. 아래로 스크롤하여 **보안**으로 이동한 다음, **그래도 열기**를 클릭합니다. 이 버튼은 앱을 열려고 한 뒤 약 1시간 동안만 보입니다.
     4. 경고 창이 다시 나타나면 **열기**를 클릭합니다.
     5. 로그인 암호(Mac을 켤 때 쓰는 암호)를 입력한 다음 **확인**을 클릭합니다. 다음부터는 그냥 더블클릭하면 열립니다.

     근거: Apple 지원 [Mac에서 앱 안전하게 열기](https://support.apple.com/ko-kr/102445), [알 수 없는 개발자의 Mac 앱 열기](https://support.apple.com/ko-kr/guide/mac-help/mh40616/mac), [macOS Sequoia 변경 안내(영문)](https://developer.apple.com/news/?id=saqachfa).
3. 창에 PDF나 도면 그림(PNG·JPG·TIFF)을 **끌어 놓거나**, 상자를 눌러 파일을 고릅니다.
4. 큰 **DWG로 변환** 버튼을 누릅니다. 진행 막대가 끝나면 **결과 폴더 열기**를 누릅니다. 결과는 원본과 같은 폴더에 `원본이름.dwg`·`.dxf`로 저장되고, 같은 이름이 있으면 `(2)`를 붙여 덮어쓰지 않습니다.

<img src="docs/screenshots/light-ko-done.png" width="420" alt="변환을 마친 화면">

**자주 묻는 것**

- **"축척을 확인하지 못했습니다"가 떠요.** 스캔 도면은 도면에 적힌 치수 두 개를 읽어 축척을 잽니다. 못 읽으면 결과를 만들지 않고 멈춥니다(틀린 크기의 도면을 만들지 않으려고). **축척 고르기**를 눌러 도면의 축척(예: 1:100)을 고르고 다시 변환하세요. 모르면 "모름 — 1:100으로 가정"을 고르고, CAD에서 길이를 아는 두 점으로 크기를 맞추세요.
- **DXF만 생기고 DWG가 없어요.** DWG를 쓰려면 DWG 변환기가 필요합니다. 무료 [ODA File Converter](https://www.opendesign.com/guestfiles/oda_file_converter)를 설치하고 다시 변환하면 DWG도 생깁니다(AutoCAD가 깔려 있으면 그것을 씁니다). DXF는 AutoCAD에서 그대로 열립니다. ODA 프로그램은 이용 조건상 이 프로그램에 넣어 배포하지 않습니다.
- **Windows에서 창이 안 떠요.** 화면 표시에 Microsoft Edge WebView2를 씁니다. Windows 11과 대부분의 Windows 10에는 이미 들어 있습니다. 없으면 [WebView2 런타임](https://developer.microsoft.com/microsoft-edge/webview2/)을 설치하세요.
- **결과가 완벽한가요?** 아닙니다. 스캔 도면은 '따라 그린 초안'입니다. 방 이름·치수는 확인하고 고쳐야 합니다. 벡터 PDF(CAD에서 내보낸 PDF)는 선·원·호와 레이어가 거의 그대로 옮겨집니다.
- **파일이 밖으로 나가나요?** 아니요. 모든 변환은 내 컴퓨터 안에서만 합니다.
- **고급 설정**(접혀 있음): 축척, 레이어 나누기(PDF 레이어·색깔별 / 한 레이어), 저장 위치, 만들 파일(DWG+DXF / DXF만). 보통은 그대로 두면 됩니다. 화면 오른쪽 위에서 한국어/English를 바꿀 수 있습니다.

### 의견 보내기

써 보신 느낌을 알려 주세요: **[의견 보내기](https://github.com/smdjoo-stack/pdf2dwg/issues/new?template=feedback.yml)**. 잘된 점도, 안 된 점도 좋습니다. 무료 GitHub 계정이 필요합니다. 올린 글은 누구나 볼 수 있으니 **회사·고객의 비공개 도면이나 개인정보는 올리지 마세요.**

### 1.1 판에서 좋아진 점 (같은 시험 도면 18개로 측정, 나빠진 항목 없음)

- **벡터 PDF:** PDF의 레이어(또는 색)대로 레이어를 나누고, 원·호를 진짜 CIRCLE·ARC로, 이어진 선을 하나의 폴리라인으로 만듭니다. 선 굵기와 색도 옮깁니다.
- **스캔 한글:** 한국어 글자 인식기를 PaddleOCR(PP-OCRv5 한국어, RapidOCR)로 바꾸고 Tesseract로 빈 곳을 채웁니다(프로그램판에는 고정 버전 Tesseract 5.5.6이 들어 있어 따로 설치할 것이 없습니다). 실제 스캔 평면도에서 한글 방 이름 정답률이 4.8% → 28.6%, 맞게 읽은 치수 16 → 18개로 늘었습니다. 측정 방법과 전체 숫자는 BENCH.md에 있습니다.

아래부터는 명령줄 도구, AutoCAD 명령, 측정 기록 등 **더 알고 싶은 분을 위한 설명**입니다.

PDF 도면(벡터 PDF 또는 스캔한 평면도)과 평면도 이미지(PNG·JPG·TIFF)를 내 컴퓨터 안에서 **편집 가능한 DXF와 DWG**로 바꾸는 도구입니다. 클라우드로 아무것도 보내지 않습니다. Windows용 설치 스크립트, 단독 명령줄 도구, AutoCAD 명령(`PDF2DWG`), Claude Code 플러그인(스킬 `pdf-to-dwg`)으로 쓸 수 있습니다.

**결과물은 '따라 그린 초안'입니다.** 스캔 도면에서는 선과 글자를 상당 부분 되살리지만, 방 이름·치수·축척은 사람이 확인하고 고쳐야 합니다. 아래 "실측 한계"를 먼저 읽어 주세요.

**시험 범위:**

- **시험함:** macOS 27(Apple Silicon)에서 직접 실행했습니다. GitHub의 Windows 실행기(windows-latest)와 macOS 실행기(macos-latest)에서도 매번 실행합니다. 두 실행기는 같은 입력 5개(데모 스캔, 벡터 데모, 데모를 124·248·372 dpi로 찍은 이미지)를 변환합니다. 결과가 정해 둔 허용 범위 안에서 같아야 통과합니다. Windows 실행기에서는 설치 파일 `install.bat`(Tesseract 고정 버전 설치 포함), 릴리스 zip을 새 사용자 폴더에 설치하는 과정, 한글·공백이 들어간 출력 폴더도 확인합니다. 실행 기록은 아래 "Windows 판 변경 내역" 첫머리와 GitHub의 Actions 탭에 있습니다.
- **시험하지 않음:**
  - **AutoCAD 연동 전부.** `accoreconsole`로 DWG 저장하기, `PDF2DWG`·`PDF2DWGSCALE` 명령, AutoCAD에서 맑은 고딕으로 한글이 보이는지가 여기에 들어갑니다. 이 도구를 만든 Mac에도, GitHub 실행기에도 AutoCAD가 없습니다.
  - **사람이 쓰는 실제 Windows PC.** 사용자 계정 컨트롤(UAC) 허락 창, 회사 보안 프로그램 같은 환경이 여기에 들어갑니다.
  - **Linux.**

### Windows 판 변경 내역 (2026-12-24)

CI 실행 기록(비교 70개 항목 모두 허용 범위 안, 두 운영체제의 zip SHA-256 동일): 이 저장소 Actions 탭의 실행 번호 51614548948 (워크플로 windows-and-macos)

다른 컴퓨터(Windows + AutoCAD)에서 변환하면 "선이 빠지거나 지저분하고, 한글이 깨지거나 없고, 크기·축척이 다르다"는 문제가 보고되었습니다. 원인으로 확인했거나 가능성이 큰 것을 고쳤습니다.

| 문제 | 원인 | 고친 것 |
|---|---|---|
| 한글이 깨짐 | 글자 스타일 글꼴이 `NotoSansCJK-Regular.ttc`였는데, 이 글꼴은 Windows에 없습니다. 벡터 PDF의 글자는 한글을 그리지 못하는 `Standard` 스타일에 들어갔습니다. | 모든 글자를 `PDF_OCR` 스타일에 넣고, 그 글꼴을 Windows 기본 한글 글꼴인 맑은 고딕(`malgun.ttf`)으로 바꿨습니다(`--text-font`로 바꿀 수 있음). AutoCAD가 DWG를 저장할 때는 `Standard` 스타일도 맑은 고딕이 되게 템플릿을 자동으로 켭니다. **AutoCAD 화면에서는 확인하지 못했습니다.** |
| 한글·치수 글자가 없음, 선이 지저분함 | 예전 `install.bat`은 Tesseract OCR을 설치하지 않았습니다. 사용자가 따로 깐 버전(또는 미설치)에 따라 글자 인식이 달라졌습니다. 글자를 못 읽으면 글자 획이 선으로 남습니다. | `install.bat`이 공식 Tesseract 5.5.6(SHA-256 확인)을 `%LOCALAPPDATA%\pdf2dwg\tesseract`에 설치하고, 변환기는 이 고정본을 먼저 씁니다. |
| 크기·축척이 틀림 | OCR이 치수를 못 읽으면 1:100 종이라고 **조용히 가정**했습니다. | 이제는 멈추고 이유를 알려 줍니다(종료 코드 4). `--paper-scale`이나 `--mm-per-pixel`로 축척을 주거나, `--allow-unverified-scale`로 가정한 축척 그대로 쓰게 할 수 있습니다. AutoCAD 명령 `PDF2DWG`는 이 경우 도면을 연 뒤 `PDF2DWGSCALE`(두 점을 찍고 실제 길이 입력)로 고치라고 알립니다. |
| 컴퓨터마다 결과 비교가 어려움 | 어떤 환경에서 만들었는지 기록이 없었습니다. | 결과 JSON의 `environment`에 운영체제, Python과 패키지 버전, PDFium, Tesseract 경로와 버전, OCR 모델 SHA-256, 쓸 수 있는 DWG 변환기, 변환기 파일 SHA-256을 적습니다. 페이지마다 처리 dpi, dpi를 정한 근거, PDF 안 스캔 이미지의 해상도(ppi)도 적습니다. |

품질 개선 시도와 측정 결과(입력 11개로 측정: 합성 데모 도면에서 만든 5개, 실제 평면도 1장과 그 변형 6개. 실제 평면도는 제3자 저작물이라 저장소에 없음. 자세한 표는 저장소 밖 BENCH.md):

- **원본 해상도 점검:** PDF 안 스캔 이미지의 ppi를 재고, 200 ppi 미만이면 "300 ppi 이상으로 다시 스캔하라"는 경고를 보여 줍니다. 경고는 화면과 JSON에 함께 남습니다. 이 점검은 **채택**했습니다. ppi에 따라 처리 dpi를 자동으로 고르는 기능(187 ppi 이상이면 372 dpi)은 **채택하지 않았습니다**. 선 일치도는 조금 올랐지만(F1@100 +0.002~+0.007) 방 이름 인식이 줄었습니다(10→6, 9→6, 8→5개/16). 그래서 기본 처리 dpi는 248 그대로입니다.
- **AutoCAD일 때 한글 글꼴 템플릿 자동 켜기:** **채택**했습니다. 글꼴은 맑은 고딕입니다. AutoCAD에서는 시험하지 않았습니다.
- **정밀 OCR 모델(tessdata_best):** **채택하지 않았습니다**. 실제 스캔에서 치수 인식이 16개에서 14개로 줄었고, 종합 점수도 0.432에서 0.415로 내려갔습니다. 처리 시간은 약 1.8배 늘었습니다. 같은 평면도의 CAD 원본을 해상도별로 찍은 4개에서는 종합 점수가 3개 오르고 1개 내려갔습니다. 합성 데모에서는 차이가 없었습니다.
- **축척을 못 잴 때 조용히 넘어가지 않기:** **채택**했습니다(위 표).
- **AI 화질 향상(Real-ESRGAN ncnn, BSD-3-Clause):** **채택하지 않았습니다**. 실제 스캔에서 선 F1@50은 조금 올랐지만(0.503→0.519) 방 이름은 1개에서 0개로, 치수는 16개에서 15개로 줄었습니다. 망가뜨린 시험 도면에서는 OCR이 **틀린 축척**을 찾아냈습니다. 실제보다 약 32% 작은 값이어서, 정답에 맞추려면 1.48배 키워야 했습니다. 그래서 `--enhance` 옵션은 넣지 않았습니다.

이 저장소에 있는 도구로는 PDF 자체의 화질을 올릴 수 없습니다. 결과를 좋게 하는 가장 확실한 방법은 **원본을 300 ppi 이상으로 다시 스캔**하는 것입니다. 실험에서 124→300 dpi 원본일 때 선 F1이 0.04 올랐습니다(아래 3번 표).

### 하는 일

- PDF 페이지가 벡터인지 스캔(래스터)인지 자동으로 판단합니다. PNG·JPG·TIFF·BMP 이미지는 스캔 한 장으로 처리합니다.
- 벡터 PDF: PDF 안의 선·곡선과 선택 가능한 글자를 그대로 꺼내 DXF 선과 TEXT로 옮깁니다.
- 스캔 PDF·이미지: 기울기 보정 → 이진화 → 선 검출과 골격화 → 선/폴리라인으로 변환합니다. Tesseract OCR(한국어+영어)로 글자와 숫자를 읽어 편집 가능한 TEXT로 넣고, 치수 숫자와 치수선 간격이 맞으면 그것으로 축척(mm/픽셀)을 x·y 따로 추정합니다. 휴대폰 사진의 원근 왜곡은 보정하지 않습니다.
- 레이어: `PDF_VECTOR`, `SCAN_LINE`, `SCAN_CURVE`, `POSSIBLE_WALL_EDGE`(벽 후보, 가설일 뿐), `TEXT`, `DIM_TEXT`, `TITLE_FRAME`.
- DXF를 ezdxf로 저장·감사(audit)합니다. 그다음 DWG를 만드는데, 쓰는 프로그램의 순서는 **AutoCAD(accoreconsole) → ODA File Converter → LibreDWG**이고, 앞의 것이 실패하면 다음 것을 씁니다. 셋 다 없으면 DXF만 만들고 그 사실을 알립니다. 만든 DWG는 다시 DXF로 풀어 개체 수와 감사 결과를 확인합니다(DWG를 읽을 프로그램이 없으면 파일 머리글만 확인). 확인 결과는 함께 나오는 JSON에 기록됩니다.
- `--template`로 기존 DXF/DWG의 레이어·글꼴 스타일·치수 스타일과 이름이 `TITLE_FRAME`/`SHEET_BORDER`인 도곽만 가져올 수 있습니다. 템플릿의 도형(모델 공간)은 절대 가져오지 않습니다. `--template korean-autocad`를 주면 `Standard` 스타일도 한글 글꼴(기본 맑은 고딕)로 바꿉니다. AutoCAD가 DWG를 저장할 때는 이 템플릿이 자동으로 켜집니다(`--no-auto-template`로 끔).
- PDF는 기본으로 `pdfium`(pypdfium2, 패키지 메타데이터상 BSD-3-Clause·Apache-2.0)으로 읽습니다. `pymupdf`(AGPL-3.0)는 따로 설치해야 쓸 수 있는 선택 사항입니다. 기본 설치에는 AGPL 패키지가 없습니다. 아래 "PDF 라이브러리 선택"을 보세요.

### 실측 한계 (실제 스캔 평면도 1장으로 측정)

아래 숫자는 실제 건축 평면도 스캔 1장(PDF 안에 약 124 ppi JPEG 조각만 있고 글꼴·벡터 없음)과, 같은 도면의 사람이 그린 CAD 원본을 정답으로 삼아 측정한 값입니다. 그 도면은 제3자의 저작물이라 이 저장소에 **포함하지 않았습니다**. 한 도면에서 잰 값이므로 다른 도면에서도 같다고 보장하지 않습니다. 이 수치를 낸 변환 알고리즘은 이 저장소의 `scripts/pdf2dwg.py`와 같습니다. 아래 1)의 수치는 PyMuPDF 경로(당시 기본값)로 잰 것이고, 의존 패키지 정리 뒤 `--pdf-backend pymupdf`로 다시 재어도 마지막 자리까지 같았습니다(F1@50 0.4954358272334277, F1@100 0.621930028119068, 치수 13/36). **지금 기본값인 pdfium으로 같은 도면을 변환하면** F1@50 0.503(정밀도 0.407, 재현율 0.659), F1@100 0.636(정밀도 0.489, 재현율 0.910), 방 이름 1/16, 치수 숫자 16/36, 개체 5,367개, 감사 오류 0입니다. 기본 설치(PyMuPDF 없음)에서 옵션 없이 다시 재어도 같은 값이었습니다.

**1) 원본 스캔을 그대로 변환 (축척은 OCR로 자동 추정)**

| 항목 | 결과 |
|---|---|
| 선 일치 F1 (허용오차 50 mm) | **0.495** (정밀도 0.391, 재현율 0.676). 비교 기준인 Potrace 기본 변환은 0.387 |
| 선 일치 F1 (허용오차 100 mm) | **0.622** (정밀도 0.472, 재현율 0.913). Potrace 0.529 |
| 방 이름 (위치와 글자가 정확히 맞음) | **0 / 16** |
| 치수 숫자 (맞는 위치에 맞는 값) | **13 / 36**. 위치가 짝지어진 숫자 17개 중 13개가 정확 |
| 연관 치수(DIMENSION 개체) 복원 | **0 / 36** |
| 전체 크기 (치수 기준 13,400 × 9,400 mm) | 변환 결과 14,050.2 × 9,853.4 mm, 오차 650.2 × 453.4 mm. (정답 CAD의 구조체 외곽은 13,840 × 9,640 mm) |
| 정렬에 필요했던 배율 | 0.9998 |
| 개체 수 / 감사 | DXF·DWG 모두 6,131개, 감사 오류 0·수정 0. 편집 가능한 글자 293개(숫자 38개) — OCR 결과이며 검증된 방 이름이 아님 |

**2) 같은 도면을 흐림·잡음·회전으로 일부러 망가뜨린 래스터**

| 항목 | 결과 |
|---|---|
| 선 일치 F1 50 mm / 100 mm | 0.509 / 0.718 |
| 방 이름 / 치수 숫자 | 0 / 16 · 0 / 36 |
| 축척 | OCR 추정 실패 → 기본값 10.2419 mm/px로 떨어짐. 정렬에 배율 **2.6588**이 필요했으므로 **실제 mm 단위로 쓸 수 없음**. 사람이 축척을 넣어야 함 |
| 개체 수 / 감사 | 577개, 감사 오류 0 |

**3) 스캔 해상도를 바꿔 본 실험**

같은 도면의 CAD 원본을 1:100, 440 × 316 mm 종이에 래스터로만 찍은 PDF를 만들어 변환했습니다(깨끗한 합성 래스터이므로 실제 스캔보다 쉬운 조건입니다). 모든 경우에 처리 해상도 372 dpi와 이미 알고 있는 축척 6.827956989 mm/px를 직접 넣었습니다. 600 dpi 원본도 372 dpi로 처리되었으므로 "진짜 600 dpi 변환"을 시험한 것은 아닙니다.

| 원본 dpi | F1@50 mm | F1@100 mm | 치수 숫자 정답 / 36 | 방 이름 정답 / 16 | 네이티브 DIMENSION / INSERT / HATCH | 개체 수 | 변환 시간(초) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 124 깨끗함 | 0.706 | 0.764 | 35 / 36 | 5 / 16 | 0 / 0 / 0 | 4,475 | 9.62 |
| 300 깨끗함 | 0.748 | 0.803 | 34 / 36 | 9 / 16 | 0 / 0 / 0 | 4,549 | 10.97 |
| 600 깨끗함 | 0.759 | 0.811 | 35 / 36 | 6 / 16 | 0 / 0 / 0 | 4,438 | 10.53 |
| 300 + 약한 잡음(σ=6) | 0.744 | 0.800 | 35 / 36 | 4 / 16 | 0 / 0 / 0 | 4,641 | 13.55 |

124 → 300 dpi에서 F1이 0.042(50 mm)·0.039(100 mm) 올랐고, 300 → 600 dpi에서는 0.011·0.008만 더 올랐습니다. 잡음을 조금 넣자 선 F1은 0.005 미만으로만 변했지만 방 이름은 9개에서 4개로 줄었습니다.

**정리하면**

- 이 도구는 **DIMENSION(연관 치수), INSERT(블록), HATCH(해치) 개체를 만들지 않습니다.** 선(LINE·LWPOLYLINE)과 글자(TEXT)만 만듭니다. 치수 숫자는 그냥 편집 가능한 글자입니다.
- 실제 스캔에서 방 이름은 16개 중 0개가 정확했습니다. 한국어 방 이름은 반드시 사람이 확인·수정해야 합니다.
- 축척은 OCR이 치수 두 개 이상을 확실히 읽었을 때만 자동으로 잡힙니다. 그렇지 않으면 `--mm-per-pixel` 또는 `--paper-scale`로 직접 넣고, 결과 JSON과 실제 치수로 x·y 각각 두 구간 이상을 확인하세요.
- 벽 위상(연결), 문 열림 방향, 계단, 글꼴 대체(한글)는 사람이 검토해야 합니다. 설계·시공에 쓰기 전에 반드시 검증하세요.

### PDF 라이브러리 선택 (`--pdf-backend`)

기본은 `pdfium`(pypdfium2)입니다. PyMuPDF는 GNU AGPL-3.0 또는 Artifex 상용 라이선스라서 **선택 사항**입니다. 기본 설치(`--setup`, `install.bat`)는 PyMuPDF를 설치하지 않습니다. 기본 환경의 전체 패키지 목록과 패키지별 라이선스 메타데이터에 AGPL이 없다는 것은 저장소 밖의 `DEFAULT_ENV_LICENSES.txt`에 기록했습니다.

- PyMuPDF를 쓰려면 직접 켜야 합니다. `python3 scripts/pdf2dwg.py --setup --with-pymupdf`(Windows: `install.bat -WithPyMuPDF`)로 설치한 뒤 `--pdf-backend pymupdf`로 변환합니다. 설치하지 않은 채 `--pdf-backend pymupdf`를 주면 설치 방법을 알리고 종료 코드 2로 멈춥니다. PyMuPDF를 설치한 환경은 PyMuPDF의 AGPL-3.0(또는 Artifex 상용 라이선스) 조건을 따릅니다(`THIRD_PARTY.md`).

- pypdfium2로 **페이지 래스터화와 벡터 선·글자 추출 둘 다** 됩니다. 합성 시험 PDF(사각형, 사변형, 원, 베지어 곡선, 0°·90° 글자, 축소한 폼 XObject, 90°·270° 회전 페이지)에서 두 방식의 선 꼭짓점 차이는 최대 0.0000 mm였고 글자도 같았습니다. 차이 하나: PDFium은 사각형을 선 4개(LINE)로, PyMuPDF는 닫힌 폴리라인 1개로 냅니다.
- 실제 스캔 평면도 1장(포함하지 않음)에서: PyMuPDF F1@50 0.4954, F1@100 0.6219, 치수 13/36, 방 이름 0/16. PDFium F1@50 0.5028, F1@100 0.6358, 치수 16/36, 방 이름 1/16. 도면 한 장의 결과일 뿐입니다. 자세한 표와 명령은 저장소 밖의 `BACKEND_COMPARISON.md`에 있습니다.
- 합성 데모에서는 두 방식의 점수가 사실상 같습니다(아래 표).
- 변환기는 고른 라이브러리만 불러옵니다. 데모 생성기(`demo/generate.py`)와 벤치마크 대조군 생성기(`bench/make_controls.py`)도 PyMuPDF 없이 pypdfium2로 동작합니다.

### 합성 데모 (저장소에 포함, 실측 결과)

`demo/`에는 스크립트(`demo/generate.py`)로 만든 **가상의 평면도**만 들어 있습니다. 9,600 × 7,200 mm 외곽, 방 3개(STUDIO, LIBRARY, OFFICE), 문 2개, 치수 4개를 1:50으로 그린 뒤 300 dpi 회색조 이미지 한 장으로만 된 PDF(`demo/plan.pdf`)와, 정답 CAD(`demo/reference.dxf`, 벽·문 블록·방 이름·연관 치수 포함)를 함께 만듭니다. `--vector-pdf <경로>`를 주면 같은 도면의 벡터 PDF도 만듭니다.

이번 버전에서 생성기가 PyMuPDF 대신 PDFium으로 래스터화하도록 바뀌어 `demo/plan.pdf`를 다시 만들었습니다. 도면 내용(선 92개의 위치·굵기, 글자 7개의 내용·글꼴·위치)과 이미지 크기(2953 × 2363 픽셀)는 같지만, 그리는 프로그램이 달라 픽셀 6,977,939개 중 94,377개(1.35%)의 회색 값이 바뀌었습니다. `demo/reference.dxf`는 그대로입니다. 아래 표는 새 `plan.pdf`로 잰 값입니다.

새 임시 HOME에서 설치부터 변환·벤치마크까지 실행한 결과입니다(macOS 27.0.1, Apple Silicon arm64, Python 3.14.8). 설치를 uv 없이(`python -m venv` + pip) 한 번, uv로 한 번 해 보았고 두 번 모두 점수가 같았습니다. 래스터 데모는 옵션 없이 자동 모드로, 벡터 데모는 `--paper-scale 50`으로 변환했습니다.

| 후보 | F1@50 mm | F1@100 mm | 방 이름 | 치수 숫자 | 네이티브 치수 | 종합 점수 | 감사 오류 | DWG 재열기 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 이 변환기, 래스터 PDF, pdfium(기본) | 0.939 | 0.941 | 3/3 | 4/4 | 0/4 | 0.970 | 0 | 성공 |
| 이 변환기, 래스터 PDF, pymupdf(선택) | 0.939 | 0.941 | 3/3 | 4/4 | 0/4 | 0.970 | 0 | 성공 |
| 이 변환기, 벡터 PDF, pdfium(기본) | 0.986 | 0.988 | 3/3 | 4/4 | 0/4 | 0.994 | 0 | — |
| 이 변환기, 벡터 PDF, pymupdf(선택) | 0.986 | 0.988 | 3/3 | 4/4 | 0/4 | 0.994 | 0 | — |
| 정답 자기 자신(양성 대조) | 1.000 | 1.000 | 3/3 | 4/4 | 4/4 | 1.000 | 0 | — |
| 빈 DXF | 0.000 | 0.000 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |
| 이미지만 넣은 DXF | 0.000 | 0.000 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |
| 무작위 선(시드 고정) | 0.047 | 0.099 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |
| Potrace 기본 변환 | 0.944 | 0.945 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |

- 래스터 데모(pdfium): OCR이 위·아래 가로 치수 "9600" 두 개를 읽어 축척 5.12 mm/px(248 dpi 처리)를 스스로 잡았고(세로 방향은 읽힌 치수가 없어 가로 값을 그대로 씀), 정렬 없이 잰 외곽은 9,600.8 × 7,199.8 mm(오차 0.8 × 0.2 mm)였습니다. 변환 결과 개체는 147개(pymupdf도 147개)이고, DWG는 ODA File Converter로 만들어 LibreDWG로 다시 읽었습니다.
- 벡터 데모: 외곽 오차 0.002 × 0.002 mm(pymupdf 0.002 × 0.003 mm).
- **이 데모는 아주 깨끗하고 단순한 합성 도면이라 위 실제 스캔 결과보다 훨씬 쉽습니다. 데모 점수를 실제 도면 성능으로 읽으면 안 됩니다.** 데모의 목적은 설치·변환·채점이 끝까지 돌아가는지 확인하는 것입니다.
- 선 일치만 보면 깨끗한 래스터 데모에서는 Potrace가 이 변환기보다 약간 높습니다. 이 변환기의 차이는 편집 가능한 글자(방 이름·치수 숫자)와 mm 단위 축척에 있습니다.
- "종합 점수"는 F1@100 mm와 (방 이름 + 치수 숫자) 재현율의 조화평균입니다.

### 사용자가 직접 설치해야 하는 것

| 필요한 것 | 용도 | Windows | macOS | Linux (시험 안 함) |
|---|---|---|---|---|
| Python 3.10–3.14 (macOS는 3.11–3.14) | 실행 환경 | https://www.python.org/downloads/windows/ | `brew install python` 또는 python.org | 배포판 패키지 + `python3-venv` |
| Tesseract OCR | 스캔 글자 읽기 (`--no-ocr`이면 불필요) | **직접 설치할 필요 없음.** `install.bat`이 공식 배포본 5.5.6을 내려받아 SHA-256을 확인한 뒤 `%LOCALAPPDATA%\pdf2dwg\tesseract`에 설치합니다(Windows가 허락을 물을 수 있음). 건너뛰려면 `install.bat -NoTesseract` | `brew install tesseract` | `sudo apt install tesseract-ocr` |
| DWG 변환기 하나 (없으면 DXF만) | DWG 만들기 | AutoCAD(있으면 자동 사용) 또는 ODA File Converter(`winget install --id ODA.ODAFileConverter` 또는 https://www.opendesign.com/guestfiles/oda_file_converter) 또는 LibreDWG Windows 압축본(https://github.com/LibreDWG/libredwg/releases, 압축을 푼 폴더를 PATH에 추가) | ODA File Converter(.dmg/.pkg) 또는 `brew install libredwg` | ODA File Converter(.deb/.rpm) 또는 LibreDWG 소스 빌드(Debian·Ubuntu 패키지는 찾지 못함) |
| uv (선택) | 있으면 설치에 사용, 없으면 `python -m venv` + pip | | | |

- Tesseract의 OCR 모델(한국어·영어)은 따로 받을 필요 없습니다. `--setup`이 SHA-256을 확인하며 내려받습니다.
- ODA File Converter는 무료로 받을 수 있지만 공개 소스가 아닌 독점 소프트웨어입니다. 이 저장소에 포함하지 않으며, 쓰기 전에 ODA의 이용 조건을 읽어 보세요.
- 찾는 위치: Tesseract는 환경 변수 `PDF2DWG_TESSERACT`, 고정 설치본(`%LOCALAPPDATA%\pdf2dwg\tesseract`, macOS·Linux는 `~/.cache/pdf2dwg/tesseract`), PATH, `C:\Program Files\Tesseract-OCR\` 순서입니다. ODA는 PATH, macOS `/Applications/ODAFileConverter.app`, Windows `C:\Program Files\ODA\ODAFileConverter*\`(Windows 설치 폴더 이름은 확인하지 못했습니다. 다르면 그 폴더를 PATH에 넣으세요), Linux `/usr/bin/ODAFileConverter`와 `/opt/ODAFileConverter*/`. AutoCAD는 `C:\Program Files\Autodesk\AutoCAD 20xx\accoreconsole.exe` 중 가장 새 버전입니다.

### 설치 — Windows (GitHub Windows 실행기에서 시험함. 실제 PC와 AutoCAD는 시험 안 함)

1. Python 3.10–3.14를 python.org에서 설치합니다. 설치 화면에서 "py launcher"를 켜 두거나 "Add python.exe to PATH"를 체크하세요.
2. Tesseract는 따로 설치하지 않아도 됩니다. 4단계의 `install.bat`이 고정 버전을 설치합니다.
3. DWG 변환기를 하나 설치합니다. AutoCAD가 이미 있으면 건너뛰어도 됩니다. ODA File Converter를 쓰려면 위 표의 명령이나 다운로드 페이지를 이용하세요.
4. 이 저장소를 받아(zip 압축 풀기 또는 `git clone`) 폴더 안의 `install.bat`을 더블클릭합니다. 설치 스크립트가 하는 일은 다음과 같습니다.
   - Python을 찾습니다.
   - 변환기를 `%LOCALAPPDATA%\pdf2dwg\app`에 복사합니다.
   - Tesseract 5.5.6 공식 설치 파일을 내려받아 SHA-256을 확인하고 `%LOCALAPPDATA%\pdf2dwg\tesseract`에 설치합니다. 인터넷이 없는 PC라면 같은 파일(`tesseract-ocr-w64-setup-5.5.6.20261219.exe`)을 `install.bat` 옆 `third_party` 폴더에 넣어 두면 그것을 씁니다.
   - `%LOCALAPPDATA%\pdf2dwg\venv`에 가상환경을 만들고, 버전이 고정된 패키지를 설치하고, OCR 모델을 내려받습니다. PyMuPDF(AGPL-3.0)는 설치하지 않습니다. 선택 라이브러리까지 넣으려면 명령 프롬프트에서 `install.bat -WithPyMuPDF`를 실행합니다.
   - 마지막에 항목마다 `[OK]` 또는 `[MISSING]`과 설치 방법을 출력합니다.
5. `[MISSING]`으로 나온 것을 설치한 뒤, 확인만 다시 하려면 `"%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.bat" --check`를 실행합니다.
6. 변환: `"%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.bat" "C:\도면\평면도 1.pdf" --out-dir "C:\도면\출력"`. 저장소 폴더 안의 `pdf2dwg.bat`도 똑같이 쓸 수 있습니다.

지우려면 `%LOCALAPPDATA%\pdf2dwg` 폴더를 삭제하세요. 한글·공백이 들어간 경로는 Python 안에서 처리하고, 외부 프로그램에는 셸을 거치지 않고 인자 목록으로 넘깁니다. 스캔 이미지는 Tesseract에 파일 경로가 아니라 표준 입력으로 넘깁니다. 출력 폴더 경로에 ASCII가 아닌 글자가 있으면 중간 파일은 ASCII 경로의 작업 폴더에 만듭니다. GitHub Windows 실행기에서 `out 한글 폴더`로 변환이 되는 것을 확인했습니다.

### 설치 — macOS (시험함) / Linux (시험 안 함)

1. 위 표의 프로그램을 설치합니다.
2. 처음 한 번 설정:

```sh
git clone <이 저장소> pdf-to-dwg && cd pdf-to-dwg
python3 scripts/pdf2dwg.py --setup
```

`--setup`이 하는 일은 다음과 같습니다.

- `$XDG_CACHE_HOME/pdf2dwg`(없으면 `~/.cache/pdf2dwg`, Windows는 `%LOCALAPPDATA%\pdf2dwg`)에 `venv` 가상환경을 만듭니다. uv가 있으면 uv로, 없으면 `python -m venv`로 만듭니다.
- 버전이 고정된 파이썬 패키지를 휠(wheel)로만 설치합니다. PyMuPDF(AGPL-3.0)는 설치하지 않습니다. `--setup --with-pymupdf`로 실행할 때만 추가됩니다(이미 설치한 환경에도 나중에 추가할 수 있습니다).
- Tesseract 한국어·영어 모델(`tessdata_fast` 4.1.0)을 내려받아 SHA-256을 확인합니다.
- 마지막에 `[OK]`/`[MISSING]` 점검표를 출력합니다.

지금 쓰는 Python이 지원 범위 밖이면, uv가 있을 때는 uv가 맞는 Python을 찾거나 내려받고, uv가 없을 때는 무엇이 필요한지 알리고 멈춥니다. 이후 변환 명령은 자동으로 그 가상환경에서 다시 실행됩니다. 지우려면 그 폴더를 삭제하면 됩니다.

시험한 기기(macOS 27.0.1)에서 새 HOME에 설치한 결과는 다음과 같습니다.

- uv 없이 설치: 기본 설치 폴더 341 MB(선택 PyMuPDF를 더하면 399 MB). pip 다운로드 캐시(`~/Library/Caches/pip`)는 PyMuPDF를 더한 뒤 104 MB.
- uv로 설치: 기본 설치 폴더 270 MB(선택 PyMuPDF를 더하면 328 MB). uv 캐시(`~/.cache/uv`)는 PyMuPDF를 더한 뒤 310 MB.

Python 3.11.17로도 설치·데모 변환이 같은 점수로 끝났습니다. **macOS에서 Python 3.10은 지원하지 않습니다.** 3.10용 마지막 scipy(1.15.3)가 이 기기에서 불러오기 오류를 냈기 때문입니다(설치 단계에서 바로 알립니다). Windows·Linux에서는 3.10용 휠이 PyPI에 모두 있지만 실행해 보지는 않았습니다. 패키지별 근거는 저장소 밖의 `DEPS_EVIDENCE.txt`에 있습니다.

Claude Code 플러그인으로 쓰려면 이 저장소를 플러그인으로 추가하면 `skills/pdf-to-dwg/SKILL.md` 스킬이 함께 등록됩니다. 플러그인으로 써도 위 설치 단계는 똑같이 필요합니다. 플러그인 등록 자체는 시험하지 않았습니다.

### 사용법

```sh
python3 scripts/pdf2dwg.py /절대/경로/도면.pdf --out-dir /절대/경로/출력폴더
python3 scripts/pdf2dwg.py --check        # 빠진 도구 확인
```

결과: `도면.dxf`, `도면.dwg`(DWG 변환기가 있을 때), `도면.json`(모드, 축척 추정 근거, 개체 수, DXF 감사, DWG 재열기 확인). 같은 이름의 결과가 있으면 덮어쓰지 않고 멈춥니다. JSON은 맨 마지막에 놓이므로 JSON이 생겼다면 변환이 끝난 것입니다.

종료 코드는 다음과 같습니다.

- 0: 성공
- 1: 변환 오류. DWG 변환기가 모두 실패한 경우도 여기에 들어가며, 이때도 DXF와 JSON은 남습니다.
- 2: 잘못된 옵션 또는 필요한 도구 없음
- 3: `--setup`을 아직 하지 않음
- 4: 스캔의 축척을 재지 못함. 기본은 아무 파일도 쓰지 않고 멈춥니다. `--allow-unverified-scale`을 주면 1:100 종이라고 가정한 도면을 쓰고 4로 끝납니다.

주요 옵션:

| 옵션 | 뜻 |
|---|---|
| `--page N` | N번째 페이지만 (1부터) |
| `--mode auto/raster/vector` | 벡터·스캔 판단을 직접 지정 |
| `--no-auto-scale` `--no-upright` `--no-join-text` | 벡터 PDF에서 치수로 축척 재기 · 누운 도면 바로 세우기 · 나뉜 글자 합치기를 각각 끔 |
| `--pdf-backend pdfium/pymupdf` | PDF를 읽는 라이브러리 (기본 pdfium. pymupdf는 `--setup --with-pymupdf`로 설치한 뒤에만) |
| `--paper-scale 100` | 축척 분모(1:100이면 100). 벡터는 주지 않으면 도면의 치수로 재고, 재지 못하면 종이 크기 그대로 두고 경고함. 스캔은 OCR이 축척을 못 잴 때 이 값을 씀(주지 않으면 멈춤, 종료 코드 4) |
| `--allow-unverified-scale` | 스캔 축척을 못 잴 때 멈추지 말고 1:100으로 가정해 쓰기(종료 코드 4, JSON `scale_verified: false`) |
| `--mm-per-pixel X` | 스캔 축척을 직접 측정했을 때 (`--dpi` 기준) |
| `--dpi 124/186/248/300/372` | PDF 스캔 처리 해상도, 기본 248. 이미지 파일은 원래 픽셀 그대로 쓰고, 이미지에 DPI 정보가 있으면 그 값을, 없으면 이 값을 씀. PDF 안 스캔 해상도가 200 ppi 미만이면 경고 |
| `--lang kor+eng` | OCR 언어 |
| `--no-ocr` | OCR 끄기 (글자와 OCR 축척 추정도 빠짐) |
| `--template 설정.dxf` / `--template korean-autocad` | 레이어·스타일·도곽만 가져오기 / `Standard` 스타일도 한글 글꼴로(AutoCAD가 DWG를 쓸 때 자동, `--no-auto-template`로 끔) |
| `--text-font 글꼴` | 변환한 글자의 글꼴(기본 `malgun.ttf`) |
| `--dwg-engine auto/autocad/oda/libredwg/none` | DWG 변환기 선택. auto는 AutoCAD → ODA → LibreDWG 순, none은 DXF만 |
| `--stem 이름` | 결과 파일 이름 |

### AutoCAD 사용자

**AutoCAD 연동은 시험하지 않았습니다.** 이 도구를 만든 Mac에도, GitHub 실행기에도 AutoCAD가 없습니다. 아래 사실은 Autodesk 문서로 확인한 것만 적었고, 확인하지 못한 것은 "확인 안 됨"이라고 표시했습니다.

**필요 없는 것.** Windows용 AutoCAD(정식판)가 설치되어 있으면 ODA File Converter가 필요 없습니다. `--dwg-engine auto`가 `C:\Program Files\Autodesk\AutoCAD <버전>\accoreconsole.exe` 중 가장 새 버전으로 DWG를 저장합니다. 이 위치는 Autodesk 문서에 적힌 기본 위치입니다(https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core-Console/files/AUTOCAD_CORE_CONSOLE.html). DWG 형식은 기본 `2010`입니다(`scripts/pdf2dwg.py`의 `AUTOCAD_DWG_VERSION`).

- AutoCAD LT에 accoreconsole이 들어 있는지는 **확인 안 됨**입니다. LT 사용자는 ODA File Converter나 LibreDWG를 설치하세요.
- Core Console 문서는 `/i`를 DWG를 여는 옵션으로만 설명합니다. 이 도구는 `/i`로 DXF를 열어 `SAVEAS`로 저장하는데, 이 방식은 **확인 안 됨**입니다.
- `SAVEAS`의 `2010` 형식 키워드는 Autodesk의 macOS 2025 도움말에서만 확인했고, Windows 쪽은 **확인 안 됨**입니다(https://help.autodesk.com/view/ACDMAC/2025/ENU/?guid=GUID-E2CEA3F2-43CA-41D0-A2C6-BACF2229715A).
- 그래서 AutoCAD로 저장하지 못하면 자동으로 ODA → LibreDWG를 시도하고, 그 실패 기록을 JSON의 `dwg_writer_failures`에 남깁니다. 다른 변환기로 다시 읽을 수 없을 때는 DWG 파일 머리글(2010 형식이면 `AC1024`)만 확인합니다.

**PDF2DWG 명령 넣기.** `install.bat`이 `%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.lsp`를 복사해 둡니다.

- 한 번만 쓸 때: AutoCAD에서 `APPLOAD` → 그 파일 선택 → `PDF2DWG` 입력.
- 매번 자동으로 불러오려면 `APPLOAD` 창의 Startup Suite(시작하기 세트)에 추가합니다. 정식 AutoCAD는 `acaddoc.lsp`에서, AutoCAD LT는 `acadltdoc.lsp`에서 `(load "pdf2dwg.lsp")`로 불러와도 됩니다. LT는 `acaddoc.lsp`를 읽지 않습니다(https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-LT-Customization/files/GUID-FDB4038D-1620-4A56-8824-D37729D42520.htm).

명령을 실행하면 다음 순서로 진행됩니다.

1. PDF·PNG·JPG 파일을 고릅니다.
2. `pdf2dwg.bat`이 입력 파일 옆의 새 폴더(`<이름>_pdf2dwg_<시각>`)로 변환합니다.
3. 변환이 끝나면 DWG를 엽니다. DWG가 없으면 DXF를 엽니다.

기다리는 동안 AutoCAD는 응답하지 않습니다. 변환기가 설치되어 있지 않으면 설치하라는 안내를 띄웁니다. 실패하면 종료 코드와 로그 파일(`pdf2dwg-log.txt`) 위치를 보여 줍니다.

**AutoCAD 버전 제한.**

- AutoLISP는 정식 AutoCAD에서 동작합니다.
- AutoCAD LT는 **LT 2024부터** AutoLISP를 지원합니다(https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-WhatsNew/files/GUID-5FB57480-C9BE-4E3D-BEDF-D86035928FFA.htm). LT 2023 이하에서는 이 명령을 쓸 수 없습니다.
- LT의 AutoLISP 제한은 Autodesk 문서에 정리되어 있습니다(https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-LT-AutoLISP/files/GUID-037BF4D4-755E-4A5C-8136-80E85CCEDF3E.htm).
- 이 명령이 쓰는 `startapp`은 LT용 Windows에서도 지원됩니다(https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-LT-AutoLISP-Reference/files/GUID-E2B683FE-43FB-4F5D-A9AE-809772FE8D3B.htm).
- **확인 안 됨:**
  - `startapp`이 프로그램이 끝날 때까지 기다리는지. 그래서 이 명령은 기다리지 않는다고 가정하고, 변환기가 쓰는 종료 코드 파일을 0.5초 간격으로 확인합니다.
  - AutoLISP에서 `(command "_.DELAY" 500)`이 LT에서 동작하는지. `DELAY` 명령 자체는 LT 문서에 있습니다.
  - `vla-open`으로 DXF를 여는 것.

**PDFIMPORT와 이 도구 중 무엇을 쓸까.**

- 벡터 PDF는 AutoCAD의 `PDFIMPORT`를 먼저 쓰세요. Autodesk 문서는 PDFIMPORT가 PDF의 도형·채우기·래스터 이미지·TrueType 글자를 가져온다고 설명합니다.
- 스캔한 PDF나 사진은 이 도구를 쓰세요. 같은 문서에 PDF 안의 래스터 이미지는 가져오지만 "래스터를 벡터로 바꾸는 기능은 지원하지 않는다"고 적혀 있습니다(https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core/files/GUID-1202CC8A-364F-4E93-8E86-6F476CD83C72.htm).

**한글 글꼴.** 변환한 글자는 모두 `PDF_OCR` 스타일이고, 그 글꼴은 맑은 고딕(`malgun.ttf`)입니다. 맑은 고딕은 Windows Vista부터 기본으로 들어 있는 한글 글꼴입니다. 한국어 글꼴 템플릿(`--template korean-autocad`)은 `Standard` 스타일도 같은 글꼴로 바꿔서, 나중에 AutoCAD에서 직접 입력하는 글자도 한글이 보이게 합니다.

- AutoCAD가 DWG를 저장할 때는 이 템플릿이 **자동으로 켜집니다**(`--no-auto-template`로 끔). `PDF2DWG` 명령도 기본으로 켭니다. 끄려면 명령줄에 `(setq pdf2dwg:korean-template nil)`을 입력합니다. `pdf2dwg.lsp`는 이미 정해 둔 값을 덮어쓰지 않습니다.
- SHX 글꼴을 쓰려면 `--korean-font romans.shx --korean-bigfont whgtxt.shx`처럼 줍니다. `whgtxt.shx`는 Autodesk 문서의 한국어 큰 글꼴 목록(whgdtxt.shx, whgtxt.shx, whtgtxt.shx, whtmtxt.shx)에 있습니다(https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core/files/GUID-CBC3F683-06F3-4B9C-8747-D01F3C262956.htm). 이 DXF의 유니코드 한글을 SHX 큰 글꼴이 제대로 보여 주는지는 **확인 안 됨**입니다.
- 예전 기본값(`NotoSansCJK-Regular.ttc`, 템플릿은 `romans.shx` + `whgtxt.shx`, 기본 꺼짐)은 Windows에 없는 글꼴이었습니다. 이것이 "한글이 깨진다"는 문제의 원인일 가능성이 큽니다.

**축척을 못 잰 도면 고치기 (`PDF2DWGSCALE`).** `PDF2DWG` 명령은 변환기에 `--allow-unverified-scale`을 넘깁니다. 그래서 OCR이 축척을 못 재도 1:100으로 가정한 도면이 열리고, 축척을 고치라는 안내가 뜹니다. 열린 도면에서 `PDF2DWGSCALE`을 입력한 뒤 실제 길이를 아는 두 점(예: 치수선의 양 끝)을 찍고, 그 실제 길이를 mm로 입력합니다. 그러면 모델 공간 전체를 첫 점을 기준으로 확대·축소합니다. **AutoCAD에서는 시험하지 않았습니다.**

**직접 해 볼 6단계 시험 (Windows + AutoCAD).**

1. `install.bat`을 실행하고, 마지막 점검표에 `[OK] DWG writer: autocad=C:\Program Files\Autodesk\AutoCAD 20xx\accoreconsole.exe`가 나오는지 봅니다.
2. 명령 프롬프트에서 `"%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.bat" "<저장소>\demo\plan.pdf" --out-dir "%TEMP%\p2d 시험" --dwg-engine autocad`를 실행합니다. 종료 코드 0, `plan.dwg` 생성, `plan.json`의 `dwg_reopen.exporter`가 `autocad`, `header`가 `AC1024`인지 확인합니다. 실패하면 화면 출력과 JSON을 보관합니다.
3. AutoCAD에서 `APPLOAD`로 `%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.lsp`를 불러와 "PDF2DWG loaded" 메시지가 나오는지 봅니다.
4. `PDF2DWG` → `demo\plan.pdf` 선택 → 잠시 뒤 도면이 열리고 벽 선과 STUDIO·LIBRARY·OFFICE, 9600·7200 글자가 보이는지, PDF 옆에 `plan_pdf2dwg_<시각>` 폴더와 `pdf2dwg-exit.txt`(내용 0)가 생겼는지 확인합니다.
5. 이름에 한글과 공백이 있는 폴더·파일(예: `C:\시험 폴더\평면 도.pdf`, 한글 방 이름이 있는 도면)로 `PDF2DWG`를 다시 실행합니다. 열린 도면의 `STYLE`에서 `Standard`와 `PDF_OCR`이 `malgun.ttf`인지, 한글 글자가 깨지지 않는지 확인합니다.
6. 명령 프롬프트에서 `--no-ocr --allow-unverified-scale`로 변환한 DXF를 열고 `PDF2DWGSCALE`로 치수선 양 끝을 찍어 실제 길이를 넣은 뒤, `DIST`로 다른 치수 하나를 재어 맞는지 봅니다. 어느 단계가 실패했는지 알려 주세요.

### 데모와 벤치마크 실행

```sh
python3 scripts/pdf2dwg.py demo/plan.pdf --out-dir /tmp/pdf2dwg-demo
PY="${XDG_CACHE_HOME:-$HOME/.cache}/pdf2dwg/venv/bin/python"      # Windows: %LOCALAPPDATA%\pdf2dwg\venv\Scripts\python.exe
cd bench
"$PY" score.py /tmp/pdf2dwg-demo/plan.dxf --reference ../demo/reference.dxf \
  --dwg /tmp/pdf2dwg-demo/plan.dwg --evidence /tmp/pdf2dwg-demo/score.json
"$PY" make_controls.py ../demo/reference.dxf ../demo/plan.pdf /tmp/pdf2dwg-controls --potrace
"$PY" score.py /tmp/pdf2dwg-controls/random.dxf --reference ../demo/reference.dxf \
  --evidence /tmp/pdf2dwg-controls/random-score.json
```

- `score.py`: 후보 DXF를 정답 DXF(mm 단위)에 닮음 변환(이동·회전·배율)으로 맞춘 뒤 다음을 계산합니다.
  - 길이 가중 선 정밀도·재현율·F1(50 mm, 100 mm)
  - 외곽 크기 오차
  - 방 이름·치수 숫자 재현율
  - 감사 오류
  - (선택, `--dwg`) LibreDWG로 DWG 재열기

  정답 레이어는 `--reference-layer`, 후보 레이어는 `--candidate-layer`, 방 이름 레이어는 `--room-layer`(기본 `ROOM_LABEL`)로 고릅니다. 치수 정답은 정답 DXF의 DIMENSION 개체입니다.
- `make_controls.py`: 빈 DXF, 이미지만 넣은 DXF, 시드 고정 무작위 선, (`--potrace`) Potrace 변환을 대조군으로 만듭니다.
- 데모 다시 만들기: `"$PY" demo/generate.py <새 폴더> [--vector-pdf <새 폴더>/plan-vector.pdf]`. PyMuPDF가 필요 없습니다. 같은 기기에서는 PDF 파일이 바이트까지 같게 나왔고, 시험에서는 이미지 픽셀과 DXF 개체를 비교합니다.
- `make_controls.py --raster-dpi 124 248 372`: 같은 도면을 그 해상도로 찍은 이미지(`raster-<dpi>.png`)도 만듭니다.
- `parity.py`: `collect`는 이 PC의 설치로 입력들을 변환·채점해 요약 JSON을 만들고, `compare`는 두 요약을 허용 범위로 비교합니다. 허용 범위와 그 이유는 파일 맨 위에 적혀 있습니다. 개체 수 3%, 선 F1 0.01, OCR 단어 수 15% 또는 6개, 글자·방 이름·치수 1개, 축척 0.5% 이내이고, 처리 dpi·축척 근거·모드는 같아야 합니다.
- `.github/workflows/windows.yml`은 먼저 Linux 실행기에서 비교용 입력 파일을 한 번만 만들어 두 운영체제에 똑같이 나눠 줍니다. 각 운영체제에서 따로 만들면 데모 PDF의 Helvetica 글자를 운영체제마다 다른 대체 글꼴로 그려 입력부터 달라지기 때문입니다(첫 실행에서 확인). 그다음 windows-latest와 macos-latest에서 돌고, 마지막 `parity` 작업이 두 결과와 입력 파일 SHA-256을 비교합니다. Windows 작업에서 확인하는 것은 다음과 같습니다.
  - 기본 `install.bat`. 고정 Tesseract가 설치되는지, PyMuPDF가 없는지, `--pdf-backend pymupdf`가 종료 코드 2로 거부되는지 확인합니다.
  - `install.bat -WithPyMuPDF`로 선택 라이브러리를 설치한 뒤 변환합니다.
  - 한글·공백 출력 폴더로 변환합니다.
  - `--no-ocr`일 때 종료 코드 4로 멈추고 파일을 쓰지 않는지 확인합니다.
  - 비교용 입력 5개를 변환하고 채점합니다.
  - 릴리스 zip을 만들어 새 사용자 폴더에 설치한 뒤 데모를 변환합니다.
  - macOS 작업도 같은 입력을 변환하고 같은 zip을 만듭니다. 두 zip의 SHA-256이 같아야 통과합니다.
  - ODA File Converter는 기본으로 설치하지 않으므로 "DWG writer not available in CI"로 기록됩니다. 수동 실행 때 `try_oda`를 켜면 winget 설치를 시도하는데, 이는 ODA 패키지 약관 동의를 대신하는 것이므로 기본값은 꺼짐입니다.

### 라이선스

MIT 라이선스입니다(`LICENSE`). 기본 설치에는 AGPL 패키지가 없습니다. 선택 사항인 PyMuPDF(AGPL-3.0 또는 Artifex 상용 라이선스)는 `--setup --with-pymupdf`(Windows: `install.bat -WithPyMuPDF`)로 직접 켤 때만 설치되며, 그 경우 PyMuPDF의 라이선스 조건을 따릅니다. 사용하는 외부 소프트웨어와 그 라이선스는 `THIRD_PARTY.md`를 보세요. 이 저장소와 릴리스 zip에는 외부 바이너리·모델 파일이 들어 있지 않습니다. Tesseract 설치 파일은 GPL·LGPL 구성요소를 포함하므로 zip에 넣지 않고, `install.bat`이 공식 배포처에서 내려받아 SHA-256을 확인합니다. 데스크톱 프로그램(PDF2DWG 앱) zip은 예외로, Tesseract와 그것이 쓰는 라이브러리만 골라 넣었습니다. 들어 있는 모든 파일과 라이선스는 `THIRD_PARTY_NOTICES.md`에 있습니다.

---

## English

### New here? Use the app (no install, no command line)

<img src="docs/screenshots/light-en-start.png" width="420" alt="PDF to DWG start screen">

1. Download the file for your computer from the GitHub **Releases** page:
   - Windows 10/11 (64-bit): `PDF2DWG-windows-x64.zip`
   - Mac with Apple silicon (M1 or later): `PDF2DWG-macos-arm64.zip`
2. Unzip it. Nothing else (no Python) is needed.
   - Windows: put the `PDF2DWG` folder anywhere (e.g. Documents) and run `PDF2DWG.exe`. If "Windows protected your PC" appears, click **More info → Run anyway** (the program is not code-signed).
   - Mac: move `PDF2DWG.app` to Applications. The app is not notarized by Apple, so the first time you must open it this way (from macOS 15 Sequoia on, the old Control-click (right-click) → Open trick no longer works):
     1. Double-click `PDF2DWG.app`. macOS blocks it and shows a warning; close the warning.
     2. Choose Apple menu > **System Settings**, then click **Privacy & Security** in the sidebar (you may need to scroll down).
     3. Scroll down to **Security** and click **Open Anyway**. The button is there for about an hour after you tried to open the app.
     4. When the warning appears again, click **Open**.
     5. Enter your login password (the one you use to log in to your Mac), then click **OK**. From then on a normal double-click opens it.

     Sources: Apple Support [Safely open apps on your Mac](https://support.apple.com/en-us/102445), [Open a Mac app from an unknown developer](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unknown-developer-mh40616/mac), Apple Developer News [Updates to runtime protection in macOS Sequoia](https://developer.apple.com/news/?id=saqachfa).
3. **Drop** a PDF or a drawing image (PNG, JPG, TIFF) on the window, or click the box to choose a file.
4. Click the big **Convert to DWG** button. When the bar finishes, click **Open result folder**. Results are saved next to the input as `name.dwg` and `.dxf`; an existing file is never overwritten (`(2)` is added).

<img src="docs/screenshots/light-en-done.png" width="420" alt="Finished conversion">

**Common questions**

- **"The scale could not be measured".** For scans the scale is measured from two dimensions written on the drawing. If none can be read the app stops instead of making a drawing of the wrong size. Click **Choose scale**, pick the drawing's scale (e.g. 1:100) and convert again; if you don't know it, choose "Unknown — assume 1:100" and fix the size in CAD.
- **Only a DXF, no DWG.** Writing DWG needs a DWG converter: install the free [ODA File Converter](https://www.opendesign.com/guestfiles/oda_file_converter) and convert again (AutoCAD is used if installed). AutoCAD opens the DXF directly. ODA's terms do not allow us to ship it inside this app.
- **No window on Windows.** The window uses Microsoft Edge WebView2, included in Windows 11 and nearly all Windows 10 PCs. If missing, install the [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/).
- **Is the result perfect?** No. A scan becomes a traced draft: check room names and dimensions. A vector PDF (exported from CAD) keeps its lines, circles, arcs and layers almost unchanged.
- **Do my files leave the computer?** No. Everything runs locally.
- **Advanced settings** (folded): scale, layers (by PDF layer/colour or one layer), output folder, files to make (DWG+DXF or DXF only). Usually leave them as they are. Switch 한국어/English at the top right.

### Feedback

Tell us how it went, good or bad: **[send feedback](https://github.com/smdjoo-stack/pdf2dwg/issues/new?template=feedback.yml)**. You need a free GitHub account. Posts are public, so **please do not attach confidential drawings or personal information.**

### What improved in 1.1 (measured on the same 18 test drawings; no metric got worse)

- **Vector PDFs:** layers from the PDF's layers (or colours), real CIRCLE/ARC entities from circular curves, joined polylines, line weights and colours.
- **Korean text in scans:** PaddleOCR (PP-OCRv5 Korean, via RapidOCR) with Tesseract filling gaps (the desktop app carries a pinned Tesseract 5.5.6, so there is nothing to install). On the real scanned floor plan, exactly-read Korean room names rose from 4.8% to 28.6% and correctly read dimensions from 16 to 18. Method and all numbers: BENCH.md.

Everything below is for **advanced use**: the command-line tool, the AutoCAD command and the measurement records.

A local tool that turns PDF drawings (vector PDFs or scanned floor plans) and plan images (PNG, JPG, TIFF) into **editable DXF and DWG** files on your own machine. Nothing is sent to a cloud service. It comes as a Windows install script, a standalone command-line script, an AutoCAD command (`PDF2DWG`) and a Claude Code plugin (skill `pdf-to-dwg`).

**The output is a traced draft.** On scans it recovers much of the linework and some text, but room names, dimensions and scale must be checked and corrected by a person. Please read "Measured limits" first.

**What was tested:**

- **Tested:** run by hand on macOS 27 (Apple Silicon), and on every push on GitHub's Windows runner (windows-latest) and macOS runner (macos-latest). Both runners convert the same five inputs: the demo scan, the vector demo, and the demo sheet rendered at 124, 248 and 372 dpi. The run passes only if the results agree within stated tolerances. The Windows runner also tests `install.bat` (including the pinned Tesseract install), installing the release zip into a fresh user profile, and an output folder whose name has Korean letters and spaces. The runs are linked at the start of "Windows release changes" and listed in the repository's Actions tab.
- **Not tested:**
  - **The whole AutoCAD integration.** This covers saving DWG through `accoreconsole`, the `PDF2DWG` and `PDF2DWGSCALE` commands, and whether AutoCAD shows Hangul in Malgun Gothic. There is no AutoCAD on the build Mac or on GitHub runners.
  - **A real Windows desktop PC.** This covers the User Account Control prompt and company security software.
  - **Linux.**

### Windows release changes (2026-12-24)

CI run (all 70 parity checks within tolerance, same zip SHA-256 on both systems): run number 51614548948 of the windows-and-macos workflow in this repository's Actions tab

On another computer (Windows + AutoCAD) the output was reported as "lines missing or messy, Korean text broken or missing, size/scale wrong". These are the causes found or judged likely, and what was changed:

| Problem | Cause | Change |
|---|---|---|
| Korean text garbled | The text style font was `NotoSansCJK-Regular.ttc`, which Windows does not have. Text from vector PDFs used the `Standard` style, which cannot draw Hangul. | All text now uses the `PDF_OCR` style with Malgun Gothic (`malgun.ttf`), the Korean system font of Windows (change with `--text-font`). When AutoCAD writes the DWG, the Korean template is turned on automatically, so `Standard` gets the same font. **Not checked in AutoCAD itself.** |
| Korean/dimension text missing, messy lines | The old `install.bat` did not install Tesseract OCR. Recognition depended on whatever version the user installed, or failed without one. Unread text stays in the drawing as line strokes. | `install.bat` installs the official Tesseract 5.5.6 (SHA-256 checked) into `%LOCALAPPDATA%\pdf2dwg\tesseract`, and the converter uses that pinned copy first. |
| Wrong size/scale | When OCR could not read dimensions, the converter **silently assumed** a 1:100 sheet. | It now stops and says why (exit code 4). Give the scale with `--paper-scale` or `--mm-per-pixel`, or accept the assumption with `--allow-unverified-scale`. In that case the AutoCAD command `PDF2DWG` opens the drawing and tells you to run `PDF2DWGSCALE` (pick two points, type their real distance). |
| Results hard to compare between PCs | Nothing recorded which environment produced a file. | The JSON `environment` block records the OS, Python and package versions, PDFium, Tesseract path and version, OCR model SHA-256, the available DWG writers and the converter's SHA-256. Each page records its processing dpi, why that dpi was used, and the ppi of the scan inside the PDF. |

Quality trials, measured on 11 inputs: 5 made from the synthetic demo sheet, and 6 from one real floor plan and its variants. The real plan is third-party work and is not in the repository. Full tables are in BENCH.md outside the repository:

- **Source resolution check: adopted.** The converter measures the ppi of the scan inside a PDF and warns below 200 ppi ("rescan at 300 ppi or more"). The warning goes to the screen and to the JSON. **Choosing the processing dpi from that ppi was rejected.** The rule was 372 dpi at 187 ppi or more. Line F1@100 rose by 0.002–0.007, but room names fell (10→6, 9→6, 8→5 of 16). The default stays 248 dpi.
- **Korean font template turned on automatically when AutoCAD writes the DWG: adopted.** The font is Malgun Gothic. This was not tested in AutoCAD.
- **tessdata_best OCR models: rejected.** On the real scan, dimension values fell from 16 to 14 and the composite score from 0.432 to 0.415, and it ran about 1.8 times slower. On the four renderings of the same plan's CAD original at different resolutions, the composite rose on three and fell on one. The synthetic demo did not change.
- **No silent fallback when the scale cannot be measured: adopted** (table above).
- **AI upscaling (Real-ESRGAN ncnn, BSD-3-Clause): rejected.** On the real scan, line F1@50 rose (0.503→0.519), but room names fell from 1 to 0 and dimension values from 16 to 15. On the damaged test sheet OCR found a **wrong scale**, about 32% too small (alignment needed ×1.48). No `--enhance` option was added.

Nothing in this repository can raise the quality of the PDF itself. The surest way to better output is to **rescan the original at 300 ppi or more**. In the experiment, a 300 dpi source instead of 124 dpi raised line F1 by 0.04 (table 3 below).

### What it does

- Detects whether each PDF page is vector or scanned (raster). PNG/JPG/TIFF/BMP images are handled as one scanned page.
- Vector PDFs: extracts the PDF's own lines, curves and selectable text into DXF linework and TEXT.
- Scanned PDFs and images: deskew → binarize → line detection and skeletonization → lines/polylines. Tesseract OCR (Korean + English) reads labels and numbers into editable TEXT. When dimension numbers agree with the spacing of dimension marks, they are used to estimate the scale (mm per pixel) separately in x and y. Perspective distortion in phone photos is not corrected.
- Layers: `PDF_VECTOR`, `SCAN_LINE`, `SCAN_CURVE`, `POSSIBLE_WALL_EDGE` (a wall-candidate hypothesis only), `TEXT`, `DIM_TEXT`, `TITLE_FRAME`.
- Saves and audits the DXF with ezdxf, then writes the DWG with the first working writer in the order **AutoCAD (accoreconsole) → ODA File Converter → LibreDWG**. If one fails, the next is tried. With none installed it writes the DXF only and says so. The DWG is decoded back to DXF to check entity count and audit; when no DWG reader is installed, only the file header is checked. The checks are recorded in the accompanying JSON.
- `--template` copies only layers, text styles, dimension styles and paperspace frames named `TITLE_FRAME`/`SHEET_BORDER` from an existing DXF/DWG. It never imports the template's modelspace geometry. `--template korean-autocad` also gives the `Standard` style a Korean font (Malgun Gothic by default). It is turned on automatically when AutoCAD writes the DWG (`--no-auto-template` turns that off).
- PDFs are read with `pdfium` by default (pypdfium2, declared BSD-3-Clause and Apache-2.0 in its package metadata). `pymupdf` (AGPL-3.0) is an optional back end that must be installed separately. The default install contains no AGPL package. See "Choosing the PDF library".

### Measured limits (one real scanned floor plan)

These numbers were measured on one real architectural floor-plan scan (the PDF holds only JPEG strips at about 124 ppi, no fonts, no vectors), using a human-drafted CAD file of the same plan as ground truth. That drawing belongs to a third party and is **not included** in this repository. They come from one drawing and are not a guarantee for other drawings. The conversion algorithm that produced them is the same as `scripts/pdf2dwg.py` here. The numbers in 1) below were measured with the PyMuPDF path (the default at the time); after the dependency clean-up, `--pdf-backend pymupdf` reproduced them to the last digit (F1@50 0.4954358272334277, F1@100 0.621930028119068, dimensions 13/36). **With the current default, pdfium, the same plan scores** F1@50 0.503 (precision 0.407, recall 0.659), F1@100 0.636 (precision 0.489, recall 0.910), room names 1/16, dimension values 16/36, 5,367 entities, 0 audit errors. A re-run without options in a default install (no PyMuPDF) gave the same values.

**1) The original scan, converted as is (scale estimated by OCR)**

| Measure | Result |
|---|---|
| Line F1 at 50 mm tolerance | **0.495** (precision 0.391, recall 0.676). Stock Potrace baseline: 0.387 |
| Line F1 at 100 mm tolerance | **0.622** (precision 0.472, recall 0.913). Potrace: 0.529 |
| Room names (exact text at the right place) | **0 / 16** |
| Dimension values (right value at the right place) | **13 / 36**; 13 of the 17 spatially paired numbers were correct |
| Native associative dimensions (DIMENSION entities) recovered | **0 / 36** |
| Overall size (dimension span 13,400 × 9,400 mm) | Output 14,050.2 × 9,853.4 mm, error 650.2 × 453.4 mm. (The ground-truth structural outline is 13,840 × 9,640 mm.) |
| Scale needed to align | 0.9998 |
| Entities / audit | 6,131 in both DXF and DWG, 0 audit errors and 0 fixes. 293 editable text objects (38 numeric). These are OCR results, not verified room names. |

**2) The same plan as a deliberately degraded raster (blur, noise, rotation)**

| Measure | Result |
|---|---|
| Line F1 at 50 mm / 100 mm | 0.509 / 0.718 |
| Room names / dimension values | 0 / 16 · 0 / 36 |
| Scale | OCR calibration failed and fell back to 10.2419 mm/px. Alignment needed a scale of **2.6588**, so the output **is not usable in real millimetres** without manual calibration. |
| Entities / audit | 577, 0 audit errors |

**3) Source-resolution experiment**

The CAD file of the same plan was plotted at 1:100 on a 440 × 316 mm page into raster-only PDFs (clean synthetic rasters, an easier condition than a real scan). Every case was processed at 372 dpi with the known calibration 6.827956989 mm/px supplied. The 600 dpi source was also processed at 372 dpi, so this does not test a true 600 dpi conversion.

| Source dpi | F1@50 mm | F1@100 mm | Dimension values correct / 36 | Room names correct / 16 | Native DIMENSION / INSERT / HATCH | Entities | Convert seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| 124 clean | 0.706 | 0.764 | 35 / 36 | 5 / 16 | 0 / 0 / 0 | 4,475 | 9.62 |
| 300 clean | 0.748 | 0.803 | 34 / 36 | 9 / 16 | 0 / 0 / 0 | 4,549 | 10.97 |
| 600 clean | 0.759 | 0.811 | 35 / 36 | 6 / 16 | 0 / 0 / 0 | 4,438 | 10.53 |
| 300 with mild noise (σ=6) | 0.744 | 0.800 | 35 / 36 | 4 / 16 | 0 / 0 / 0 | 4,641 | 13.55 |

124 → 300 dpi raised F1 by 0.042 (50 mm) and 0.039 (100 mm); 300 → 600 dpi added only 0.011 and 0.008. Mild noise changed line F1 by less than 0.005 but cut correct room names from 9 to 4.

**In short**

- The tool creates **no DIMENSION (associative dimension), INSERT (block) or HATCH entities.** It writes lines (LINE, LWPOLYLINE) and TEXT only. Dimension numbers are plain editable text.
- On the real scan, 0 of 16 room names were exactly right. Korean room names must be checked and corrected by a person.
- Scale is found automatically only when OCR reliably reads at least two dimension witnesses. Otherwise supply `--mm-per-pixel` or `--paper-scale`, and check at least two known spans per axis against the JSON and the drawing.
- Wall topology, door swings, stairs and Korean font substitution need human review. Verify before any design or construction use.

### Choosing the PDF library (`--pdf-backend`)

The default is `pdfium` (pypdfium2). PyMuPDF is licensed under the GNU AGPL-3.0 or an Artifex commercial licence, so it is **optional**. The default install (`--setup`, `install.bat`) does not install it. The complete package list of the default environment and every package's licence metadata, with no AGPL licence among them, are recorded in `DEFAULT_ENV_LICENSES.txt`, outside the repository.

- To use PyMuPDF you must turn it on: install it with `python3 scripts/pdf2dwg.py --setup --with-pymupdf` (Windows: `install.bat -WithPyMuPDF`), then convert with `--pdf-backend pymupdf`. Without that install, `--pdf-backend pymupdf` prints the install command and stops with exit code 2. An environment with PyMuPDF installed is subject to PyMuPDF's AGPL-3.0 (or Artifex commercial) terms (`THIRD_PARTY.md`).

- pypdfium2 can do **both page rasterising and vector line/text extraction**. A synthetic test PDF covered rectangles, a quad, a circle, a Bézier curve, text at 0° and 90°, a scaled form XObject, and pages rotated 90° and 270°. The two back ends differed by at most 0.0000 mm at any line vertex, and the text was identical. One difference: PDFium yields rectangles as 4 LINEs where PyMuPDF yields one closed polyline.
- On one real scanned plan (not included): PyMuPDF F1@50 0.4954, F1@100 0.6219, dimensions 13/36, room names 0/16. PDFium F1@50 0.5028, F1@100 0.6358, dimensions 16/36, room names 1/16. That is one drawing only. Full table and commands are in `BACKEND_COMPARISON.md`, outside the repository.
- On the synthetic demo both score practically the same (table below).
- The converter imports only the library you select. The demo generator (`demo/generate.py`) and the benchmark control generator (`bench/make_controls.py`) also work without PyMuPDF, using pypdfium2.

### Synthetic demo (included, measured)

`demo/` contains only a **fictional floor plan** produced by `demo/generate.py`: a 9,600 × 7,200 mm outline, three rooms (STUDIO, LIBRARY, OFFICE), two doors and four dimensions, drawn at 1:50. The script writes a PDF that is a single 300 dpi grayscale image (`demo/plan.pdf`) and the ground-truth CAD (`demo/reference.dxf`, with walls, a door block, room labels and associative dimensions). With `--vector-pdf <path>` it also writes a vector PDF of the same sheet.

In this version the generator rasterises with PDFium instead of PyMuPDF, so `demo/plan.pdf` was regenerated. The drawing content (92 line segments with their positions and widths, 7 text strings with their font and positions) and the image size (2953 × 2363 px) are the same, but because a different renderer draws it, 94,377 of 6,977,939 pixels (1.35 %) changed grey value. `demo/reference.dxf` is unchanged. The table below was measured with the new `plan.pdf`.

Results from a fresh temporary HOME, from setup through conversion and benchmark (macOS 27.0.1, Apple Silicon arm64, Python 3.14.8). Setup was run once without uv (`python -m venv` + pip) and once with uv; the scores were identical. The raster demo was converted in auto mode with no options, the vector demo with `--paper-scale 50`.

| Candidate | F1@50 mm | F1@100 mm | Room names | Dimension values | Native dims | Composite | Audit errors | DWG reopen |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| This converter, raster PDF, pdfium (default) | 0.939 | 0.941 | 3/3 | 4/4 | 0/4 | 0.970 | 0 | OK |
| This converter, raster PDF, pymupdf (optional) | 0.939 | 0.941 | 3/3 | 4/4 | 0/4 | 0.970 | 0 | OK |
| This converter, vector PDF, pdfium (default) | 0.986 | 0.988 | 3/3 | 4/4 | 0/4 | 0.994 | 0 | — |
| This converter, vector PDF, pymupdf (optional) | 0.986 | 0.988 | 3/3 | 4/4 | 0/4 | 0.994 | 0 | — |
| Reference vs itself (positive control) | 1.000 | 1.000 | 3/3 | 4/4 | 4/4 | 1.000 | 0 | — |
| Empty DXF | 0.000 | 0.000 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |
| Image-only DXF | 0.000 | 0.000 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |
| Seeded random lines | 0.047 | 0.099 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |
| Stock Potrace | 0.944 | 0.945 | 0/3 | 0/4 | 0/4 | 0.000 | 0 | — |

- Raster demo (pdfium): OCR read the two horizontal "9600" dimensions (top and bottom) and set the scale to 5.12 mm/px (processed at 248 dpi) on its own. No vertical dimension was read, so the y axis reused the x value. The unaligned outline measured 9,600.8 × 7,199.8 mm (error 0.8 × 0.2 mm). The output has 147 entities (also 147 with pymupdf). The DWG was written by ODA File Converter and read back with LibreDWG.
- Vector demo: outline error 0.002 × 0.002 mm (pymupdf 0.002 × 0.003 mm).
- **This demo is a very clean, simple synthetic drawing and is far easier than the real scan above. Do not read the demo scores as real-world performance.** Its purpose is to prove that setup, conversion and scoring run end to end.
- On line overlap alone, Potrace scores slightly higher than this converter on the clean raster demo. The converter's difference is the editable text (room names, dimension values) and the millimetre scale.
- "Composite" is the harmonic mean of F1 at 100 mm and the combined recall of room names and dimension values.

### What you must install yourself

| Requirement | Purpose | Windows | macOS | Linux (untested) |
|---|---|---|---|---|
| Python 3.10–3.14 (3.11–3.14 on macOS) | runtime | https://www.python.org/downloads/windows/ | `brew install python` or python.org | distribution package + `python3-venv` |
| Tesseract OCR | reading scan text (not needed with `--no-ocr`) | **Nothing to do.** `install.bat` downloads the official 5.5.6 installer, checks its SHA-256 and installs it into `%LOCALAPPDATA%\pdf2dwg\tesseract` (Windows may ask for permission). Skip with `install.bat -NoTesseract` | `brew install tesseract` | `sudo apt install tesseract-ocr` |
| One DWG writer (otherwise DXF only) | writing DWG | AutoCAD (used automatically when present), or ODA File Converter (`winget install --id ODA.ODAFileConverter` or https://www.opendesign.com/guestfiles/oda_file_converter), or the LibreDWG Windows zip (https://github.com/LibreDWG/libredwg/releases; add the unzipped folder to PATH) | ODA File Converter (.dmg/.pkg) or `brew install libredwg` | ODA File Converter (.deb/.rpm) or LibreDWG built from source (no Debian/Ubuntu package was found) |
| uv (optional) | used for setup when present; otherwise `python -m venv` + pip | | | |

- The Tesseract OCR models (Korean, English) need no separate install: `--setup` downloads them and checks their SHA-256.
- ODA File Converter is a free download but proprietary, not open source. It is not included here; read ODA's terms before use.
- Lookup locations:
  - Tesseract: the `PDF2DWG_TESSERACT` environment variable, the pinned copy (`%LOCALAPPDATA%\pdf2dwg\tesseract`; macOS/Linux `~/.cache/pdf2dwg/tesseract`), PATH, then `C:\Program Files\Tesseract-OCR\`.
  - ODA: PATH, `/Applications/ODAFileConverter.app` on macOS, `C:\Program Files\ODA\ODAFileConverter*\` on Windows (the actual Windows install folder name was not verified; if yours differs, add it to PATH), and `/usr/bin/ODAFileConverter` or `/opt/ODAFileConverter*/` on Linux.
  - AutoCAD: the newest `C:\Program Files\Autodesk\AutoCAD 20xx\accoreconsole.exe`.

### Install — Windows (tested on GitHub's Windows runner; not on a real PC, not with AutoCAD)

1. Install Python 3.10–3.14 from python.org. In the installer keep the "py launcher" option or tick "Add python.exe to PATH".
2. Tesseract needs no separate install: `install.bat` in step 4 installs the pinned version.
3. Install one DWG writer. Skip this if AutoCAD is already installed. For ODA File Converter use the command or download page in the table.
4. Get this repository (unzip, or `git clone`) and double-click `install.bat` in its folder. The installer does the following:
   - finds Python;
   - copies the converter to `%LOCALAPPDATA%\pdf2dwg\app`;
   - downloads the official Tesseract 5.5.6 installer, checks its SHA-256 and installs it into `%LOCALAPPDATA%\pdf2dwg\tesseract`. Without internet, put that exact file (`tesseract-ocr-w64-setup-5.5.6.20261219.exe`) into a `third_party` folder next to `install.bat` and it is used instead;
   - creates the environment in `%LOCALAPPDATA%\pdf2dwg\venv`, installs the pinned packages and downloads the OCR models. PyMuPDF (AGPL-3.0) is not installed; to add the optional back end, run `install.bat -WithPyMuPDF` from a command prompt;
   - ends by printing `[OK]` or `[MISSING]` with an install hint for each item.
5. After installing anything marked `[MISSING]`, re-run only the check with `"%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.bat" --check`.
6. Convert: `"%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.bat" "C:\plans\floor plan 1.pdf" --out-dir "C:\plans\output"`. The `pdf2dwg.bat` in the repository folder works the same way.

To uninstall, delete `%LOCALAPPDATA%\pdf2dwg`. Paths with Korean letters or spaces are handled inside Python, and external programs get argument lists without a shell. Scan images reach Tesseract through standard input instead of a file path. When the output folder path is not ASCII-only, intermediate files go to an ASCII-only work folder. Conversion into `out 한글 폴더` was checked on GitHub's Windows runner.

### Install — macOS (tested) / Linux (untested)

1. Install the programs from the table.
2. One-time setup:

```sh
git clone <this repository> pdf-to-dwg && cd pdf-to-dwg
python3 scripts/pdf2dwg.py --setup
```

`--setup` does the following:

- Creates a `venv` environment in `$XDG_CACHE_HOME/pdf2dwg` (or `~/.cache/pdf2dwg`; on Windows `%LOCALAPPDATA%\pdf2dwg`), with uv when it is on PATH and with `python -m venv` otherwise.
- Installs the version-pinned Python packages from wheels only. PyMuPDF (AGPL-3.0) is not installed; it is added only by `--setup --with-pymupdf` (which also works on an existing install).
- Downloads the Tesseract Korean and English models (`tessdata_fast` 4.1.0) and checks their SHA-256.
- Prints an `[OK]`/`[MISSING]` checklist at the end.

If the Python you run is outside the supported range, uv (when present) finds or downloads a suitable Python. Without uv, setup stops and says what is needed. Later conversions re-launch themselves in that environment. Delete the folder to uninstall.

On the test machine (macOS 27.0.1), fresh-HOME installs measured:

- Without uv: 341 MB for the default install folder (399 MB with the optional PyMuPDF added). The pip download cache (`~/Library/Caches/pip`) was 104 MB after adding PyMuPDF.
- With uv: 270 MB for the default install folder (328 MB with the optional PyMuPDF added). The uv cache (`~/.cache/uv`) was 310 MB after adding PyMuPDF.

Python 3.11.17 also completed setup and the demo conversion with identical scores. **Python 3.10 is not supported on macOS**: the last scipy release for 3.10 (1.15.3) failed to import on this machine, and setup reports this immediately. On Windows and Linux, PyPI has 3.10 wheels for every pin, but this was not run. Per-package evidence is in `DEPS_EVIDENCE.txt`, outside the repository.

As a Claude Code plugin, adding this repository as a plugin registers the skill in `skills/pdf-to-dwg/SKILL.md`. The install steps above are still required. Plugin registration itself was not tested.

### Usage

```sh
python3 scripts/pdf2dwg.py /absolute/path/plan.pdf --out-dir /absolute/path/output
python3 scripts/pdf2dwg.py --check        # list missing tools
```

Outputs: `plan.dxf`, `plan.dwg` (when a DWG writer is available), `plan.json` (mode, scale evidence, entity counts, DXF audit, DWG reopen check). It stops rather than overwrite existing outputs. The JSON is placed last, so its presence means the conversion finished.

Exit codes:

- 0: success
- 1: conversion error. This includes the case where every DWG writer failed; the DXF and JSON are still written.
- 2: bad option or missing tool
- 3: `--setup` not done yet
- 4: the scale of a scan could not be measured. By default nothing is written. With `--allow-unverified-scale` the drawing is written at an assumed 1:100 sheet scale and the exit code is 4.

Main options:

| Option | Meaning |
|---|---|
| `--page N` | Only page N (1-based) |
| `--mode auto/raster/vector` | Force vector or scan handling |
| `--no-auto-scale` `--no-upright` `--no-join-text` | Vector PDFs: switch off the scale from the dimensions, the upright turn, or the joining of text pieces |
| `--pdf-backend pdfium/pymupdf` | PDF library (default pdfium; pymupdf only after `--setup --with-pymupdf`) |
| `--paper-scale 100` | Scale denominator (100 for 1:100). Without it a vector PDF is scaled from its dimensions; if they cannot be measured it keeps the paper size, with a warning. For scans it is used when OCR cannot measure the scale; without it the converter stops (exit code 4) |
| `--allow-unverified-scale` | When a scan's scale cannot be measured, write it at an assumed 1:100 instead of stopping (exit code 4, JSON `scale_verified: false`) |
| `--mm-per-pixel X` | Measured scan calibration at the chosen `--dpi` |
| `--dpi 124/186/248/300/372` | PDF scan processing resolution, default 248. Image files keep their own pixels and use their DPI tag when present, otherwise this value. Warns when the scan inside the PDF is below 200 ppi |
| `--lang kor+eng` | OCR languages |
| `--no-ocr` | Disable OCR (also disables text and OCR scale estimation) |
| `--template settings.dxf` / `--template korean-autocad` | Import layers, styles and frames only / give the `Standard` style a Korean font too (automatic when AutoCAD writes the DWG; `--no-auto-template` turns it off) |
| `--text-font FONT` | Font of the converted text (default `malgun.ttf`) |
| `--dwg-engine auto/autocad/oda/libredwg/none` | DWG writer. auto = AutoCAD → ODA → LibreDWG; none = DXF only |
| `--stem NAME` | Output file name |

### AutoCAD users

**The AutoCAD integration is untested.** There is no AutoCAD on the build Mac or on GitHub runners. The facts below are only those confirmed in Autodesk documentation; anything not confirmed is marked "unverified".

**What you do not need.** With full AutoCAD for Windows installed, ODA File Converter is not needed. `--dwg-engine auto` saves the DWG with the newest `C:\Program Files\Autodesk\AutoCAD <release>\accoreconsole.exe`. That is the default location given by Autodesk (https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core-Console/files/AUTOCAD_CORE_CONSOLE.html). The DWG format is `2010` by default (`AUTOCAD_DWG_VERSION` in `scripts/pdf2dwg.py`).

- Whether AutoCAD LT includes accoreconsole is **unverified**. LT users should install ODA File Converter or LibreDWG.
- The Core Console documentation describes `/i` only as opening a DWG. This tool opens the DXF with `/i` and saves it with `SAVEAS`, which is **unverified**.
- The `2010` SAVEAS format keyword was confirmed only in Autodesk's macOS 2025 help; the Windows side is **unverified** (https://help.autodesk.com/view/ACDMAC/2025/ENU/?guid=GUID-E2CEA3F2-43CA-41D0-A2C6-BACF2229715A).
- So if AutoCAD cannot save, ODA and then LibreDWG are tried automatically, and the failure is recorded under `dwg_writer_failures` in the JSON. When no other program can read the DWG back, only the file header is checked (`AC1024` for 2010 format).

**Loading the PDF2DWG command.** `install.bat` copies `%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.lsp`.

- For one session: in AutoCAD run `APPLOAD`, select that file, then type `PDF2DWG`.
- To load it every time, add it to the Startup Suite in the `APPLOAD` dialog. Full AutoCAD can also `(load "pdf2dwg.lsp")` from `acaddoc.lsp`, and AutoCAD LT from `acadltdoc.lsp`. LT does not read `acaddoc.lsp` (https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-LT-Customization/files/GUID-FDB4038D-1620-4A56-8824-D37729D42520.htm).

Running the command goes through these steps:

1. You pick a PDF, PNG or JPG.
2. `pdf2dwg.bat` converts it into a new folder next to the input (`<name>_pdf2dwg_<timestamp>`).
3. When the conversion finishes, the DWG opens, or the DXF if there is no DWG.

AutoCAD does not respond while it waits. If the converter is not installed, a message says to install it. On failure, it shows the exit code and the log file (`pdf2dwg-log.txt`).

**AutoCAD version limits.**

- AutoLISP runs in full AutoCAD.
- AutoCAD LT supports AutoLISP **from LT 2024** (https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-WhatsNew/files/GUID-5FB57480-C9BE-4E3D-BEDF-D86035928FFA.htm). The command cannot be used in LT 2023 or earlier.
- LT's AutoLISP restrictions are listed by Autodesk (https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-LT-AutoLISP/files/GUID-037BF4D4-755E-4A5C-8136-80E85CCEDF3E.htm).
- `startapp`, which this command uses, is supported in LT for Windows (https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-LT-AutoLISP-Reference/files/GUID-E2B683FE-43FB-4F5D-A9AE-809772FE8D3B.htm).
- **Unverified:**
  - Whether `startapp` waits for the program to finish. The command therefore assumes it does not, and checks every half second for the exit-code file the converter writes.
  - Whether `(command "_.DELAY" 500)` works from AutoLISP in LT. The `DELAY` command itself is in the LT documentation.
  - Opening a DXF with `vla-open`.

**PDFIMPORT or this tool?**

- For vector PDFs, try AutoCAD's own `PDFIMPORT` first. Autodesk documents that it imports the geometry, fills, raster images and TrueType text of a PDF.
- For scans and photos, use this tool. The same page says AutoCAD imports a PDF's raster images "but it doesn't support raster-to-vector conversion" (https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core/files/GUID-1202CC8A-364F-4E93-8E86-6F476CD83C72.htm).

**Korean font.** All converted text uses the `PDF_OCR` style with Malgun Gothic (`malgun.ttf`), the Korean font that every Windows since Vista includes. The Korean font template (`--template korean-autocad`) gives the `Standard` style the same font, so text typed later in AutoCAD also shows Hangul.

- When AutoCAD writes the DWG, the template is **turned on automatically** (`--no-auto-template` turns it off). The `PDF2DWG` command also turns it on by default. To turn it off, enter `(setq pdf2dwg:korean-template nil)`. `pdf2dwg.lsp` does not overwrite a value that is already set.
- To use SHX fonts instead, pass for example `--korean-font romans.shx --korean-bigfont whgtxt.shx`. `whgtxt.shx` is in Autodesk's list of Korean big fonts (whgdtxt.shx, whgtxt.shx, whtgtxt.shx, whtmtxt.shx) (https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Core/files/GUID-CBC3F683-06F3-4B9C-8747-D01F3C262956.htm). Whether an SHX big font shows the Unicode Hangul in this DXF is **unverified**.
- The old defaults were `NotoSansCJK-Regular.ttc`, and for the template `romans.shx` + `whgtxt.shx`, off by default. That font is not on Windows. This is the likely cause of the "Korean text broken" report.

**Fixing a drawing whose scale was not measured (`PDF2DWGSCALE`).** The `PDF2DWG` command passes `--allow-unverified-scale` to the converter. So when OCR cannot measure the scale, the drawing still opens at an assumed 1:100, with a message to fix the scale. In the opened drawing type `PDF2DWGSCALE`, pick two points whose real distance you know (for example both ends of a dimension line) and type that distance in mm. Model space is then scaled about the first point. **Not tested in AutoCAD.**

**Six-step manual test (Windows + AutoCAD).**

1. Run `install.bat` and check that the final checklist shows `[OK] DWG writer: autocad=C:\Program Files\Autodesk\AutoCAD 20xx\accoreconsole.exe`.
2. In a command prompt run `"%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.bat" "<repository>\demo\plan.pdf" --out-dir "%TEMP%\p2d test" --dwg-engine autocad`. Expect exit code 0, a `plan.dwg`, and in `plan.json` `dwg_reopen.exporter` = `autocad` and `header` = `AC1024`. If it fails, keep the console output and the JSON.
3. In AutoCAD, `APPLOAD` `%LOCALAPPDATA%\pdf2dwg\app\pdf2dwg.lsp` and check for the "PDF2DWG loaded" message.
4. Run `PDF2DWG` and pick `demo\plan.pdf`. After a short wait the drawing should open with the wall lines and the texts STUDIO, LIBRARY, OFFICE, 9600 and 7200. A folder `plan_pdf2dwg_<timestamp>` with `pdf2dwg-exit.txt` (content 0) should appear next to the PDF.
5. Run `PDF2DWG` again on a file whose folder and name contain Korean letters and spaces (for example `C:\시험 폴더\평면 도.pdf`, a plan with Korean room names). Check in `STYLE` that `Standard` and `PDF_OCR` use `malgun.ttf`, and that Korean text is not garbled.
6. Open a DXF converted with `--no-ocr --allow-unverified-scale`, run `PDF2DWGSCALE` on both ends of a dimension line with its real length, then measure another dimension with `DIST`. Report which step failed.

### Running the demo and benchmark

```sh
python3 scripts/pdf2dwg.py demo/plan.pdf --out-dir /tmp/pdf2dwg-demo
PY="${XDG_CACHE_HOME:-$HOME/.cache}/pdf2dwg/venv/bin/python"      # Windows: %LOCALAPPDATA%\pdf2dwg\venv\Scripts\python.exe
cd bench
"$PY" score.py /tmp/pdf2dwg-demo/plan.dxf --reference ../demo/reference.dxf \
  --dwg /tmp/pdf2dwg-demo/plan.dwg --evidence /tmp/pdf2dwg-demo/score.json
"$PY" make_controls.py ../demo/reference.dxf ../demo/plan.pdf /tmp/pdf2dwg-controls --potrace
"$PY" score.py /tmp/pdf2dwg-controls/random.dxf --reference ../demo/reference.dxf \
  --evidence /tmp/pdf2dwg-controls/random-score.json
```

- `score.py` fits a similarity transform (shift, rotation, scale) from the candidate DXF to the ground-truth DXF (in mm), then reports:
  - length-weighted line precision, recall and F1 at 50 mm and 100 mm;
  - outline size error;
  - room-name and dimension-value recall;
  - audit errors;
  - optionally (`--dwg`), a LibreDWG reopen of the DWG.

  Choose reference layers with `--reference-layer`, candidate layers with `--candidate-layer`, and room-label layers with `--room-layer` (default `ROOM_LABEL`). Dimension ground truth comes from the DIMENSION entities in the reference.
- `make_controls.py` builds the controls: empty DXF, image-only DXF, seeded random lines, and (with `--potrace`) a Potrace trace.
- Regenerate the demo with `"$PY" demo/generate.py <new folder> [--vector-pdf <new folder>/plan-vector.pdf]`. PyMuPDF is not needed. On the same machine the PDFs came out byte-identical; the tests compare image pixels and DXF entities.
- `make_controls.py --raster-dpi 124 248 372` also writes the sheet rendered at those resolutions (`raster-<dpi>.png`).
- `parity.py`: `collect` converts and scores the inputs with this PC's install and writes a summary JSON; `compare` checks two summaries against the tolerances written (with reasons) at the top of the file. The tolerances are entities 3%, line F1 0.01, OCR words 15% or 6, text, rooms and dimension values 1, and scale 0.5%. Processing dpi, scale source and mode must be equal.
- `.github/workflows/windows.yml` first makes the parity inputs once, on a Linux runner, and hands the same files to both systems. Made separately, they would already differ, because PDFium draws the demo PDF's Helvetica text with each system's substitute font (seen on the first run). It then runs on GitHub's windows-latest and macos-latest, and a final `parity` job compares the two results and the input SHA-256. The Windows job does the following:
  - runs the default `install.bat` and checks that the pinned Tesseract is installed, that PyMuPDF is absent, and that `--pdf-backend pymupdf` is refused with exit code 2;
  - installs the optional back end with `install.bat -WithPyMuPDF` and converts with it;
  - converts into a Korean folder name with spaces;
  - checks that `--no-ocr` stops with exit code 4 and writes no file;
  - converts and scores the five parity inputs;
  - builds the release zip, installs it into a fresh user profile and converts the demo.
  - The macOS job converts the same inputs and builds the same zip. Both zips must have the same SHA-256.
  - It does not install ODA File Converter by default, so it records "DWG writer not available in CI". The manual `try_oda` input tries a winget install, which accepts ODA's package terms on your behalf, so it is off by default.

### License

MIT License (`LICENSE`). The default install contains no AGPL package. The optional PyMuPDF back end (AGPL-3.0 or Artifex commercial licence) is installed only when you turn it on with `--setup --with-pymupdf` (Windows: `install.bat -WithPyMuPDF`), and is then subject to its own licence. For the third-party software used and its licences, see `THIRD_PARTY.md`. Neither this repository nor the release zip contains third-party binaries or model files. The Tesseract installer includes GPL/LGPL components, so it is not put in the zip: `install.bat` downloads it from the official release and checks its SHA-256. The desktop app zips are the exception: they carry Tesseract and only the libraries it loads. Every file in them and its licence is listed in `THIRD_PARTY_NOTICES.md`.
