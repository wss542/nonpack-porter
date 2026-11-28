# nonpack-porter

把 **Minecraft 1.21+ 的数据包 / 资源包（content pack）降级成 1.20.1 能加载的形式**。

一个纯 Python 的命令行工具，零第三方依赖。它做的事情，就是把「为什么要改、改成什么」全部自动化：

| 问题 | 1.21+ 的写法 | 1.20.1 需要的写法 | 工具怎么处理 |
|---|---|---|---|
| 包版本号 | `pack_format: 64`、`supported_formats: [34,121]` | `pack_format: 15` | 重写 `pack` 区块；丢掉 `supported_formats` / `min_format` / `max_format` |
| overlay 目录 | `overlays.entries` + `pre_1_21_6/` 等目录 | 没有 overlay 机制 | 整体跳过这些目录（1.20.1 永远读不到） |
| 数据目录名 | `data/<ns>/recipe/`、`advancement/`、`loot_table/` | `recipes/`、`advancements/`、`loot_tables/`（**复数**） | 按 1.20.1 真实目录名改名 |
| 标签目录 | `tags/item/`、`tags/block/`、`tags/entity_type/` | `tags/items/`、`tags/blocks/`、`tags/entity_types/` | 同上 |
| 配方 ingredient | `"minecraft:stone"`、`"#minecraft:logs"` | `{"item": "minecraft:stone"}`、`{"tag": "minecraft:logs"}` | 字符串/标签 → 对象 |
| 配方 result | `{"id": "...", "components": {...}}` | `{"item": "..."}` | `id`→`item`，`components` 丢弃 |
| 进度条件 | `conditions.items: "minecraft:x"` / `"#tag"` | `items` 必须是**物品 id 数组**，标签走独立 `tag` 字段 | 裸字符串包成数组；`#tag` 改写成 `{"tag": "..."}` |
| 模组条件根键 | `"somemod:load_condition": true` | 不认识未知根键，直接报错 | 剥掉所有带命名空间的根键 |
| 1.21 新实体 | `minecraft:breeze`、`armadillo`、`bogged`… | 注册表里没有 | 从实体档案 JSON 里剔除对应条目 |
| 1.21 新物品 | `minecraft:copper_nugget` 等 | 注册表里没有 | 报告；或用 `--substitute` 换成 1.20.1 物品 |

> 关键点：这些转换**必须在打包阶段做完**。很多模组（例如它自己会适配老版本的模组）在读取外部包时会绕过自己的适配层，最终交给原版 `RecipeManager` / `ReloadableResourceManager` 的就是包里那份原样的 JSON，转换器不做，进游戏就报 `Parsing error`。

## 安装

从 [Releases](../../releases) 下载 `nonpack_porter-1.0.0-py3-none-any.whl` 再装：

```bash
pip install nonpack_porter-1.0.0-py3-none-any.whl
nonpack-porter --version
```

不想装也能直接用源码（仓库根目录执行）：

```bash
python -m nonpack_porter --help
```

要求 Python ≥ 3.9，无第三方依赖。

## 用法

```bash
# 最基本：把一个包转成 1.20.1 兼容版
nonpack-porter MyPack-1.21.zip MyPack-1.20.1.zip

# 先看会改哪些东西，不写文件
nonpack-porter MyPack-1.21.zip --dry-run

# 把 1.21 才有的铜粒换成铁粒（避免配方引用不到物品）
nonpack-porter MyPack.zip Out.zip --substitute minecraft:copper_nugget=minecraft:iron_nugget

# 额外强删某个实体档案条目
nonpack-porter MyPack.zip Out.zip --drop-entity minecraft:camel_husk

# 引用不存在物品的配方直接丢弃（默认保留并给出警告）
nonpack-porter MyPack.zip Out.zip --drop-broken-recipes

# 机器可读的报告
nonpack-porter MyPack.zip Out.zip --json
```

`--dry-run` 输出示例：

```
source: E:\packs\MyPack-1.21.zip
entries: 864
pack.mcmeta: pack_format=64, supported_formats=[34, 121], min_format=34, max_format=121
overlay dirs: pre_1_21_6, pre_1_21_5, from_26_1
directory renames needed:
  data/example/advancement -> data/example/advancements  (9)
  data/example/recipe -> data/example/recipes  (29)
  data/example/tags/item -> data/example/tags/items  (3)
```

转换完成后的报告会逐项列出：跳过多少 overlay 文件、改了哪些目录、转换/丢弃了多少配方、剔除了哪些实体条目、做了哪些物品替换，以及所有引用 1.20.1 不存在物品的配方（这些在游戏内加载时会失败，需要人工决定换材料还是删掉）。

