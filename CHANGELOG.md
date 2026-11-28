# Changelog

## 1.0.0 — 2026-11-28

首个版本。

### 功能

- 把 `pack.mcmeta` 从 1.21 口径（`pack_format: 64` + `supported_formats` / `min_format` / `max_format`）降到 1.20.1 口径（`pack_format: 15`）。
- 丢弃 1.20.1 不支持的 `overlays` 区块与对应 overlay 目录（`pre_1_21_6` / `pre_1_21_5` / `from_26_1` 等），保留其它自定义顶层区块（`animationframework` 等模组元数据）。
- `data/<ns>/` 目录单数 → 复数改名：`advancement`、`recipe`、`loot_table`、`predicate`、`item_modifier`、`function`、`structure`，以及 `tags/<kind>/` 下的 `block` / `item` / `entity_type` / `fluid` / `game_event` 等。
- 配方（recipe）语法转换：
  - 裸字符串 ingredient → `{"item": ...}` / `{"tag": ...}`，并补全 `minecraft:` 命名空间。
  - `result.id` → `result.item`。
  - 丢弃 1.21 才有的 `result.components`。
  - 剥离所有带命名空间的根级键（`x:requires_accessories`、`neoforge:conditions` 等），1.20.1 解析器不认识未知根键。
  - 保留模组自定义 recipe type（如 `needsofnature:crafting_*`），只转换不丢弃。
- 进度（advancement）转换：`criteria.<x>.conditions.items` 里的裸字符串 / `#tag` / 数组内 `#tag` 规范成 1.20.1 要求的 `JsonArray` 或 `{"tag": ...}` 形状。
- 实体档案（`non_entity_profiles/*.json` 等）里引用 1.20.1 不存在实体的整条记录剔除。
- 内置 1.20.1 注册表快照（1255 物品 / 1003 方块 / 125 实体类型），用于识别 1.21 新增内容并给出报告。
- `--substitute OLD=NEW` 物品同名替换；`--drop-entity ID` 手动强删；`--drop-broken-recipes` 丢弃引用缺失物品的配方；`--dry-run` 只报告不写文件；`--json` 机器可读报告。
- 可作为库使用：`convert_pack` / `downgrade_mcmeta` / `convert_recipe`。

### 已知限制

- 战利品表、世界生成、结构的字段差异不处理，原样保留。
- 数据组件（data components）在 1.20.1 无对应机制，只能丢弃。
- 模组自定义资源路径（`animationframework`、`geckolib` 等）不动。
- 转换必须在打包阶段完成——外部数据包进入游戏时不经过模组自己的适配层。

### 验证

- 44 个单元 / 端到端测试。
- 用 `NeedsOfNature` 1.6.2 官方内容包（864 条目）实测：796 条目输出、29 条配方转换、6 个 1.21 实体剔除；挂到 1.20.1 Forge 服务端后 `Loaded 1280 advancements`、`Loaded 7 recipes`、0 条 `Parsing error`。
