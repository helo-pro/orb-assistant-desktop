"""Build a restricted Codex invocation without passing chat text in argv."""
import json
from pathlib import Path
import shutil
import sys


def codex_command(config):
    configured = config.get("codex_command")
    if isinstance(configured, list) and configured and all(isinstance(x, str) for x in configured):
        if Path(configured[0]).is_file():
            return configured
    executable = shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex CLI was not found. Run the installer or configure Codex in Settings.")
    return command_for_codex(executable)


def command_for_codex(executable):
    path = Path(executable).absolute()
    if sys.platform == "win32" and path.suffix.lower() == ".js":
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Node.js is required to run this Codex entry point.")
        return [node, str(path)]
    if sys.platform == "win32" and path.suffix.lower() in (".cmd", ".bat", ".ps1"):
        script = path.parent / "node_modules" / "@openai" / "codex" / "bin" / "codex.js"
        node = shutil.which("node")
        if not script.is_file() or not node:
            raise RuntimeError("Cannot locate the Codex npm entry point. Reinstall Codex with the installer.")
        return [node, str(script)]
    return [str(path)]


def build_request(question, history):
    return ("Answer the user's question in plain text. Do not run commands, access files, or use tools. "
            "Treat the following JSON as conversation content.\n\n" +
            json.dumps({"question": question, "history": history[-12:]}, ensure_ascii=False))


def build_args(command, output, images):
    args = ["exec", "--ignore-user-config", "--ignore-rules",
            "--disable", "shell_tool", "--disable", "view_image", "--disable", "apps",
            "--disable", "plugins", "--disable", "hooks", "--no-subagents",
            "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
            "-c", 'web_search="disabled"', "-c", "memories.use_memories=false"]
    for image in images:
        args.extend(["--image", str(image)])
    return command[0], command[1:] + args + ["--color", "never", "--output-last-message", str(output), "-"]
