# Builds CVora.exe (PyInstaller), runs its self-test, then builds the installer (Inno Setup).
# Usage:  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# keep all temporary build files off the (small) system drive
$env:TEMP = "$Root\.cache\tmp"; $env:TMP = $env:TEMP
New-Item -ItemType Directory -Force $env:TEMP | Out-Null

$py = "$Root\.venv\Scripts\python.exe"
if (-not (Test-Path "$Root\tools\tectonic\tectonic.exe")) { throw "tools\tectonic\tectonic.exe missing (see docs\DEVELOPMENT.md)" }
if (-not (Test-Path "$Root\.cache\tectonic\formats")) { throw ".cache\tectonic is empty: run the test suite once to fill the LaTeX cache" }

& $py -m PyInstaller --noconfirm --clean --log-level WARN --distpath "$Root\dist" --workpath "$Root\build" "$Root\packaging\cvora.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

# the unpacked browser extension ships next to CVora.exe
Copy-Item -Recurse -Force "$Root\extension" "$Root\dist\CVora\extension"

# self-test the frozen build in an isolated data folder
$env:CVORA_HOME = "$Root\.cache\selftest-home"
Remove-Item -Recurse -Force $env:CVORA_HOME -ErrorAction SilentlyContinue
$p = Start-Process -FilePath "$Root\dist\CVora\CVora.exe" -ArgumentList "--selftest" -Wait -PassThru
Get-Content "$env:CVORA_HOME\logs\selftest.json"
if ($p.ExitCode -ne 0) { throw "Self-test failed" }
Remove-Item Env:\CVORA_HOME

$iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $iscc /Q "$Root\packaging\cvora.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
Get-ChildItem "$Root\dist\installer\*.exe" | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}}
