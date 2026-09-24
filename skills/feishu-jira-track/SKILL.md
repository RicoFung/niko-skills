---
name: feishu-jira-track
description: 将 Jira Release 页最近版本的 Issue 同步到飞书多维表格（Base）。执行前必须通过对话确认 Jira 链接、飞书 Base 链接和目标数据表名称。必须使用 jira-explorer skill 访问 Jira、必须使用 lark-cli 访问飞书。当用户要求把 Jira 版本/Issue 跟踪同步到飞书表格、更新 JIRA-MUSEUM/JIRA-POS/JIRA-FSSC/JIRA-PFS/JIRA-FEISHU 等跟踪表时使用。
---

# Jira 版本跟踪同步到飞书 Base

将 Jira Release 页面中的 Issue 写入飞书多维表格指定数据表。**不同数据表有不同的版本保留策略**，写入前必须确认目标表名。

所有 bundled 脚本均为 **Python**，共享库位于 `scripts/lib/`。

## 硬性约束（不满足则终止）

1. **必须使用 `jira-explorer` skill 访问 Jira**。Jira 数据通过 `playwright-cli`（jira-explorer 会话）读取；不得改用 `WebFetch`、Jira REST 匿名接口或其他浏览器方案替代。
2. **必须使用 `lark-cli` 访问飞书**。不得改用飞书 Web UI 手工录入、MCP 或其他非 lark-cli 方式写入 Base。
3. 若 `scripts/preflight.py` 校验失败，输出明确提示并**终止执行**，不要继续猜测或降级。
4. **执行结束后必须清理临时文件**（成功/失败都要）。主脚本已自动清理；若 Agent 手工产生了 `.playwright-cli/`、`jira-login.png`、`scripts/tmp*.json` 等，须再跑 `scripts/cleanup_temp.py`。

```bash
python .cursor/skills/feishu-jira-track/scripts/preflight.py
```

## 执行前必须对话确认

以下三项**全部明确**后方可开始同步；任一项缺失则先向用户询问，不得擅自补全或假设：

| 序号 | 确认项 | 示例 |
|------|--------|------|
| 1 | **Jira 链接/地址** | `http://jira.moco.com/projects/IPOS?selectedItem=...release-page&status=unreleased` |
| 2 | **飞书云文档（Base）链接/地址** | `https://epofashiongroup.feishu.cn/base/VmxTbNSq0aErKEsPod3cqcmonRf?...` |
| 3 | **飞书 Base 内数据表名称** | `JIRA-POS` / `JIRA-MUSEUM` / `JIRA-FSSC` / `JIRA-PFS` / `JIRA-FEISHU` |

可选确认项（用户未说明时再问）：

- 写入策略：默认均为 **覆盖对齐**（upsert 后删除 Jira 中已不存在的记录）；仅同步指定版本时用 `--versions`
- 仅同步其中一张表时，用 `--tables JIRA-POS` / `JIRA-MUSEUM` / `JIRA-FSSC` / `JIRA-PFS` / `JIRA-FEISHU`

## 数据表策略

### JIRA-POS（IPOS 项目）

**仅保留 Jira 中状态为「未发布」的 Fix Version 下的 Issue。**

1. Release 页使用 `status=unreleased` 筛选。
2. **跳过**「需求任务池」等非正式版本行。
3. 按 `Jira编号` + `版本号` upsert 写入。
4. 同步完成后，**删除** Base 中 `(Jira编号, 版本号)` 不属于当前 Jira 结果集的记录。
5. 同一 Issue 若关联多个未发布版本，仍按版本维度各写一行。

### JIRA-MUSEUM（MUSEUM 项目）

默认同步**最近 N 个版本**（默认 2，跳过「需求任务池」），按 `Jira编号` + `版本号` **覆盖对齐**；同步后删除不在这 N 个版本当前 Issue 集合中的记录，不保留历史。

