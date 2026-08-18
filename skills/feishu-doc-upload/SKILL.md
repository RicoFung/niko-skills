---
name: feishu-doc-upload
description: 使用 lark-cli 将本地文档（Markdown、图片、目录）上传到飞书云文档指定目录（知识库节点、知识空间、云空间文件夹）。用户要求上传文档到飞书、同步 README 到飞书、发布设计文档到知识库时使用。
---

# 飞书云文档上传

使用 **lark-cli** 将本地文档上传到飞书指定目录。上传前须确认目标位置 token 与本地文件路径。

## 执行前必须确认的输入

1. **本地路径**：单个文件或目录（如 `README.md`、设计文档目录）。
2. **目标目录**（三选一，互斥）：
   - `--wiki-node`：知识库节点 token 或 URL（最常见，上传到某知识库子目录）
   - `--wiki-space`：知识空间 ID（上传到空间根目录；`my_library` 表示个人知识库）
   - `--folder-token`：云空间文件夹 token
3. **文档标题**（可选）：默认取文件名（去扩展名）。

缺必填项则先询问。若用户只给飞书 URL，从 URL 提取 token（见 `references/lark-cli-commands.md` §Token 提取）。

## 前置检查

按顺序执行，任一失败则停止并提示用户处理：

```bash
lark-cli doctor
lark-cli auth status
```

常见问题：

| 现象 | 处理 |
|------|------|
| 未登录 / token 无效 | `lark-cli auth login` |
| 缺少 scope | `lark-cli auth check` 查权限；在飞书开放平台为应用开通对应 scope |
| CLI 版本过旧 | `lark-cli update` |

认证与 scope 详见 `references/lark-cli-commands.md` §认证与权限。

## 上传策略（按文件类型）

| 本地内容 | 推荐命令 | 说明 |
|----------|----------|------|
| `.md` 设计文档（转云文档） | `docs +create` | Lark-flavored Markdown，支持表格、高亮块；**首选** |
| `.md`（保留为 Drive 原生 md） | `markdown +create` | 仅 `--folder-token`，不支持 wiki 节点 |
| `.png` / `.jpg` 等图片 | `drive +upload --wiki-token` 或 `docs +media-insert` | 独立文件用 upload；嵌入文档用 media-insert |
| `.docx` / `.xlsx` | `drive +import` | 转为在线 docx/sheet |
| 整个目录（多文件） | `drive +push` | 仅 `--folder-token`；镜像本地目录结构 |

**参数互斥**：`--wiki-node`、`--wiki-space`、`--folder-token` 不可同时使用。优先级：`wiki-node` > `wiki-space` > `folder-token`。

## 标准工作流

### 1. 单篇 Markdown 设计文档（最常见）

将 `README.md` 上传为飞书云文档到指定知识库节点：

```bash
lark-cli docs +create \
  --api-version v2 \
  --title "订单同步ECRM 详细设计" \
  --wiki-node "wikcnXXXX" \
  --markdown @README.md
```

要点：

- `--markdown` 支持 `@文件路径` 从本地读取，避免命令行转义问题。
- **禁止**在 markdown 正文开头重复 `--title` 同名一级标题。
- 长文档分段：先 `+create` 创建骨架，再 `docs +update --mode append --markdown @part2.md`。
- 记录返回的 `doc_id` 与 `doc_url` 并反馈给用户。

### 2. 设计文档 + 流程图（README + flowchart.png）

**方式 A（推荐）**：先创建文档，再插入图片

```bash
# 1. 创建文档
lark-cli docs +create --api-version v2 --title "xxx 详细设计" \
  --wiki-node "wikcnXXXX" --markdown @README.md

# 2. 插入流程图（用返回的 doc_id，勿用 wiki 形式 doc_url）
lark-cli docs +media-insert --doc "doxcnXXXX" --file ./flowchart.png --type image --width 1100
```

**方式 B**：图片单独上传到同目录

```bash
lark-cli drive +upload --wiki-token "wikcnXXXX" --file ./flowchart.png
```

若 README 中引用 `./flowchart.png`，方式 A 更合适；方式 B 适合仅归档附件。

### 3. 批量上传目录

适用于多文件归档到云空间文件夹（**不支持 wiki 节点**）：

```bash
lark-cli drive +push --local-dir "./epo-pos-biz-task/订单同步ECRM" \
  --folder-token "fldcnXXXX" --if-exists overwrite
```

`--if-exists`：`skip`（默认，安全）| `smart`（增量）| `overwrite`（覆盖）。

也可使用 **`scripts/upload_doc_folder.py`** 自动处理「README + 附件」组合上传（见脚本 `--help`）。

### 4. 更新已有文档

```bash
lark-cli docs +update --api-version v2 --doc "doxcnXXXX" \
  --mode overwrite --markdown @README.md
```

`--mode` 可选：`append` | `overwrite` | `replace_range` 等；详见 `references/lark-cli-commands.md`。

## 使用 bundled 脚本

设计文档目录（含 `README.md`，可选 `flowchart.png`）一键上传：

```bash
python .cursor/skills/feishu-doc-upload/scripts/upload_doc_folder.py \
  --dir "<本地文档目录>" \
  --wiki-node "wikcnXXXX" \
  --title "文档标题"
```

参数：`--wiki-space`、`--folder-token` 与 `--wiki-node` 三选一；`--dry-run` 仅打印将执行的命令。

## 执行后

1. 向用户报告：文档标题、飞书链接（`doc_url`）、`doc_id`。
2. 若创建了含空白画板的文档，检查返回 `board_tokens`，需继续用 `lark-whiteboard` 填充（见官方 lark-doc skill）。
3. 上传失败时：保留 `lark-cli` 完整错误输出，区分权限不足、token 无效、内容格式错误。

## 规范来源

| 内容 | 文件 |
|------|------|
| 命令参数、Token 提取、认证 scope | `references/lark-cli-commands.md` |
| 目录一键上传 | `scripts/upload_doc_folder.py` |
| Lark-flavored Markdown 语法 | 官方 `lark-doc` skill（`npx skills add larksuite/cli -s lark-doc -y`） |
