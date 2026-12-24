import subprocess
from pathlib import Path


def run_codex(workspace: Path, prompt: str, sandbox: str, output_dir: Path) -> int:
    response_path = output_dir / "response.md"
    result = subprocess.run(
        [
            "codex", "exec", "--cd", str(workspace),
            "--sandbox", sandbox, "--ephemeral",
            "--output-last-message", str(response_path), "-",
        ],
        input=prompt,
        text=True,
        capture_output=True,
    )
    (output_dir / "agent.log").write_text(result.stdout)
    (output_dir / "agent.err").write_text(result.stderr)
    return result.returncode
