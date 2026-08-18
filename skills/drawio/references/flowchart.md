# Draw.io 流程图规范

本文档定义流程图的默认样式、节点约束、连接线规则与画布规则。本 skill 生成流程图时必须遵守。

---

## 1. 画布与页面

| 项 | 取值 | 说明 |
|----|------|------|
| 背景色 | `#FFFFFF` | mxGraphModel 中 `background="#ffffff"` |
| 网格 | 开启，gridSize=10 | `grid="1" gridSize="10"` |
| 网格颜色 | `#D0D0D0` | 若 draw.io 支持：`gridColor=#D0D0D0` |
| 页面尺寸 | 按内容设定 | `pageWidth`、`pageHeight`，留 20–40px 边距 |

---

## 2. 节点形状与样式

### 2.1 形状类型与用途

| 用途 | 形状 | style 关键片段 | 典型尺寸（宽×高） |
|------|------|----------------|------------------|
| 开始/结束 | 椭圆 ellipse | `ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontSize=12` | 开始约 180×50，结束约 120×69 |
| 判断 | 菱形 rhombus | `rhombus;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontSize=11` | 约 160–180×60–79 |
| 流程/处理/提示 | 矩形 | `rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontSize=11` | 流程 180–240×40，提示可 120–150×40–59 |

### 2.2 节点样式统一约定

- **填充**：`fillColor=#FFFFFF`
- **边框**：`strokeColor=#000000`
- **文字**：`fontColor=#000000`，`whiteSpace=wrap`，`html=1`
- **字号**：主流程/判断 11–12，提示/次要 10

### 2.3 节点 style 模板（复制即用）

- **椭圆（开始/结束）**  
  `ellipse;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontSize=12;`

- **菱形（判断）**  
  `rhombus;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontSize=11;`

- **矩形（流程/提示）**  
  `rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontSize=11;`

---

## 3. 节点与连接线约束与规则（统一约定）

以下约束与规则生成流程图时必须遵守，节点与连接线相关约定集中在本节。

### 3.1 节点约束

| 约束 | 说明 |
|------|------|
| **只有一个结束节点** | 图中有且仅有一个结束节点，所有流程/分支最终汇合到该节点。 |
| **节点不重叠** | 任意两个节点的包围矩形不得相交或重叠。 |
| **节点间距不少于 30px** | 任意两节点横向、纵向最近边距均 ≥ 30px（以 mxGeometry 矩形为准）。 |
| **判断节点出口方向** | 「是/成功」：连接线向左，从菱形左边出发（`exitX=0`, `exitY=0.5`），首段水平向左；「否/失败」：连接线向右，从菱形右边出发（`exitX=1`, `exitY=0.5`），首段水平向右。 |
| **分支节点左右摆放** | 「是/成功」分支子节点放在父节点**左侧**，「否/失败」分支子节点放在父节点**右侧**，避免连线穿节点。 |

### 3.2 连接线约束

| 类型 | 约束 | 说明 |
|------|------|------|
| **端点角色唯一** | 节点边框上的同一连接点要么只作为连接线的**起点**（exit），要么只作为**终点**（entry）；不允许同一位置既出边又入边。 | 适用于所有边的起止点。 |
| **折点（waypoints）** | 走线方式为 orthogonal（`edgeStyle=orthogonalEdgeStyle`）。折点尽量少：能一个折点连接就不用两个；在 `mxGeometry` 下用 `<Array as="points">` + `<mxPoint x="..." y="..."/>` 定义。 | — |
| **多线汇入同一节点** | 在满足约束优先级与起止点选择的前提下，接近段可对齐，汇入段可适当重叠；若重叠会穿节点则必须错开或绕行。 | — |

#### 连接线约束优先级（高→低）

1. 连接线不可穿过任何节点；
2. 连接线离开源、进入目标时须垂直于该边，且首段/末段不得与节点边共线重叠，且不得与自身反向180度重叠；
3. 连接线不可在节点内弯曲。