## 作为库使用

```python
from nonpack_porter import convert_pack

report = convert_pack(
    "MyPack-1.21.zip",
    "MyPack-1.20.1.zip",
    item_substitutions={"minecraft:copper_nugget": "minecraft:iron_nugget"},
    extra_drop_entities=["minecraft:camel_husk"],
    drop_broken_recipes=False,
)
print(report.text())
```

单独用某一层也可以：

```python
from nonpack_porter import downgrade_mcmeta, convert_recipe
from nonpack_porter.paths import rewrite_data_path

rewrite_data_path("data/example/recipe/foo.json")   # data/example/recipes/foo.json
convert_recipe({"type": "minecraft:crafting_shapeless", "ingredients": ["minecraft:stone"],
                "result": {"id": "example:x"}}).data
```

## 内置的 1.20.1 注册表快照

`nonpack_porter/data/registry-1.20.1.json` 是从 1.20.1 官方 merged jar 里 `net.minecraft.item.Items`（1255 个）、`net.minecraft.block.Blocks`（1003 个）、`net.minecraft.entity.EntityType`（122 个）的静态字段名抽出来的，运行时不需要 Java。

它的用途只有一个：判断 `minecraft:xxx` 在 1.20.1 里**认不认得**。非 `minecraft` 命名空间（模组自己的物品）一律当作已知——转换器无从得知模组注册了什么，误删比留着更糟。

重新生成（需要一份 1.20.1 merged jar）：

```bash
python tools/extract_registry.py /path/to/minecraft-merged.jar
```

## 范围与已知限制

**能自动处理的**

- `pack.mcmeta` 版本降级、overlay 目录剥离
- `data/<ns>/` 单数→复数目录改名（`recipe` / `advancement` / `loot_table` / `predicate` / `item_modifier` / `function` / `structure`，以及 `tags/<kind>/`）
- 原版配方类型的 ingredient / result 语法转换
- 进度（advancement）里 `items` 的裸字符串 / `#tag` 形状修正
- 实体档案 JSON 里引用 1.21 新实体的条目
- 引用 1.20.1 不存在物品的**报告**（不自动删，避免把还能跑的配方删掉）

**不会自动处理的（需要人工判断）**

- **战利品表、世界生成、结构**的格式差异：1.20.1 与 1.21 在这几块有零星字段变化（例如 `loot_table` 的 `functions` 字段、`worldgen` 的 `biome` 字段），本工具不动它们——原样保留，让游戏自己报错，比猜错好。
- **数据组件（data components）**：1.21 的 `components` 在 1.20.1 完全没有对应机制，只能丢弃。带染色/自定义名的配方结果会失去这些属性。
- **模组自定义的资源路径**（如 `animationframework`、`geckolib` 的目录）不动，因为那是模组自己的约定，不是原版规则。
- **1.21 新物品替换**：工具只报告不猜（除了你显式 `--substitute` 的），因为「铜粒换成铁粒」对不对只有你知道。同名替换会同时应用到配方和进度。
- **`pack_format` 之外的自定义元数据区块**原样保留，方便模组继续读取。

## 为什么需要它

以某个为 1.21 制作的内容包为例：它的 `pack.mcmeta` 写着 `pack_format: 64` + `supported_formats: [34, 121]`，而 1.20.1 的 `pack_format` 是 **15** —— 下界 34 已经高于 15，游戏直接判定「这个包太新」拒绝加载。即便强行加载，配方也全都放在 `data/<ns>/recipe/`（单数）里，1.20.1 的 `RecipeManager` 只扫 `recipes/`（复数），一个都不会被读到；再加上 ingredient 的裸字符串写法、`result.id`、`components`，即便扫到了也会全部解析失败。

这些差异一条条手工改，很容易漏；工具化之后是可复现的。

## 开发

```bash
python -m pytest tests -q     # 44 个测试
```

目录结构：

```
nonpack_porter/
  mcmeta.py       pack.mcmeta 降级
  paths.py        数据目录单→复数
  recipes.py      配方语法转换
  advancements.py 进度条件形状修正
  entities.py     实体档案过滤
  registry.py     1.20.1 注册表快照查询
  converter.py    主流程（读 zip/目录 → 逐条转换 → 写 zip）
  cli.py          命令行
  data/registry-1.20.1.json
tests/            44 个单元 + 端到端测试
```

## 打包发布

```bash
python -m build            # 产出 dist/*.whl 与 dist/*.tar.gz
```

## License

MIT
