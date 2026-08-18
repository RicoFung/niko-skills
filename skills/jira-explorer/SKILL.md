---
name: jira-explorer
description: 使用 playwright-cli 访问和探索 Jira 页面，尤其是内网 Jira 项目页面、Issue、版本、看板、发布页、筛选结果和项目配置页。当用户要求打开 Jira 链接、查看 IPOS 或其他 Jira 项目信息、提取页面内容、筛选版本或 Issue、截图留证、检查 Jira 页面状态或处理登录后的页面操作时使用。
---

# Jira 页面探索

使用 `playwright-cli` 打开 Jira 页面，读取页面内容，并按用户要求进行筛选、汇总、截图或交互操作。此 skill 不限定具体页面，可用于 Jira 项目页、Issue 页、Release 页、看板、搜索结果页等。

常用入口示例：

```bash
http://jira.moco.com/projects/IPOS?selectedItem=com.atlassian.jira.jira-projects-plugin:release-page&status=no-filter
```

## 前置要求

1. **只能使用 `playwright-cli` 浏览器自动化访问 Jira。严禁使用 Atlassian MCP、Jira REST API、`WebFetch` 或任何凭据/Token 认证方式**；即使 Atlassian MCP 可用或提示需要认证，也不要调用它，更不要调用 `mcp_auth`。
2. 统一通过 `scripts/jira_pw.py` 调用已安装的 Node 18+ 和 `playwright-cli`。**执行 Jira 任务时禁止调用 `nvm`、`npm install` 或会联网安装的 `npx`**，避免重复弹窗确认和运行时修改环境。
3. Jira 是内网页面，登录态由 playwright 的 **persistent profile** 复用；不要在聊天中回显密码、Cookie、Token 或完整浏览器存储状态。
4. **已登录时默认 headless（不弹窗）**；仅当检测到登录页 / SSO 页时，才用可见窗口（headed）弹出浏览器让用户手动登录。不要尝试代填账号密码，也不要要求用户提供凭据。
5. 用户只给自然语言目标时，先判断是否需要 Jira URL、项目 Key、Issue Key、筛选条件或时间范围；缺少关键信息时再询问。
6. **无论成功、失败或中途退出，结束前都必须执行 `python scripts/cleanup.py`**，关闭浏览器会话并删除运行时临时文件。该操作保留 persistent profile 中的 Jira 登录态。

## 标准工作流

### 1. 确定目标页面

如果用户给了 Jira URL，直接使用该 URL。若用户只描述目标，按以下优先级补全：

1. 明确项目 Key，例如 `IPOS`。
2. 明确页面类型，例如 Release、Issue、Board、Search、Version、Project settings。
3. 明确筛选条件，例如状态、版本名、关键字、负责人、时间范围。

默认 IPOS Release 页面可使用：

```bash
http://jira.moco.com/projects/IPOS?selectedItem=com.atlassian.jira.jira-projects-plugin:release-page&status=no-filter
```

### 2. 检查 playwright-cli（只读、无 nvm）

脚本用 **Python** 实现，统一通过 `scripts/jira_pw.py` 调用 playwright-cli，路径解析在 `scripts/pw_cli.py`。解析器只读取 nvm-windows 已安装版本目录，不执行 `nvm`，也不自动下载依赖。运行需要本机有 Python 3.8+。

每个任务最多检查一次：

```bash
python scripts/pw_cli.py --info
python scripts/jira_pw.py --version
```

处理规则：

1. 解析成功后，整个任务直接复用该结果；不要再运行任何环境检查命令。
2. 若未找到 Node 18+ 或 `playwright-cli`，停止 Jira 操作并提示用户在任务外完成一次性安装。不要自行调用 `nvm use/install`、`npm install`、`npx`，也不要反复重试。
3. `pw_cli.py` 将 playwright-cli 的快照、控制台日志等产物隔离到系统临时目录，不写入仓库。

### 3. 打开页面（已登录默认 headless）

使用命名 persistent session 复用 Jira 登录态。**默认 headless 打开，不弹出浏览器窗口**；persistent profile 已有登录态时直接在后台读取页面。仅当 `open_jira.py` 或 `check_login.py` 检测到登录页时，才自动改为 headed 并弹出可见窗口。

```bash
python scripts/open_jira.py --url "<jira-url>"
# 或直接调用（已登录时无需 --headed）
python scripts/jira_pw.py open "<jira-url>" --persistent
```

`open_jira.py` 打开后会自动 snapshot 判断：已登录则保持 headless 并继续；未登录则 close 后以 `--headed` 重开。不会额外调用 `show --annotate`。残留 daemon 报错时会自动 `close` 后重试。需要强制可见窗口时加 `--headed`：

```bash
python scripts/open_jira.py --url "<jira-url>" --headed
```

手动恢复会话：

```bash
python scripts/jira_pw.py close
python scripts/jira_pw.py open "<jira-url>" --persistent
```

> 在 PowerShell 里，含 `&` 的 URL 用双引号包裹即可（`&` 在参数值中不会被当作命令分隔符）。

### 4. 检查页面状态

```bash
python scripts/check_login.py
python scripts/jira_pw.py snapshot
```

根据结果处理：

- 已进入目标页面：继续读取页面文本、表格、列表、按钮和筛选器。
- 登录页或 SSO 页：按“需要登录时弹出可见窗口”处理；用户完成登录后重新执行 `snapshot`。
- 无权限页面：向用户说明 Jira 权限不足，并停止。
- 页面加载异常：执行一次 `reload`，仍失败时查看 `console` 和 `requests`。


