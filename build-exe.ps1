$ErrorActionPreference = 'Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Build this executable on Windows.' }
Push-Location $PSScriptRoot
try {
    py -3 -m venv .build-venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create build environment.' }
    & .\.build-venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
    if ($LASTEXITCODE -ne 0) { throw 'Could not install build dependencies.' }
    & .\.build-venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name OrbAssistant orb_assistant_launcher.py
    if ($LASTEXITCODE -ne 0) { throw 'Executable build failed.' }
    Write-Host 'Created dist\OrbAssistant.exe'
}
finally { Pop-Location }
