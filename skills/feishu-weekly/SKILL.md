---
name: feishu-weekly
description: 按自然周从飞书 Base 拉取「开发完成日期」内的 ISSUE，生成 IPOS/FSSC/FEISHU 格式的 Dev 周报。当用户输入「周报预览」或「周报编写」，或要求预览/编写飞书周报、Dev 周报时使用。
---

# 飞书 Dev 周报

按用户指令二选一执行，不要混用。

| 用户输入 | 做什么 | 禁止 |
|----------|--------|------|
| **周报预览** | 按格式输出周报正文 | 不询问写入、不调用 `docs +update` |
| **周报编写** | 按格式输出周报正文，并与用户核实周报位置（或 URL）和周报周期；仅当用户下一条回复去掉首尾空白后**完全等于**「确认」时才写入 | 未收到「确认」前禁止写入 |

正文格式以 [references/format.md](references/format.md) 为准，原文不得改写。必须使用 `lark-cli`（`--as user`）；先读并遵循 `lark-shared`、`lark-base`、`lark-wiki`、`lark-doc`、`lark-contact`。

## 临时文件清理（每次运行后必须）

成功、失败、中途停下都要清干净，禁止留下 `__pycache__`、`scripts/.tmp/` 里的生成文件、`weekly_table.xml`、`preview.json` 等。

- 所有 `weekly_report.py` 子命令结束时会在 `finally` 里自动清理。
- Agent 若另外写出 XML/JSON（例如 `docs +update --content @weekly_table.xml`），用完后必须再跑一次清理：

```bash
python -B skills/feishu-weekly/scripts/weekly_report.py cleanup
```

调用脚本一律加 `-B`，避免生成 `__pycache__`。不要使用会落盘的 `--json-out`；需要结构化结果时用 `--json` 打到 stdout。

**Windows 编码（必须遵守）：**

- 写入飞书时**禁止** Agent 直接调用 `lark-cli docs +update`，也**禁止** PowerShell 管道（`Get-Content | lark-cli --content -`）或 `@weekly_table.xml`（PowerShell 会把 `@` 当 splatting）。
- 写入**只能**走脚本的 `write` 子命令；脚本在 Python 内以 UTF-8 bytes 调 `lark-cli`，避免中文乱码。
- Agent 读 `--json` 结果时直接解析 Python stdout，**不要**经 PowerShell `Out-File` 落盘（易出 BOM/乱码）。

## 执行前必须对话核实（两条指令都要）

收到「周报预览」或「周报编写」后，**先停下来对话核实下面两项**。在用户明确认可或改口指定之前，禁止跑 `preview`、禁止调用 `lark-cli` 拉数或写文档。

| 序号 | 核实项 | 默认建议（可改） |
|------|--------|------------------|
| 1 | **数据源** | ISSUE Base：`https://epofashiongroup.feishu.cn/base/VmxTbNSq0aErKEsPod3cqcmonRf?table=tblqIOuVZOivHTEC&view=vewVrs31fb`；表 `JIRA-POS`（IPOS）、`JIRA-FSSC`（FSSC） |
| 2 | **周期** | 自然周，默认**上周**（周一~周日）。先用下面命令算出具体日期再展示给用户 |

```bash
python -B skills/feishu-weekly/scripts/weekly_report.py range --week last
```

用户说「本周」则 `--week this`；给了起止日期则 `--start/--end`。Skill 已安装时改用该 Skill 目录下的 `scripts/weekly_report.py`。

向用户展示建议值，例如：

- 数据源：上述 Base URL + `JIRA-POS` / `JIRA-FSSC`
- 周期：`{年}【{N}周】 YYYY-MM-DD ~ YYYY-MM-DD（周一~周日）`

请用户确认或给出新的数据源 / 周期。两项都经对话确认后，才进入对应指令。同一次消息里已写明数据源和周期的，仍要把解析结果复述一遍，等用户认可后再拉数。

## 指令一：周报预览

1. 用已确认的数据源和周期跑脚本（只出正文，不查写入目标）：

```bash
python -B skills/feishu-weekly/scripts/weekly_report.py preview --week last --mode content
```

`--week this`、`--start/--end`、`--base-url` 必须与对话确认结果一致。

2. 把脚本打印的周报正文原样发给用户（即 format.md 的「本周总结」结构）。不要附加「请确认写入」、周报 URL、行操作等写入信息。
3. 结束。

## 指令二：周报编写

### A. 生成并核实写入目标（写入前必须停）

用已确认的数据源和周期：

```bash
python -B skills/feishu-weekly/scripts/weekly_report.py preview --week last --mode verify
```

向用户同时给出三块，缺一不可：

1. **周报内容**（format.md 正文）
2. **周报位置（或 URL）**：命中的 `{年}【{N}周】Dev周报` 标题 + Wiki 链接
3. **周报周期**：文档内「周期」是否与本次已确认的筛选周期一致

然后**停止**，只问：请核实周报位置和周期，回复「确认」后写入飞书。