### 5. 需要登录时才弹出可见窗口

一旦 `check_login.py` 或 `open_jira.py` 的 snapshot 显示停在登录页 / SSO 页，**才**给用户弹出可见浏览器窗口让其手动登录。已登录时不要调用 `show --annotate` 或 `--headed`，保持 headless 即可。禁止改用 Atlassian MCP / REST，也禁止代填或索取账号密码、Cookie、Token。

`check_login.py` / `open_jira.py` 已内置该逻辑：仅在检测到登录页时 close 并以 `--headed` 重开。手动补救流程：

1. 仅在确认停在登录页时，关闭并以 headed 重开：

```bash
python scripts/jira_pw.py list
python scripts/jira_pw.py close
python scripts/jira_pw.py open "<login-or-jira-url>" --persistent --headed
```

2. 只有用户明确要求截图留证时，才保存到用户指定的绝对输出路径：

```bash
python scripts/jira_pw.py screenshot --filename="<absolute-output-path>"
```

3. 明确提示用户在这个弹出的窗口里完成登录（账号密码 / SSO / 短信验证等）。登录成功后回到会话执行 `reload` 和 `snapshot` 继续：

```bash
python scripts/jira_pw.py reload
python scripts/jira_pw.py snapshot
```

4. persistent profile 会记住登录态，后续任务无需重复登录；不要要求用户提供 Cookie 或密码，也不要用 `attach` 连接用户的日常浏览器，除非用户明确要求。

### 6. 读取页面信息

优先读取快照中的可访问文本和元素 ref：

```bash
python scripts/jira_pw.py snapshot --depth=6
```

当快照缺少表格、列表或隐藏区域文本时，用 DOM 读取可见文本：

```bash
python scripts/jira_pw.py --raw eval "document.body.innerText"
```

如需操作按钮、筛选器、输入框或某一行数据，先通过 `snapshot` 获取 ref，再使用 `click`、`fill`、`select`、`press` 等命令。


## 使用 bundled 脚本

优先使用 `scripts/` 下的 Python 脚本，避免手动处理 nvm 路径、URL 转义和 session 名称。均可在 skill 根目录用 `python scripts/<name>.py` 调用。

| 脚本 | 用途 |
|------|------|
| `scripts/pw_cli.py` | 从 nvm 目录解析 Node 18+ 与 `playwright-cli` 路径并调用（`--info` 打印解析结果） |
| `scripts/jira_pw.py` | 统一调用入口，自动附加 `-s=jira-explorer`；可用 `JIRA_PW_SESSION` 覆盖 session 名 |
| `scripts/jira_login.py` | 登录页检测与 headed 弹窗逻辑（供 `open_jira.py` / `check_login.py` 复用） |
| `scripts/open_jira.py` | 默认 headless 打开 Jira；仅未登录时自动 headed 弹窗；`--headed` 强制可见窗口 |
| `scripts/check_login.py` | 检查登录态；已登录不弹窗；未登录则 headed 弹窗引导登录 |
| `scripts/cleanup.py` | 关闭会话并清除系统临时目录及遗留仓库运行产物；保留 persistent profile |

示例：

```bash
python scripts/open_jira.py --url "<jira-url>"
python scripts/check_login.py
python scripts/jira_pw.py snapshot --depth=6
python scripts/jira_pw.py --raw eval "document.body.innerText"
# 必须放在任务的 finally/收尾阶段
python scripts/cleanup.py
```
## 常见任务

### 查看 Release 或 Fix Version

1. 打开项目 Release 页面或用户提供的版本页面。
2. 读取版本名称、状态、发布日期、开始日期、描述、进度和可见操作。
3. 如果用户要求筛选已发布、未发布、归档或关键字版本，优先使用页面筛选控件；无法操作控件时，从提取文本中手动过滤，并说明过滤方式。

### 查看 Issue

1. 打开 Issue 链接或通过搜索页定位 Issue Key。
2. 读取标题、状态、经办人、报告人、优先级、版本、标签、描述、评论和关键字段。
3. 如果页面信息很多，只返回用户目标相关字段。

### 查看看板或搜索结果

1. 打开看板、过滤器或 JQL 搜索页面。
2. 读取列、卡片、Issue Key、标题、状态和数量。
3. 如需翻页、滚动或展开详情，每次操作后执行 `snapshot` 确认页面状态。

### 截图留证

用户要求留证或页面内容不适合纯文本描述时，保存截图：

```bash
python scripts/jira_pw.py screenshot --filename="<absolute-output-path>"
```

截图属于用户要求的交付物，不视为临时文件。报告截图绝对路径，并简要说明截图覆盖的页面状态。未明确要求截图时不要生成。

## 强制收尾

把 Jira 操作视为 `try/finally` 流程。最后一个命令必须是：

```bash
python scripts/cleanup.py
```

清理范围包括 playwright-cli 快照、控制台日志、临时登录截图、Python 字节码和遗留 `.playwright-cli` 目录。即使页面打开失败、登录被取消、权限不足或命令报错，也必须清理。不得把 `.playwright-cli`、`__pycache__`、临时 PNG/YAML/日志留在 skill 或调用方仓库中。

## 输出规范

1. 按用户目标输出结论，不要倾倒完整页面文本。
2. 明确说明数据来源于当前 Jira 页面可见内容；如果是 DOM 文本过滤，也要说明。
3. 遇到登录、权限、网络或页面加载阻塞时，清楚说明阻塞点和下一步需要用户做什么。
4. 始终执行强制收尾；关闭当前 browser session，但保留 persistent profile 登录态。