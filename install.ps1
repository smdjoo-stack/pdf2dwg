# PDF-to-DWG installer for Windows (Windows PowerShell 5.1 or PowerShell 7).
# 1. finds Python 3.10-3.14 (py launcher first, then python/python3 on PATH)
# 2. copies the converter, pdf2dwg.bat and the AutoCAD command to %LOCALAPPDATA%\pdf2dwg\app
# 3. runs "pdf2dwg.py --setup": virtual environment under %LOCALAPPDATA%\pdf2dwg\venv, pinned packages,
#    Tesseract Korean/English models with pinned SHA-256. The default install has no AGPL package.
#    install.bat -WithPyMuPDF also installs the optional PyMuPDF back end (AGPL-3.0) via --setup --with-pymupdf.
# 4. reports Tesseract and DWG writers (AutoCAD, ODA File Converter, LibreDWG) as OK or MISSING
# Nothing is installed outside %LOCALAPPDATA%\pdf2dwg. Uninstall: delete that folder.
# This file is ASCII only on purpose (Windows PowerShell 5.1 reads BOM-less files as ANSI).
param([switch]$WithPyMuPDF)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Join-Path $env:LOCALAPPDATA 'pdf2dwg'
$app = Join-Path $root 'app'

function Test-Python([string[]]$cmd) {
    # Returns the version string when $cmd runs a CPython 3.10-3.14, else $null.
    try {
        $exe = $cmd[0]
        $rest = @()
        if ($cmd.Length -gt 1) { $rest = $cmd[1..($cmd.Length - 1)] }
        $out = & $exe @rest -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $v = [version]("$out".Trim())
        if ($v -ge [version]'3.10' -and $v -le [version]'3.14') { return "$v" }
    } catch { }
    return $null
}

Write-Host 'PDF-to-DWG installer'
$python = $null
$candidates = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($minor in 14, 13, 12, 11, 10) { $candidates += , @('py', "-3.$minor") }
}
foreach ($name in 'python', 'python3') {
    $found = Get-Command $name -ErrorAction SilentlyContinue
    if ($found) { $candidates += , @($found.Source) }
}
foreach ($cmd in $candidates) {
    $version = Test-Python $cmd
    if ($version) { $python = $cmd; break }
}
if (-not $python) {
    Write-Host '[MISSING] Python 3.10 to 3.14. Install it from https://www.python.org/downloads/windows/'
    Write-Host '          (tick "Add python.exe to PATH" or keep the "py launcher" option), then run install.bat again.'
    exit 2
}
Write-Host "[OK] Python $version : $($python -join ' ')"

New-Item -ItemType Directory -Force -Path $app | Out-Null
Copy-Item -Force (Join-Path $here 'scripts\pdf2dwg.py') (Join-Path $app 'pdf2dwg.py')
Copy-Item -Force (Join-Path $here 'pdf2dwg.bat') (Join-Path $app 'pdf2dwg.bat')
Copy-Item -Force (Join-Path $here 'autocad\pdf2dwg.lsp') (Join-Path $app 'pdf2dwg.lsp')
Write-Host "[OK] Converter copied to $app"

$exe = $python[0]
$rest = @()
if ($python.Length -gt 1) { $rest = $python[1..($python.Length - 1)] }
$setupArgs = @('--setup')
if ($WithPyMuPDF) {
    Write-Host 'Optional PyMuPDF back end requested (AGPL-3.0 licence, see THIRD_PARTY.md).'
    $setupArgs += '--with-pymupdf'
}
& $exe @rest -X utf8 (Join-Path $app 'pdf2dwg.py') @setupArgs
$setup = $LASTEXITCODE
if ($setup -ne 0) {
    Write-Host "Setup failed (exit $setup). Read the messages above, fix the cause and run install.bat again."
    exit $setup
}

Write-Host ''
Write-Host 'Next steps:'
Write-Host "  Convert:  `"$app\pdf2dwg.bat`" `"C:\path\plan.pdf`" --out-dir `"C:\path\output`""
Write-Host "  AutoCAD:  APPLOAD -> $app\pdf2dwg.lsp, then type PDF2DWG"
Write-Host '  Items marked MISSING above must be installed by you (see README).'
exit 0
