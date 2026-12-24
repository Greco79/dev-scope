import subprocess
from pathlib import Path


def git(repo: Path, *args: str, input_data: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_data,
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode().strip())
    return result.stdout


def require_clean(repo: Path) -> None:
    if git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError(f"仓库存在未提交或未跟踪文件：{repo}")


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").decode().strip()


def collect_patch(worktree: Path, patch_path: Path) -> tuple[int, int]:
    git(worktree, "add", "-A")
    patch = git(worktree, "diff", "--cached", "--binary")
    patch_path.write_bytes(patch)
    lines = git(worktree, "diff", "--cached", "--numstat").decode().splitlines()
    changed_lines = 0
    for line in lines:
        added, deleted, _ = line.split("\t", 2)
        if added == "-" or deleted == "-":
            raise RuntimeError("当前版本不接纳二进制文件变更")
        changed_lines += int(added) + int(deleted)
    return len(lines), changed_lines
