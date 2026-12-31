# Run from a checkout or with: irm .../install.ps1 | iex
$ErrorActionPreference = 'Stop'
$InstallArgs = @($args)
$TempDir = $null
try {
    $Source = $PSScriptRoot
    if (-not $Source -or -not (Test-Path (Join-Path $Source 'tools/install.py'))) {
        $TempDir = Join-Path ([IO.Path]::GetTempPath()) ('orb-setup-' + [guid]::NewGuid())
        New-Item -ItemType Directory -Path $TempDir | Out-Null
        $Zip = Join-Path $TempDir 'source.zip'
        Invoke-WebRequest 'https://github.com/helo-pro/orb-assistant-desktop/archive/refs/heads/main.zip' -OutFile $Zip
        Expand-Archive -LiteralPath $Zip -DestinationPath $TempDir
        $Source = Join-Path $TempDir 'orb-assistant-desktop-main'
    }
    function Refresh-Path {
        $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' +
                    [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
    }
    function Find-Python {
        $Candidates = @()
        foreach ($Name in @('py.exe', 'python.exe', 'python3.exe')) {
            foreach ($Command in @(Get-Command $Name -All -ErrorAction SilentlyContinue)) {
                if ($Command.Source -and $Command.Source -notlike '*\WindowsApps\*') {
                    $Candidates += $Command.Source
                }
            }
        }
        foreach ($Version in @('312','313','314','311','310')) {
            foreach ($Base in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles")) {
                $Candidate = Join-Path $Base "Python$Version\python.exe"
                if (Test-Path -LiteralPath $Candidate) { $Candidates += $Candidate }
            }
        }
        foreach ($Candidate in $Candidates) {
            $Flags = @()
            if ([IO.Path]::GetFileName($Candidate) -ieq 'py.exe') { $Flags = @('-3') }
            try {
                # Capture native stderr without turning a failed probe into a terminating error.
                $Start = New-Object System.Diagnostics.ProcessStartInfo
                $Start.FileName = $Candidate
                $Start.Arguments = (($Flags + @('-c', '"import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"')) -join ' ')
                $Start.UseShellExecute = $false
                $Start.CreateNoWindow = $true
                $Start.RedirectStandardError = $true
                $Start.RedirectStandardOutput = $true
                $Process = [Diagnostics.Process]::Start($Start)
                if (-not $Process.WaitForExit(10000)) { $Process.Kill(); continue }
                if ($Process.ExitCode -eq 0) { return @($Candidate) + $Flags }
            } catch { continue }
        }
        return @()
    }
    $PythonCmd = @(Find-Python)
    $Codex = Get-Command -Name codex.exe,codex.cmd -ErrorAction SilentlyContinue | Select-Object -First 1
    $NeedCodex = -not $Codex
    if ($Codex) {
        try {
            $CodexHelp = (& $Codex.Source exec --help 2>$null | Out-String)
            $NeedCodex = ($LASTEXITCODE -ne 0) -or ($CodexHelp -notmatch '--ignore-rules')
        } catch { $NeedCodex = $true }
    }
    $NeedNode = $NeedCodex -and
                (-not (Get-Command node -ErrorAction SilentlyContinue) -or -not (Get-Command npm -ErrorAction SilentlyContinue))
    if (-not $PythonCmd.Count -or $NeedNode) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw 'Install Python 3.10+ and Node.js LTS from their official sites, then rerun. winget was not found.'
        }
        Write-Host 'Missing prerequisites will be installed with winget.'
        if ($InstallArgs -notcontains '--yes') {
            $Reply = Read-Host 'Continue with system package installation? [y/N]'
            if ($Reply -notin @('y','Y','yes')) { return }
        }
        if (-not $PythonCmd.Count) {
            & winget install --id Python.Python.3.12 --exact --source winget
            if ($LASTEXITCODE -ne 0) { throw 'Python installation failed.' }
        }
        if ($NeedNode) {
            & winget install --id OpenJS.NodeJS.LTS --exact --source winget
            if ($LASTEXITCODE -ne 0) { throw 'Node.js installation failed.' }
        }
        Refresh-Path
        $PythonCmd = @(Find-Python)
    }
    if (-not $PythonCmd.Count) { throw 'Python was not found. Open a new terminal and rerun.' }
    $PythonExe = $PythonCmd[0]
    $PythonArgs = @($PythonCmd | Select-Object -Skip 1)
    & $PythonExe @PythonArgs (Join-Path $Source 'tools/install.py') --source $Source @InstallArgs
    if ($LASTEXITCODE -ne 0) { throw 'Orb Assistant installation failed.' }
}
finally {
    if ($TempDir -and (Test-Path $TempDir)) { Remove-Item -LiteralPath $TempDir -Recurse -Force }
}