### JIRA-FSSC（FSSC 项目） / JIRA-PFS（PFS 项目） / JIRA-FEISHU（FEISHU 项目）

从项目 Issues 列表（`allopenissues`）同步，不依赖 Release 页。无 Fix Version 时版本号写「无版本」。按 `Jira编号` + `版本号` **覆盖对齐**；同步后删除 Jira 中已不存在的 Issue。

## 依赖 skill 与工具

| 组件 | 路径/命令 | 用途 |
|------|-----------|------|
| jira-explorer | `.cursor/skills/jira-explorer/SKILL.md` | Jira 登录、会话管理 |
| playwright-cli | nvm Node 18+ 下的 `playwright-cli.cmd` | Jira 页面自动化（由 `lib/jira_browser.py` 调用） |
| lark-cli | `lark-cli` 或 nvm 下的 `lark-cli.cmd` | Base 表结构读取与记录写入 |
| lark-base | 官方 `lark-base` skill（按需读 reference） | 字段/记录命令细节 |

## 标准工作流（推荐）

### 1. 前置校验

```bash
python .cursor/skills/feishu-jira-track/scripts/preflight.py
lark-cli doctor
lark-cli auth status
```

### 2. 解析飞书 Base 参数（可选，主脚本也支持直接传 URL）

```bash
python .cursor/skills/feishu-jira-track/scripts/parse_feishu_base_url.py \
  --url 'https://epofashiongroup.feishu.cn/base/VmxTb...?table=tbl...'
```

### 3. 一键同步（常用）

同步全部跟踪表（默认 `JIRA-POS` / `JIRA-MUSEUM` / `JIRA-FSSC` / `JIRA-PFS` / `JIRA-FEISHU`）：

```bash
python .cursor/skills/feishu-jira-track/scripts/sync_jira_track.py \
  --base-url 'https://epofashiongroup.feishu.cn/base/VmxTbNSq0aErKEsPod3cqcmonRf'
```

仅同步单表：

```bash
python .cursor/skills/feishu-jira-track/scripts/sync_jira_track.py \
  --base-url '<feishu-base-url>' \
  --tables JIRA-POS
```

仅同步指定版本（跳过 JIRA-POS 全量清理，不删 Base 中其他版本记录）：

```bash
python .cursor/skills/feishu-jira-track/scripts/sync_jira_track.py \
  --base-url '<feishu-base-url>' \
  --tables JIRA-POS \
  --versions IPOS_V7.7.4 E3_V7.7.4
```

常用参数：

| 参数 | 说明 |
|------|------|
| `--base-url` | 飞书 Base 链接（默认已知跟踪 Base） |
| `--base-token` | 直接指定 token（优先于 URL） |
| `--tables` | `JIRA-POS` / `JIRA-MUSEUM` / `JIRA-FSSC` / `JIRA-PFS` / `JIRA-FEISHU`，默认全部 |
| `--versions` | 可选；仅同步指定版本名。未传时仍按表策略全量同步；传入时 JIRA-POS 跳过 cleanup |
| `--museum-recent-n` | MUSEUM 最近版本数，默认 2 |
| `--jira-auth` | Playwright 登录态 JSON，默认 `chok2-project/jira-auth.json` |

### 4. Jira 登录

首次或登录态失效时：

1. 脚本会检测登录页并终止，提示用户登录。
2. 按 **jira-explorer** 流程在 Playwright 浏览器中登录。
3. 登录后重跑 `sync_jira_track.py`；成功后会自动 `state-save` 到 `--jira-auth` 路径。

也可手动恢复登录态后重试：

```powershell
playwright-cli -s=jira-explorer open about:blank --persistent
playwright-cli -s=jira-explorer state-load '<jira-auth.json>'
```

### 5. 字段映射（标准跟踪表）

