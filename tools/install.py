#!/usr/bin/env python3
"""Install Orb Assistant for the current Windows user."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import venv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orb_assistant import config
from orb_assistant.codex import command_for_codex


def run(args, **kwargs):
    print("+", " ".join(str(x) for x in args), flush=True)
    return subprocess.run([str(x) for x in args], check=True, **kwargs)


def confirm(prompt, yes):
    return yes or input(prompt + " [y/N] ").strip().lower() in ("y", "yes")


def codex_compatible(command):
    try:
        version = subprocess.run([*command, "--version"], capture_output=True, text=True, timeout=15)
        match = re.search(r"(\d+)\.(\d+)\.(\d+)", version.stdout)
        if version.returncode or not match or tuple(map(int, match.groups())) < (0, 179, 0):
            return False
        help_result = subprocess.run([*command, "exec", "--help"], capture_output=True, text=True, timeout=15)
        return help_result.returncode == 0 and "--ignore-rules" in help_result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def find_codex():
    saved = config.load().get("codex_command")
    if isinstance(saved, list) and saved and all(isinstance(x, str) for x in saved) and codex_compatible(saved):
        return saved
    path = shutil.which("codex")
    if path:
        try:
            command = command_for_codex(path)
            if codex_compatible(command):
                return command
        except RuntimeError:
            pass
    return None


def install_codex(root):
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        raise RuntimeError("Node.js LTS and npm are required to install Codex. Rerun install.ps1.")
    npm_script = Path(npm).parent / "node_modules/npm/bin/npm-cli.js"
    if not npm_script.is_file():
        raise RuntimeError("Cannot locate npm's JavaScript entry point. Reinstall Node.js LTS.")
    prefix = root / "tools/npm"
    prefix.mkdir(parents=True, exist_ok=True)
    run([node, npm_script, "install", "--prefix", prefix, "--registry=https://registry.npmjs.org", "@openai/codex"])
    script = prefix / "node_modules/@openai/codex/bin/codex.js"
    if not script.is_file():
        raise RuntimeError("Codex npm entry point was not installed.")
    command = [node, str(script)]
    if not codex_compatible(command):
        raise RuntimeError("Installed Codex does not support the required safety options.")
    return command


def shortcuts(root, python):
    launcher = root / "run.cmd"
    launcher.write_text('@echo off\ncd /d "%~dp0app"\nstart "" "%~dp0venv\\Scripts\\pythonw.exe" -m orb_assistant\n',
                        encoding="utf-8")
    env = {**os.environ, "ORB_PYTHONW": str(python.with_name("pythonw.exe")), "ORB_APP": str(root / "app")}
    script = r"""
$ErrorActionPreference = 'Stop'
$w = New-Object -ComObject WScript.Shell
$start = [Environment]::GetFolderPath('Programs')
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
foreach ($dir in @($start, $desktop)) {
    if ($dir -and (Test-Path $dir)) {
        $s = $w.CreateShortcut((Join-Path $dir 'Orb Assistant.lnk'))
        $s.TargetPath = $env:ORB_PYTHONW
        $s.Arguments = '-m orb_assistant'
        $s.WorkingDirectory = $env:ORB_APP
        $s.Save()
    }
}
"""
    run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env=env)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--voice", action="store_true", help="Install optional local dictation packages")
    parser.add_argument("--yes", action="store_true", help="Accept the displayed installation plan")
    parser.add_argument("--skip-login", action="store_true", help="Do not offer Codex sign-in")
    parser.add_argument("--no-shortcuts", action="store_true")
    args = parser.parse_args()
    if os.name != "nt":
        raise RuntimeError("This installer currently supports Windows only.")
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or newer is required.")
    source = args.source.resolve()
    root = config.app_dir().resolve()
    command = find_codex()
    print("Install Orb Assistant to", root)
    print("Install Python packages from PyPI:", "desktop and voice" if args.voice else "desktop")
    print("Codex:", "reuse compatible installation" if command else "install @openai/codex from npm")
    print("Create Desktop and Start menu shortcuts:", "no" if args.no_shortcuts else "yes")
    print("Questions, recent chat and attached images are sent to OpenAI through Codex.")
    if not confirm("Proceed with installation?", args.yes):
        return
    root.mkdir(parents=True, exist_ok=True)
    app = root / "app"
    app.mkdir(exist_ok=True)
    if source != app:
        shutil.copytree(source / "orb_assistant", app / "orb_assistant", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    shutil.copytree(source / "assets", root / "assets", dirs_exist_ok=True)
    env = root / "venv"
    if not env.exists():
        print("Creating isolated Python environment", flush=True)
        venv.EnvBuilder(with_pip=True).create(env)
    python = env / "Scripts/python.exe"
    requirements = source / ("requirements-voice.txt" if args.voice else "requirements.txt")
    run([python, "-m", "pip", "install", "-r", requirements])
    if not command:
        command = install_codex(root)
    settings = config.load()
    settings["codex_command"] = command
    settings.setdefault("rainbow", True)
    config.save(settings)
    if not args.no_shortcuts:
        shortcuts(root, python)
    try:
        signed_in = subprocess.run([*command, "login", "status"], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=15).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        signed_in = False
    if not signed_in and not args.skip_login and confirm("Sign in to Codex now?", args.yes):
        run([*command, "login"])
    print("Installed. Launch Orb Assistant from the Start menu or Desktop.")
    print("App directory:", root)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired, EOFError) as exc:
        print("Installation failed:", exc, file=sys.stderr)
        raise SystemExit(1)
