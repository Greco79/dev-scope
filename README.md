# dev-scope · 需求对齐、编码实现与范围审查

dev-scope 适用于 Codex CLI 和 Claude Code，帮助开发者核实问题、定位修改位置、验证代码行为，并在交付前检查遗漏和多余的改动。

## 安装插件

选择你使用的工具，在终端运行对应命令。安装后打开新会话。已安装旧版 `dev-scope@local-dev` 的 Codex 用户请先[迁移旧配置](#迁移旧配置)。

### Codex CLI

```bash
codex plugin marketplace add Greco79/dev-scope
codex plugin add dev-scope@greco79-plugins
```

用 `codex plugin list --marketplace greco79-plugins` 核对版本。在会话中输入 `$` 选择技能，也可以让 Codex 根据请求自行选择。

### Claude Code

```bash
claude plugin marketplace add Greco79/dev-scope
claude plugin install dev-scope@greco79-plugins
```

用 `claude plugin details dev-scope` 检查三个技能。可以在会话中输入 `/dev-scope:requirement-alignment`、`/dev-scope:code-implementation` 或 `/dev-scope:scope-review` 直接调用。

### 迁移旧配置

如果之前按本仓库的说明从 `local-dev` 安装，请先运行 `codex plugin remove dev-scope@local-dev`。确认 `local-dev` 只供本项目使用后，可运行 `codex plugin marketplace remove local-dev` 移除旧来源。然后按上面的 Codex CLI 步骤重新安装。

### 更新与卸载

| 工具 | 从 GitHub 更新 | 卸载插件 |
| --- | --- | --- |
| Codex CLI | `codex plugin marketplace upgrade greco79-plugins && codex plugin add dev-scope@greco79-plugins` | `codex plugin remove dev-scope@greco79-plugins` |
| Claude Code | `claude plugin marketplace update greco79-plugins && claude plugin update dev-scope@greco79-plugins` | `claude plugin uninstall dev-scope@greco79-plugins` |

本地开发时，在仓库根目录将安装命令中的 `Greco79/dev-scope` 换成 `"$PWD"`。更新本地 Codex 插件只需重新运行 `codex plugin add dev-scope@greco79-plugins`。两个工具共用[市场清单](.claude-plugin/marketplace.json)，发布时请同步更新清单和[插件描述文件](plugins/dev-scope/plugin.json)中的插件版本号。

## 使用

| 想做什么 | 示例 |
| --- | --- |
| [需求对齐](plugins/dev-scope/skills/requirement-alignment/SKILL.md) | 先梳理姓名搜索的业务需求和验收条件。 |
| [编码实现（只读分析）](plugins/dev-scope/skills/code-implementation/SKILL.md) | 列表搜索匹配了多余的用户，具体该怎么改？只分析不修改。 |
| [编码实现（编码执行）](plugins/dev-scope/skills/code-implementation/SKILL.md) | 把列表搜索改为按完整姓名匹配，保留原有顺序和导出行为。 |
| [范围审查](plugins/dev-scope/skills/scope-review/SKILL.md) | 审查当前改动。只要求按完整姓名搜索，原有顺序必须保留。 |

三个技能可以单独使用。讨论具体改法和分析根因时，编码实现技能按只读模式应用编码规范。只有用户明确要求实施时才改动文件。审查时对照用户原话和实际变更。切换会话后，请提供原始要求和要审查的变更范围。

三个技能都引用插件内的[独立判断原则](plugins/dev-scope/docs/principles.md)。安装不会修改其他项目的 `AGENTS.md`，也不会强制拦截写入。本仓库通过 [AGENTS.md](AGENTS.md) 直接引用技能，开发时可用[评估案例](evals/cases.md)检查行为。

## 独立命令行工具 Intent Harness

如需在独立 Git 工作区生成和测试补丁，可单独运行以下命令。需要 Python 3.11+、Git、已登录的 Codex CLI 和可用的模型连接。

```bash
PYTHONPATH=src python3 -m intent_harness.cli analyze /path/to/repo --request "要解决的问题"
PYTHONPATH=src python3 -m intent_harness.cli run /path/to/run-dir \
  --acceptance "预期行为" \
  --test "python3 -m unittest discover -s tests"
PYTHONPATH=src python3 -m intent_harness.cli apply /path/to/run-dir
```

`analyze` 输出运行目录。阅读其中的 `analysis.md`，确定验收条件和测试命令后再执行 `run`。每个 `--test` 是一条命令及参数，不经过 shell。运行记录默认放在目标仓库旁边的隐藏目录，目标仓库在 `apply` 前不会被修改。

`run` 将补丁、测试日志和结果保存在运行目录。`tests_passed` 只表示指定测试命令成功，仍需核对验收条件和测试改动。`apply` 要求测试通过，目标仓库仍处于分析时的提交且没有本地改动。应用后会复验，复验失败时补丁仍保留在工作区。
