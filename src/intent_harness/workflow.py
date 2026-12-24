import json
import shlex
import subprocess
from pathlib import Path
from uuid import uuid4

from .codex_runner import run_codex
from .git import collect_patch, git, head, require_clean


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def analyze(repo: Path, request: str, runs_dir: Path | None) -> Path:
    repo = repo.resolve()
    require_clean(repo)
    base_commit = head(repo)
    root = runs_dir.resolve() if runs_dir else repo.parent / f".{repo.name}-intent-runs"
    if root == repo or repo in root.parents:
        raise RuntimeError("运行记录目录必须位于目标仓库之外")
    run_dir = root / uuid4().hex[:12]
    run_dir.mkdir(parents=True)
    task = {"repo_path": str(repo), "request_text": request, "base_commit": base_commit}
    write_json(run_dir / "task.json", task)
    prompt = (
        "只读分析以下需求。区分用户判断、已核实事实和待验证问题；"
        "给出代码位置与证据，并建议可执行的验收条件。不要修改文件。\n\n"
        f"原始需求：{request}"
    )
    exit_code = run_codex(repo, prompt, "read-only", run_dir)
    if exit_code:
        raise RuntimeError(f"Codex 分析失败，日志：{run_dir / 'agent.err'}")
    (run_dir / "response.md").rename(run_dir / "analysis.md")
    return run_dir


def run(run_dir: Path, acceptance: list[str], test_commands: list[str]) -> dict:
    run_dir = run_dir.resolve()
    if (run_dir / "result.json").exists():
        raise RuntimeError("该任务已经执行过")
    task = read_json(run_dir / "task.json")
    repo = Path(task["repo_path"])
    require_clean(repo)
    if head(repo) != task["base_commit"]:
        raise RuntimeError("目标仓库的基础提交已变化，请重新分析")
    task["acceptance_conditions"] = acceptance
    task["test_commands"] = test_commands
    write_json(run_dir / "task.json", task)
    worktree = run_dir / "workspace"
    git(repo, "worktree", "add", "--detach", str(worktree), task["base_commit"])
    prompt = (
        "根据以下需求和只读分析，在当前工作区实现最小必要变更。"
        "保持验收条件，不删除或削弱现有测试。\n\n"
        f"原始需求：{task['request_text']}\n"
        f"验收条件：{json.dumps(acceptance, ensure_ascii=False)}\n\n"
        f"只读分析：\n{(run_dir / 'analysis.md').read_text()}"
    )
    exit_code = run_codex(worktree, prompt, "workspace-write", run_dir)
    changed_files, changed_lines = collect_patch(worktree, run_dir / "patch.diff")
    tests = run_tests(worktree, test_commands, run_dir) if exit_code == 0 and changed_files else []
    if exit_code:
        status = "agent_failed"
    elif changed_files == 0:
        status = "no_changes"
    elif any(item["exit_code"] for item in tests):
        status = "tests_failed"
    else:
        status = "tests_passed"
    result = {
        "status": status,
        "agent_exit_code": exit_code,
        "changed_files": changed_files,
        "changed_lines": changed_lines,
        "tests": tests,
        "applied": False,
    }
    write_json(run_dir / "result.json", result)
    return result


def run_tests(workspace: Path, commands: list[str], output_dir: Path) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for index, command in enumerate(commands, start=1):
        result = subprocess.run(shlex.split(command), cwd=workspace, capture_output=True, text=True)
        log_path = output_dir / f"test-{index}.log"
        log_path.write_text(result.stdout + result.stderr)
        results.append({"command": command, "exit_code": result.returncode, "log": str(log_path)})
    return results


def apply(run_dir: Path) -> dict:
    run_dir = run_dir.resolve()
    task = read_json(run_dir / "task.json")
    result = read_json(run_dir / "result.json")
    if result["status"] != "tests_passed" or result["applied"]:
        raise RuntimeError("只有通过测试且尚未应用的方案可以接纳")
    repo = Path(task["repo_path"])
    require_clean(repo)
    if head(repo) != task["base_commit"]:
        raise RuntimeError("目标仓库的基础提交已变化，不能应用补丁")
    patch = (run_dir / "patch.diff").read_bytes()
    git(repo, "apply", "--check", "-", input_data=patch)
    git(repo, "apply", "-", input_data=patch)
    result["applied"] = True
    write_json(run_dir / "result.json", result)
    result["post_apply_tests"] = run_tests(repo, task["test_commands"], run_dir / "post-apply")
    write_json(run_dir / "result.json", result)
    if any(item["exit_code"] for item in result["post_apply_tests"]):
        raise RuntimeError(f"补丁已应用，但复验失败；日志：{run_dir / 'post-apply'}")
    return result
