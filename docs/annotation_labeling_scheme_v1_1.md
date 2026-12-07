# Droplet Vision 标注内容方案 v1.1

Droplet Annotation Labeling Scheme v1.1

- Version: 1.1
- Status: Approved baseline
- Scheme ID: `droplet_annotation_scheme_v1_1`
- Scope: Object annotation + frame-level phenomenon/state annotation + quality flag
- Event onset annotation: Not included

本规范在 [v1.0 标注内容方案](annotation_labeling_scheme_v1.md) 上新增一个光学视觉类别。
除本文件明确列出的新增项外，原六类对象、十个帧状态及独立质量标记 `uncertain`
的定义和规则继续沿用 v1.0。Object 与 Frame State 始终分离。
数据边界继续遵守 [数据架构](data_architecture_concept_v1.md)。

## 对象注册表与显示顺序

| 显示顺序 | Stable ID | 中文名称 | English | 主要几何类型 |
|---|---|---|---|---|
| 1 | `parent_droplet` | 父液滴 | Parent droplet | Polygon |
| 2 | `internal_cavity_candidate` | 内部空腔候选区 | Internal cavity candidate | Polygon |
| 3 | `refracted_light_region` | 折射透光 | Refracted light region | Polygon |
| 4 | `daughter_droplet` | 子液滴 | Daughter droplet | Polygon / Point |
| 5 | `flame` | 火焰 | Flame | Polygon |
| 6 | `support_structure` | 载滴杆 | Droplet support rod | Polygon / BBox |
| 7 | `soot` | 烟炱 | Soot | Polygon |

BBox 仍是兼容的底层几何类型，主人工工具栏不展示 BBox。

## 折射透光：独立光学视觉特征

- Stable ID：`refracted_light_region`
- 中文显示名称：折射透光
- English display name：Refracted light region
- Group：`Optical feature`
- 自动实例名前缀：`Refraction`，例如 `Refraction_01`
- 显示颜色：`#39BFD4`
- 工具：Polygon；Magic Wand → Polygon；确认后沿用普通轮廓编辑与历史机制。

标注液滴图像中被人工判断为折射、透光相关的可见区域。该类别表达人工对图像特征的判断，
不单凭亮度或形状证明其物理成因。它不是气泡、空腔、子液滴或物理事件。

**不得根据此标签自动判定 Nucleation、Bubble growth、Puffing 或其他 Frame State。**
帧状态仍需独立判断；可见光学区域本身不是成核或气泡生长证据。

允许与父液滴空间标注重叠。两条标注各自保存 raw 图像坐标，不对父液滴做裁剪、
扣除、合并或重绘；父液滴外轮廓及其几何面积定义不变。
显示色、实例名和图层可见性不改变科学类别或几何。

## 配置与兼容策略

新建标注文档默认使用
[v1.1 Scheme](../configs/annotations/droplet_annotation_scheme_v1_1.json)
及 [v1.1 taxonomy](../configs/annotations/default_taxonomy_v1_1.json)。
UI 顺序由 `display.object_order` 控制。
taxonomy 数组在原六项之后追加新类别，原六项的位置、stable ID、颜色和记录均保留。
UI 第三项不代表训练类别编号；本次不重排既有类别索引、不迁移模型、不重新训练。

[v1.0 Scheme](../configs/annotations/droplet_annotation_scheme_v1.json)
与 [v1.0 taxonomy](../configs/annotations/default_taxonomy.json) 继续保留。
加载旧 JSON 或 `.dvrpkg` 使用其保存的方案，不自动升级，不改变历史标注。
早期无 Scheme 快照的文档保持无版本状态，并使用其原 taxonomy（缺省为 v1.0）显示。

显式升级：在 Cine 模式加载旧标注 JSON，在左侧 **标注体系 / Annotation Scheme**
选择 **液滴标注方案 v1.1 / Droplet annotation scheme v1.1**，点击 **应用 / Apply**。
选择下拉项本身不执行升级。Apply 更新方案快照和 taxonomy，并记录升级来源；
既有 annotation IDs、geometry、label IDs、帧状态及历史记录不会重新分类。
需要保留原文件时另存为新的 JSON。

**历史 `internal_cavity_candidate` 不会自动转为 `refracted_light_region`。**
新标注包携带当前方案快照；旧包继续使用原方案进行离线编辑与审阅。
包内可通过专门的 **升级标注方案…** 将标准 v1.0 方案显式升级到 v1.1，保留已完成的标注；
普通 Apply/Modify 仍被锁定。升级前确认新增类别及兼容性信息，升级后优先另存新 `.dvapkg`。
原始 base 快照与哈希保留用于合并，迁移记录单独保存。返回源项目时，源 JSON 必须先显式
升级到 v1.1；否则拒绝导入并提示升级步骤。详见 [标注包升级流程](annotation_package.md#upgrading-a-partly-annotated-package)。
返回包仍经 Reviewed candidate / conflict 流程，不自动覆盖 canonical Ground Truth。

## 版本政策

新增类别属于语义版本变更，因此使用 v1.1，而非修改已冻结的 v1.0。
后续新增、删除、拆分、合并标签或实质改变判据仍必须升级版本并记录迁移方式。
raw pixels、TIME64、Ref90 和 AnnotationDocument 的记录格式不因本次新增类别改变。

操作步骤见 [Annotation Editor](annotation_editor.md)；离线交换见
[Annotation Package](annotation_package.md)。
