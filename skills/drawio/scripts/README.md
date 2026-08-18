# draw.io 导出脚本

通过 **draw.io 桌面版** CLI（`-x` 导出模式）将 `.drawio` 转为 PNG / PDF / SVG / JPG / XML。

## 依赖

- [draw.io Desktop](https://github.com/jgraph/drawio-desktop/releases)（非浏览器在线版）
- Python 3.8+（仅 `export_drawio.py` 需要）

## 自动查找 draw.io

脚本按以下顺序查找可执行文件：

1. 环境变量 `DRAWIO_EXECUTABLE`
2. 系统 PATH 中的 `draw.io` / `drawio`
3. Windows 常见安装路径：
   - `C:\Program Files\draw.io\draw.io.exe`
   - `%LOCALAPPDATA%\Programs\draw.io\draw.io.exe`
4. macOS：`/Applications/draw.io.app/Contents/MacOS/draw.io`

## 用法

### Python（推荐，跨平台）

```bash
# 导出 PNG（默认与输入同目录、同名 .png）
python scripts/export_drawio.py path/to/flowchart.drawio

# 指定输出与宽度（详细设计文档常用）
python scripts/export_drawio.py path/to/flowchart.drawio \
  -o path/to/flowchart.png \
  --width 1100 -b 20

# 导出 PDF
python scripts/export_drawio.py path/to/flowchart.drawio -f pdf -o path/to/flowchart.pdf
```

### PowerShell（Windows）

```powershell
.\scripts\export_drawio.ps1 `
  -Input "path\to\flowchart.drawio" `
  -Output "path\to\flowchart.png" `
  -Width 1100
```

## 参数说明

| 参数 | 说明 |
|------|------|
| `input` | 输入 `.drawio` 文件（必填） |
| `-o, --output` | 输出路径；省略则与输入同目录、换扩展名 |
| `-f, --format` | `png`（默认）/ `pdf` / `svg` / `jpg` / `xml` |
| `-b, --border` | 边距，默认 `20` |
| `--width` | 按宽度适配，保持比例 |
| `--height` | 按高度适配，保持比例 |
| `-s, --scale` | 缩放系数 |
| `-t, --transparent` | PNG 透明背景 |
| `-p, --page-index` | 多页时指定页码（从 1 开始） |
| `--drawio` | 手动指定 draw.io 可执行文件路径 |

## 退出码

| 码 | 含义 |
|----|------|
| 0 | 成功 |
| 1 | 输入文件不存在 |
| 2 | 未找到 draw.io 可执行文件 |
| 3 | draw.io 导出失败 |
| 4 | 导出后输出文件未生成 |

## 与 SKILL 配合

Agent 在生成 `flowchart.drawio` 后，若 README 需嵌入图片，应执行本脚本导出 `flowchart.png`，再在文档第 1 节使用 `![...](./flowchart.png)`。