找不到周期匹配的 Dev 周报时：列出当前最大 Dev 周报的标题、URL、其周期、本次目标周期，**不要写入、不要新建**，除非用户明确要求换文档或建新周报。

### B. 收到「确认」后写入

仅当该条用户消息去掉首尾空白后完全等于 `确认` 时进入写入。`确认写入`、`好`、`可以` 等都不算，应再次请用户回复「确认」。

1. 用与核实阶段**相同**的数据源和周期参数，直接调用脚本写入（不要手工拼 XML、不要直接调 `lark-cli`）：

```bash
python -B skills/feishu-weekly/scripts/weekly_report.py write --week last
```

`--week this`、`--start/--end`、`--base-url` 必须与对话确认结果一致。

2. 把脚本输出原样告知用户：写入的周报标题、URL、行操作（创建/更新）、revision、校验结果。
3. 若脚本报错或校验失败，停止并向用户说明；**不要**改用 shell 管道或 Agent 手工写入重试。
4. 结束。

写入逻辑（由脚本完成，Agent 不要重复实现）：

- 只改目标汇报人的「汇报人」cite 与「本周总结」；不改「下周计划」「风险与应对」，不改其他人的行。
- **已有行**：只替换该行「本周总结」；汇报人 cite 已正确则不动，纯文本则改成 cite。
- **没有汇报人行但有空白行**：优先填入第一条四个单元格均为空的正文行，写入汇报人 cite 与本周总结；空白段落、换行和空格视为空，包含资源、引用或合并单元格的行不复用。预览和写入结果的行操作显示「填入空白行」。
- **没有汇报人行且没有空白行**：在 `<tbody>` 末尾追加一行：汇报人 cite、本周总结 xml、下周计划空 `<p></p>`、风险与应对空 `<p></p>`。
- 写入后脚本会用 `--scope full` 校验中文与关键条目；`block_replace` 后 table block id 可能变化，校验不依赖旧 id。

## 数据规则

| 用途 | 值 |
|------|-----|
| ISSUE Base | `https://epofashiongroup.feishu.cn/base/VmxTbNSq0aErKEsPod3cqcmonRf?table=tblqIOuVZOivHTEC&view=vewVrs31fb` |
| IPOS | 表 `JIRA-POS` |
| FSSC | 表 `JIRA-FSSC` |
| PFS | 表 `JIRA-PFS` |
| FEISHU | 表 `JIRA-FEISHU`（用户点名时才读） |
| 周报父节点 | `https://epofashiongroup.feishu.cn/wiki/ZYxfwpAuMiENODkLPhqcHHZ1nWh` |
| 周报标题 | `{年}【{N}周】Dev周报`（排除 `XX周` 模板） |
| 汇报人 | `@冯卓君 Niko`（`<cite type="user" user-id="open_id" user-name="冯卓君 Niko">`） |

- 同一 Base：`JIRA-POS` → `1.IPOS`，`JIRA-FSSC` → `2.FSSC`，`JIRA-PFS` → `2.PFS`/`3.PFS`，`JIRA-FEISHU` → 下一段 `N.FEISHU`。不要用 URL 当前选中表覆盖 IPOS，不要读 `JIRA-MUSEUM`。
- 自然周 = 周一至周日。只收录「开发完成日期」能解析出日历日且该日 ∈ 目标周的记录。空日期、解析失败、`需求任务池` 丢弃。
- 默认只收录经办人含「冯卓君」的 ISSUE。
- `N.FEISHU`：用户点名 `JIRA-FEISHU` 时从 Base 拉 ISSUE（格式同 PFS，分组标题 `【FEISHU】`）；另可用 `--feishu` 追加跟进事项。两者都没有则整段不写。
- IPOS 按版本号分组：一组内全部「已上线」视为已发布，已发布在前、未发布在后，组内版本号数字倒序，同一版本按 Jira 编号升序。FSSC 一律 `【费控】N 条`，PFS 一律 `【PFS】N 条`。空系统整段不写，编号按实际出现的系统递增。
- 无 ISSUE 时正文为「本周无符合条件的 ISSUE。」

## 终止条件

- 数据源或周期未经对话核实
- `lark-cli` 未登录或权限不足（转 `lark-shared`，不要改 bot）
- Base 中找不到 `JIRA-POS` / `JIRA-FSSC`
- 「周报编写」找不到周期匹配的 Dev 周报
- 「周报编写」尚未收到完全等于「确认」的回复

## bundled 脚本

| 命令 | 用途 |
|------|------|
| `scripts/weekly_report.py range` | 对话核实用：只算周期日期和默认数据源，不访问飞书；结束后自动清理 |
| `scripts/weekly_report.py preview --mode content` | 指令一：只渲染周报正文，不写入；结束后自动清理 |
| `scripts/weekly_report.py preview --mode verify` | 指令二 A：正文 + 周报位置/URL + 周期，不写入；结束后自动清理 |
| `scripts/weekly_report.py write` | 指令二 B：写入飞书并校验中文；结束后自动清理 |
| `scripts/weekly_report.py cleanup` | 单独清理临时文件/文件夹；Agent 手工落盘后必须再跑 |
