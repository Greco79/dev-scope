import argparse
from pathlib import Path

from .workflow import analyze, apply, run


def main() -> None:
    parser = argparse.ArgumentParser(prog="intent-harness")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze_cmd = commands.add_parser("analyze")
    analyze_cmd.add_argument("repo", type=Path)
    analyze_cmd.add_argument("--request", required=True)
    analyze_cmd.add_argument("--runs-dir", type=Path)
    run_cmd = commands.add_parser("run")
    run_cmd.add_argument("run_dir", type=Path)
    run_cmd.add_argument("--acceptance", action="append", required=True)
    run_cmd.add_argument("--test", action="append", required=True)
    apply_cmd = commands.add_parser("apply")
    apply_cmd.add_argument("run_dir", type=Path)
    args = parser.parse_args()

    if args.command == "analyze":
        run_dir = analyze(args.repo, args.request, args.runs_dir)
        print(f"任务目录：{run_dir}\n")
        print((run_dir / "analysis.md").read_text(), end="")
    elif args.command == "run":
        result = run(args.run_dir, args.acceptance, args.test)
        labels = {
            "agent_failed": "Codex 执行失败",
            "no_changes": "没有代码变更",
            "tests_failed": "测试失败",
            "tests_passed": "测试通过，待人工审阅",
        }
        print(f"结果：{labels[result['status']]}")
        print(f"变更：{result['changed_files']} 个文件，{result['changed_lines']} 行")
        for test in result["tests"]:
            state = "通过" if test["exit_code"] == 0 else "失败"
            print(f"测试{state}：{test['command']}")
        print(f"补丁：{args.run_dir.resolve() / 'patch.diff'}")
    else:
        apply(args.run_dir)
        print("补丁已应用，复验通过")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