#### 连接线起点选择

- **可选节点边**：节点下、左、右边；
- **优先级**：下边框中点 > 左或右边框中点。  
  （「框中点」指该边中点，下同。）

#### 连接线止点选择

- **可选节点边**：节点上、左、右边；
- **优先级**：上边框中点 > 左或右边框中点。

### 3.3 连接线起止点坐标与常用方向

- 节点边框连接点用**相对坐标**：0 = 左/上，0.5 = 中，1 = 右/下。**exitX, exitY** 表示边从源节点哪条边离开，**entryX, entryY** 表示边从哪条边进入目标节点。

| 方向 | 源节点（离开） | 目标节点（进入） |
|------|----------------|------------------|
| 向下 | `exitX=0.5;exitY=1` | `entryX=0.5;entryY=0` |
| 向左 | `exitX=0;exitY=0.5` | `entryX=1;entryY=0.5` |
| 向右 | `exitX=1;exitY=0.5` | `entryX=0;entryY=0.5` |
| 向上 | `exitX=0.5;exitY=0` | `entryX=0.5;entryY=1` |

记忆：**exitY=1** 底边出（向下），**exitY=0** 顶边出（向上），**exitX=0** 左边出（向左），**exitX=1** 右边出（向右）；entry 同理表示「进入」目标的边。

---

## 4. 连接线（边）样式

### 4.1 边样式

| 项 | 取值 | 说明 |
|----|------|------|
| 走线方式 | 正交 orthogonal | `edgeStyle=orthogonalEdgeStyle`，仅水平+竖直折线 |
| 箭头 | 终点空心三角 | `endArrow=open` |
| 线条颜色 | `#474747` | `strokeColor=#474747` |
| 边标签（是/否） | 黑字白底、10 号字 | `fontColor=#000000;labelBackgroundColor=#FFFFFF;fontSize=10` |

**边 style 模板：**

- 无标签：`edgeStyle=orthogonalEdgeStyle;endArrow=open;html=1;strokeColor=#474747;`
- 带「是/否」标签：`edgeStyle=orthogonalEdgeStyle;endArrow=open;html=1;strokeColor=#474747;fontColor=#000000;labelBackgroundColor=#FFFFFF;fontSize=10;`

---

## 5. 画布规则（约束）

- 所有节点与连接线（含折点、箭头）**必须在画布范围内**，不得超出 `pageWidth`、`pageHeight`。
- 若会超出：必须在输出中提醒用户「部分内容可能超出当前画布，请确认是否放大画布或缩小/移动元素」，并说明可能超出的方向或区域。

---

## 6. 流程图结构约定

- **主流程**：自上而下（开始 → 判断 → 处理 → … → 结束）。
- **判断**：「否」多向右进入下一判断或主流程，「是」多向左到提示/异常，再统一归到结束。
- **结束**：全图仅一个「结束」节点；所有分支最终汇合到该节点。

---

## 7. 输出检查清单

生成流程图或 XML 后，自检：

- [ ] 画布背景 `#FFFFFF`，网格开启（可选 `#D0D0D0`）。
- [ ] 所有节点：`fillColor=#FFFFFF`，`strokeColor=#000000`，`fontColor=#000000`；椭圆/菱形/矩形用途符合 2.1。
- [ ] 节点约束（§3.1）：有且仅有一个结束节点；节点两两不重叠；横向、纵向间距均 ≥ 30px；判断「是」向左、「否」向右；父节点下「是」在左、「否」在右。
- [ ] 连接线：`strokeColor=#474747`，`endArrow=open`，`edgeStyle=orthogonalEdgeStyle`；起止点与方向符合 **§3.2、§3.3**（端点角色唯一、最短距离与空端点、首末段垂直）；正交、直角、不穿节点；多线汇入时可对齐或汇入段重叠。
- [ ] 画布：无内容超出；若有超出，已提醒用户并说明方向/区域。
