# PDF-to-DWG installer for Windows (Windows PowerShell 5.1 or PowerShell 7).
# 1. finds Python 3.10-3.14 (python/python3 on PATH first, then the py launcher; Store alias stubs are skipped)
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

function Invoke-Probe([string]$exe, [string[]]$pre) {
    # Runs "$exe $pre -c <version code>" through System.Diagnostics.Process, not the PowerShell call operator:
    # Windows PowerShell 5.1 strips embedded double quotes from native arguments and, with
    # $ErrorActionPreference = 'Stop', turns native stderr into terminating errors. A timeout guards against the
    # Windows Store alias stub (WindowsApps\python.exe), which can open the Store instead of running Python.
    # Returns @(version or $null, message).
    $code = "import sys;print('%d.%d.%d'%sys.version_info[:3])"
    $argList = @($pre) + @('-c', $code) | Where-Object { $_ }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = (($argList | ForEach-Object { '"' + $_ + '"' }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    try {
        $p = [System.Diagnostics.Process]::Start($psi)
    } catch {
        return @($null, "cannot start: $($_.Exception.Message)")
    }
    $outTask = $p.StandardOutput.ReadToEndAsync()
    $errTask = $p.StandardError.ReadToEndAsync()
    if (-not $p.WaitForExit(20000)) {
        try { $p.Kill() } catch { }
        return @($null, 'no answer within 20 s (Windows Store alias stub?)')
    }
    $p.WaitForExit()
    $out = "$($outTask.Result)".Trim()
    $err = "$($errTask.Result)".Trim()
    if ($p.ExitCode -ne 0) {
        $first = ($err -split "`n" | Select-Object -First 1)
        return @($null, "exit $($p.ExitCode) $first".Trim())
    }
    $line = ($out -split "`n" | Where-Object { $_.Trim() -match '^\d+\.\d+\.\d+$' } | Select-Object -Last 1)
    if (-not $line) { return @($null, "unexpected output '$out'") }
    $v = [version]($line.Trim())
    if ($v -ge [version]'3.10.0' -and $v -lt [version]'3.15.0') { return @("$v", "Python $v") }
    return @($null, "Python $v is outside 3.10 to 3.14")
}

Write-Host 'PDF-to-DWG installer'
Write-Host 'Looking for Python 3.10 to 3.14:'
$python = $null
$version = $null
$candidates = New-Object System.Collections.ArrayList
$seen = @{}
function Add-Candidate([string]$exe, [string[]]$pre) {
    $key = ((@($exe) + @($pre)) -join ' ').ToLowerInvariant()
    if ($seen.ContainsKey($key)) { return }
    $seen[$key] = $true
    [void]$candidates.Add(@{ Exe = $exe; Pre = @($pre) })
}
# 1. python.exe / python3.exe on PATH (every match, in PATH order)
foreach ($name in 'python', 'python3') {
    foreach ($c in @(Get-Command $name -All -CommandType Application -ErrorAction SilentlyContinue)) {
        if ($c.Path) { Add-Candidate $c.Path @() }
    }
}
# 2. the py launcher: newest supported version first, then every interpreter it lists (py -0p)
$pyCmd = Get-Command py -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if ($pyCmd) {
    foreach ($minor in 14, 13, 12, 11, 10) { Add-Candidate $pyCmd.Path @("-3.$minor") }
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $pyCmd.Path
        $psi.Arguments = '-0p'
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $p = [System.Diagnostics.Process]::Start($psi)
        $listTask = $p.StandardOutput.ReadToEndAsync()
        [void]$p.StandardError.ReadToEndAsync()
        if ($p.WaitForExit(20000)) {
            foreach ($l in ("$($listTask.Result)" -split "`n")) {
                if ($l -match '([A-Za-z]:\\.*?\.exe)\s*$') { Add-Candidate $Matches[1] @() }
            }
        } else { try { $p.Kill() } catch { } }
    } catch { }
} else {
    Write-Host '  py launcher: not found'
}
foreach ($c in $candidates) {
    $label = ((@($c.Exe) + $c.Pre) -join ' ')
    if ($c.Exe -match '\\WindowsApps\\') { $label += ' [Windows Store alias]' }
    $r = Invoke-Probe $c.Exe $c.Pre
    if ($r[0]) {
        Write-Host "  $label -> OK, $($r[1])"
        $version = $r[0]
        $python = @($c.Exe) + $c.Pre
        break
    }
    Write-Host "  $label -> $($r[1])"
}
if (-not $python) {
    if ($candidates.Count -eq 0) { Write-Host '  no python.exe, python3.exe or py launcher found' }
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
# Native stderr (pip warnings) must not stop the script under Windows PowerShell 5.1.
$ErrorActionPreference = 'Continue'
& $exe @rest -X utf8 (Join-Path $app 'pdf2dwg.py') @setupArgs
$setup = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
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
