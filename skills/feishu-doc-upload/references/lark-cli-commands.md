# lark-cli 飞书文档上传命令参考

## Token 提取

从飞书浏览器 URL 提取目标目录 token：

| 类型 | URL 示例 | Token |
|------|----------|-------|
| 知识库节点 | `https://xxx.feishu.cn/wiki/wikcnAbCdEf` | `wikcnAbCdEf` |
| 知识空间 | `https://xxx.feishu.cn/wiki/settings/7000000000000000000` | `7000000000000000000` |
| 云空间文件夹 | `https://xxx.feishu.cn/drive/folder/fldcnAbCdEf` | `fldcnAbCdEf` |
| 云文档 | `https://xxx.feishu.cn/docx/doxcnAbCdEf` | `doxcnAbCdEf` |

列出知识库空间与子节点：

```bash
lark-cli wiki +space-list
lark-cli wiki +node-list --space-id "<space_id>"
lark-cli wiki +node-list --space-id "<space_id>" --parent-node-token "wikcnXXXX"
```

## 认证与权限

```bash
lark-cli config show
lark-cli auth status
lark-cli auth login          # 设备码登录
lark-cli auth check          # 检查当前 token scope
```

常用 scope：

| 操作 | Scope |
|------|-------|
| 创建云文档 | `docx:document:create` |
| 读取云文档 | `docx:document:readonly` |
| 更新云文档 | `docx:document:write_only` |
| 上传媒体 | `docs:document.media:upload` |
| 上传文件到云空间 | `drive:file:upload` |
| 搜索文档 | `search:docs:read` |

默认以**用户身份**（`--as user`）上传；应用身份用 `--as bot`，创建后可能需 `permission_grant` 授权。

## docs +create

创建飞书云文档（Markdown 转富文本）。

```bash
lark-cli docs +create \
  --api-version v2 \
  --title "标题" \
  --wiki-node "wikcnXXXX" \
  --markdown @/path/to/README.md
```

| 参数 | 说明 |
|------|------|
| `--markdown` | 必填；支持 `@file`、`-`（stdin） |
| `--title` | 文档标题 |
| `--wiki-node` | 知识库节点（与下面两项互斥） |
| `--wiki-space` | 知识空间 ID；`my_library` = 个人知识库 |
| `--folder-token` | 云空间文件夹 |
| `--api-version v2` | 推荐；v1 将废弃 |
| `--dry-run` | 仅打印请求 |

返回字段：`doc_id`、`doc_url`（wiki 下可能是 `/wiki/...` 链接）。

**注意**：后续 `+media-insert` 请用 `doc_id`，不要直接用 wiki 形式的 `doc_url`。

## docs +update

```bash
lark-cli docs +update --api-version v2 \
  --doc "doxcnXXXX" \
  --mode overwrite \
  --markdown @README.md
```

| `--mode` | 说明 |
|----------|------|
| `append` | 追加到文档末尾 |
| `overwrite` | 覆盖全文 |
| `replace_range` | 按选中范围替换（需 `--selection-with-ellipsis` 或 `--selection-by-title`） |
| `insert_before` / `insert_after` | 在选中块前/后插入 |
| `delete_range` | 删除选中范围 |

## docs +media-insert

将本地图片/文件插入已有文档。

```bash
lark-cli docs +media-insert \
  --doc "doxcnXXXX" \
  --file ./flowchart.png \
  --type image \
  --width 1100
```

| 参数 | 说明 |
|------|------|
| `--type` | `image`（默认）或 `file` |
| `--width` / `--height` | 图片显示尺寸（像素） |
| `--caption` | 图片说明 |
| `--selection-with-ellipsis` | 插入到匹配文本块附近 |

Wiki URL 会自动解析；`--doc` 支持 token 或 `https://...feishu.cn/docx/...` URL。

## markdown +create

创建 Drive 原生 `.md` 文件（非云文档转换）。

```bash
lark-cli markdown +create \
  --file README.md \
  --folder-token fldcnXXXX \
  --name "README.md"
```

仅支持 `--folder-token`，不支持 wiki 节点。

## drive +upload

上传任意文件到云空间或知识库节点下。

```bash
lark-cli drive +upload \
  --wiki-token "wikcnXXXX" \
  --file ./flowchart.png

lark-cli drive +upload \
  --folder-token "fldcnXXXX" \
  --file ./attachment.pdf
```

`--file-token` 可覆盖已有文件。

## drive +import

将本地 Office 文件导入为在线文档。

```bash
lark-cli drive +import \
  --file ./report.docx \
  --type docx \
  --folder-token fldcnXXXX
```

`--type`：`docx` | `sheet` | `bitable`。

## drive +push

本地目录镜像到云空间文件夹。

```bash
lark-cli drive +push \
  --local-dir ./docs \
  --folder-token fldcnXXXX \
  --if-exists smart
```

- 仅处理普通文件；不覆盖已有在线文档（docx/sheet 等）。
- `--delete-remote --yes` 会删除远端多余文件，慎用。

## 常见错误

| 错误 | 可能原因 | 处理 |
|------|----------|------|
| 401 / token invalid | 未登录或 token 过期 | `lark-cli auth login` |
| 403 / no permission | scope 不足或无目录写权限 | 检查应用 scope 与目录 ACL |
| wiki node not found | token 错误或节点已删除 | 核对 URL 中的 token |
| markdown parse error | 不符合 Lark-flavored Markdown | 检查 HTML 标签转义、表格语法 |
| mutually exclusive flags | 同时传了 wiki-node 与 folder-token | 只保留一个目标参数 |

## 延伸阅读

- 官方 CLI：https://github.com/larksuite/cli
- 官方 Agent Skills：`npx skills add larksuite/cli -g -y`
- Lark-flavored Markdown：安装 `lark-doc` skill 后查阅 `lark-doc-create` 参考
