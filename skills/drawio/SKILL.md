---
name: drawio
description: 按 flowchart.md 规范生成 draw.io 流程图；可用 scripts/export_drawio.py 导出 PNG/PDF/SVG。用户请求画 drawio、流程图、导出 png 或生成 .drawio 时使用。
---

# Draw.io 绘图

按用户指定图类型生成 draw.io 图或可执行的绘图指导。**当前仅支持流程图（flowchart）**，须遵守 `references/flowchart.md` 中的规范。

## 执行流程

1. **确认图类型**  
   用户已明确为流程图则直接采用；未指定或为其他类型（时序图、类图、ER 图等）时，说明本 skill 仅支持流程图，询问是否按流程图处理或请用户改用其他工具。

2. **收集绘图内容**  
   收集步骤、判断、分支、「是/否」含义、开始与结束；信息不足时向用户追问后再继续。

3. **加载规范**  
   读取 `references/flowchart.md`，应用其中的样式、节点与连接线约束、画布规则。

4. **生成输出**  
   - **优先**：生成可直接在 draw.io 中使用的未压缩 XML 或完整 `.drawio` 文件。  
   - **备选**：给出分步绘图说明（形状、连线、绕行等），并注明须满足 flowchart.md 的样式与约束。  
   - 默认输出文件名：`flowchart.drawio`（或与用户约定）。

5. **画布与超界检查**  
   估算或检查节点与连接线是否在画布范围内；若有超出，在输出中明确提醒用户并说明可能超出的方向或区域。

6. **导出 PNG / PDF（按需）**  
   用户要求「转 png」「导出图片」，或详细设计 README 需嵌入流程图时：
   - 使用 **`scripts/export_drawio.py`** 导出（勿手写各平台 draw.io 路径）。
   - 默认参数：`-f png -b 20 --width 1100`。
   - 示例（skill 根目录为当前工作目录时调整路径）：

     ```bash
     python .cursor/skills/drawio/scripts/export_drawio.py \
       "<输出目录>/flowchart.drawio" \
       -o "<输出目录>/flowchart.png" \
       --width 1100 -b 20
     ```

   - README 第 1 节嵌入：`![标题](./flowchart.png)`，并保留源文件链接：`[flowchart.drawio](./flowchart.drawio)`。
   - 若脚本报错「draw.io desktop not found」，提示安装桌面版或设置 `DRAWIO_EXECUTABLE`。
   - 脚本参数与退出码见 `scripts/README.md`。

## 规范来源

| 内容 | 文件与章节 |
|------|------------|
| 画布、节点形状与样式、连接线样式、画布规则、流程图结构 | `references/flowchart.md` 全文 |
| 节点与连接线约束与规则 | `references/flowchart.md` **§3** |
| 输出自检清单 | `references/flowchart.md` **§7** |
| 导出 draw.io | `scripts/export_drawio.py`、`scripts/README.md` |

生成流程图时，节点与连接线的约束与规则以 **§3** 为准；样式与坐标等见该文件其余章节。生成后按 **§7** 自检。