| Base 字段 | Jira 来源 |
|-----------|-----------|
| Jira编号 | Issue Key |
| 概要 | Issue 标题 |
| 经办人 | 经办人；未分配时写「未分配」 |
| 状态 | Issue 状态 |
| 版本号 | Release 版本名 |
| 类型 | Issue 类型 |
| 优先级 | 优先级 |
| Jira链接 | browse URL |
| 开发完成日期 | Issue 详情页 `开发完成日期` 字段；优先读 `time[datetime]`，其次 `title` |

同步时会**逐 Issue 打开详情页**补全该字段（同一 Issue 多版本只读一次）。

### 6. 单独清理 JIRA-POS（一般无需手动执行）

`sync_jira_track.py` 在 JIRA-POS 同步后会自动清理。如需单独执行：

```bash
python .cursor/skills/feishu-jira-track/scripts/cleanup_jira_pos_unreleased.py \
  --base-url '<feishu-base-url>' \
  --versions IPOS_V7.7.3 E3_V7.7.3 IPOS_V7.8 E3_V7.8
```

加 `--dry-run` 可预览将删除的记录。

### 7. 执行后汇报

1. 同步的 Jira 项目、飞书 Base 链接、目标表名
2. 未发布/最近版本名与 Issue 条数
3. 新建/更新/跳过/删除的记录摘要
4. 数据来源说明（Jira Release 页 via playwright-cli）
5. 确认临时文件已清理（见下一节）；若手动跑过 playwright / 中途中断，补跑清理脚本

### 8. 临时文件清理（必须）

执行结束（成功或失败）后必须清理过程产物，避免污染仓库。

脚本入口已在 `finally` 中自动调用清理；Agent 若中途手工产生文件，也必须清理。

清理范围：

| 路径 | 说明 |
|------|------|
| 系统临时目录 `feishu-jira-track/` | lark-cli 写入用的 JSON payload（不写仓库，避免 `c:\\Dev` 被 denylist） |
| `scripts/tmp*.json` | 历史遗留的临时 JSON |
| 仓库根 / `jira-explorer` 下 `.playwright-cli/` | page/console/annotations 快照 |
| `jira-login.png` | 登录截图（多处可能落盘） |

手动清理：

```bash
python .cursor/skills/feishu-jira-track/scripts/cleanup_temp.py
```

## 终止条件

- 未使用 playwright-cli（jira-explorer 会话）或未使用 lark-cli
- 三项必填确认信息缺失
- Jira 登录/权限阻塞
- 飞书 Base 中找不到目标表
- JIRA-POS 无法从 Jira 读取任何「未发布」版本

## bundled 脚本

| 脚本 | 用途 |
|------|------|
| `scripts/preflight.py` | 校验 jira-explorer skill、lark-cli、playwright-cli |
| `scripts/parse_feishu_base_url.py` | 解析飞书 Base URL → base_token / table_id / view_id |
| `scripts/sync_jira_track.py` | **主入口**：读取 Jira + 写入飞书 + 按表策略清理多余记录；结束自动清临时文件 |
| `scripts/cleanup_jira_pos_unreleased.py` | 单独清理 JIRA-POS 中非未发布版本记录；结束自动清临时文件 |
| `scripts/cleanup_temp.py` | 单独清理执行过程产生的临时文件 |

## 共享库（`scripts/lib/`）

| 模块 | 职责 |
|------|------|
| `config.py` | 表策略配置（JIRA-POS / JIRA-MUSEUM）、字段列表 |
| `cli_tools.py` | 查找 lark-cli / playwright-cli、解析 Base URL、preflight |
| `jira_browser.py` | playwright-cli 封装：Release 页、版本 Issue 列表 |
| `feishu_base.py` | lark-cli 封装：upsert、追加、版本选项、清理 |
| `sync_engine.py` | 编排同步流程 |
| `temp_cleanup.py` | 清理 `.tmp`、遗留 `tmp*.json`、playwright 产物、登录截图 |

Jira 浏览器会话名固定为 `jira-explorer`，与 **jira-explorer** skill 共用登录态。
