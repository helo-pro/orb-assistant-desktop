# Orb Assistant for Windows

![Orb Assistant artwork](assets/preview.png)

A standalone Windows desktop assistant with a floating aurora orb, Codex chat, image attachments, screen capture and optional local dictation. No Serpantinum installation is needed.

## Install

Open **PowerShell** as your normal Windows user and run

```powershell
irm https://raw.githubusercontent.com/helo-pro/orb-assistant-desktop/main/install.ps1 | iex
```

The script downloads this repository, checks for Python and Codex, and offers to install missing prerequisites using Windows Package Manager (`winget`). It creates an isolated Python environment, installs the desktop dependencies and installs Codex from the official npm package when needed. It creates Desktop and Start menu shortcuts and offers Codex sign-in. Review the displayed plan before proceeding. Windows may ask for permission to install prerequisites.

If `winget` is unavailable, install [Python 3.12](https://www.python.org/downloads/windows/) and [Node.js LTS](https://nodejs.org/) first, then rerun the command. An existing compatible Codex CLI can be reused. Codex requires an account with access.

### Optional microphone dictation

Clone or download the repository, open PowerShell in its folder and run

```powershell
.\install.ps1 --voice
```

This installs the optional local speech packages. The first dictation asks before downloading the Whisper model. Audio is transcribed locally. Review the transcript before sending it. Hands-free voice commands are disabled.

### Installer options

From a local checkout, `install.ps1` accepts `--voice`, `--yes`, `--skip-login` and `--no-shortcuts`. Use `--yes` only after reviewing the installation plan. Re-running the installer updates the installed application and reuses a compatible Codex installation. Settings are kept in `%LOCALAPPDATA%\OrbAssistant`.

## Use

- Open **Orb Assistant** from the Desktop or Start menu shortcut.
- Click the orb or press **Ctrl+Alt+Space** to toggle it. The shortcut is registered while the app is running and may be unavailable if another app owns it.
- Type a question and press **Enter** or click the send arrow.
- Click the camera to capture the current monitor, use the attachment button to choose images, or paste an image with **Ctrl+V** in the input field.
- Review the thumbnails before sending. Click a thumbnail to remove it. You can attach up to eight PNG, JPEG or WebP images, each up to 20 MiB.
- Follow up from the answer card or choose **New** to clear the conversation. Right-click the orb or use the tray menu for settings and to quit.

Screen capture is initiated only when you click the camera. Protected windows may appear blank in Windows captures.

## Privacy

Questions, recent chat history and explicitly attached images are sent to OpenAI through Codex. The app asks for confirmation before the first send. It ignores custom Codex providers and uses restricted Codex tool settings. Chat text is sent to the local Codex process over standard input. Temporary image copies are removed when detached, when starting a new chat, or on normal exit. Codex handles its own sign-in.

## Windows executable

The **Windows build and tests** workflow builds a portable `OrbAssistant.exe` as a workflow artifact. It needs a compatible Codex CLI and sign-in. The executable build contains the desktop UI, and optional dictation is available through the Python installation above. To build the executable on Windows, run

```powershell
.\build-exe.ps1
```

The executable appears in `dist\OrbAssistant.exe`. Builds are unsigned.

## Development

Use Python 3.12 on Windows.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m orb_assistant
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The tests use a mock Codex process and an offscreen Qt window. The app uses PySide6 Essentials. Optional dictation uses sounddevice and faster-whisper.

## License

MIT. See [LICENSE](LICENSE). Third-party software and models retain their own licenses.
