"""1.21+ → 1.20.1 配方（recipe）转换。

两版差异（这是转换器的全部依据）：

1. **目录名**：1.20.1 是 `data/<ns>/recipes/`（复数），1.21 是 `recipe/`（单数）。
   目录名不对 1.20.1 根本不扫，配方等于不存在。

2. **ingredient 的写法**：
   - 1.20.1 要求 `{"item": "minecraft:stone"}` 或 `{"tag": "minecraft:logs"}`
   - 1.21 允许直接写字符串 `"minecraft:stone"` / `"#minecraft:logs"`
   1.21 也会把对象写法宽容掉，所以转换方向是单向的：字符串 → 对象，对象原样。

3. **result 的写法**：
   - 1.20.1 用 `{"item": ..., "count": ...}`
   - 1.21 用 `{"id": ..., "count": ..., "components": {...}}`
   `id` 在 1.20.1 会被忽略，因此 `id` 必须改名成 `item`；
   `components` 是 1.21 的数据组件，1.20.1 没有这个概念，只能丢弃
   （能还原的少数几个组件会降级成 1.20.1 的等价写法，见 `_convert_components`）。

4. **自定义条件键**：模组常在配方根上加自己的条件（如
   `"needsofnature:requires_accessories": true`）。1.20.1 的配方解析器不认识未知
   根键会直接报错，必须剥掉。
"""

from __future__ import annotations

import copy
from typing import Any, Dict, Iterable, List, Tuple

from . import registry

# 1.20.1 认识的配方类型
KNOWN_RECIPE_TYPES = {
    "minecraft:crafting_shaped",
    "minecraft:crafting_shapeless",
    "minecraft:crafting_special_armordye",
    "minecraft:crafting_special_bannerduplicate",
    "minecraft:crafting_special_bookcloning",
    "minecraft:crafting_special_firework_rocket",
    "minecraft:crafting_special_firework_star",
    "minecraft:crafting_special_firework_star_fade",
    "minecraft:crafting_special_mapcloning",
    "minecraft:crafting_special_mapextending",
    "minecraft:crafting_special_repairitem",
    "minecraft:crafting_special_shielddecoration",
    "minecraft:crafting_special_shulkerboxcoloring",
    "minecraft:crafting_special_suspiciousstew",
    "minecraft:crafting_special_tippedarrow",
    "minecraft:smelting",
    "minecraft:blasting",
    "minecraft:smoking",
    "minecraft:campfire_cooking",
    "minecraft:stonecutting",
    "minecraft:smithing_transform",
    "minecraft:smithing_trim",
}

# 这些字段是单个 ingredient
_SINGLE_INGREDIENT_FIELDS = (
    "ingredient",
    "template",
    "base",
    "addition",
)

# 1.20.1 的配方解析器不容忍的根键（模组条件、1.21 新键）
_DROP_ROOT_KEYS = (
    "needsofnature:requires_accessories",
    "neoforge:conditions",
    "forge:conditions",
    "fabric:load_conditions",
    "conditions",
)

# 1.21 → 1.20.1 的组件降级表：能在 1.20.1 表达的极少
_COMPONENT_TRANSLATIONS = {
    # minecraft:dyed_color 数字 → 1.20.1 的 color 字段（仅部分物品支持，保留为提示）
    "minecraft:custom_name": None,
    "minecraft:lore": None,
}


class RecipeConversion:
    __slots__ = ("data", "notes", "dropped", "unknown_items")

    def __init__(
        self,
        data: Dict[str, Any] | None,
        notes: List[str],
        dropped: bool,
        unknown_items: List[str],
    ):
        self.data = data
        self.notes = notes
        self.dropped = dropped
        self.unknown_items = unknown_items


def _normalize_id(value: str) -> str:
    value = value.strip()
    if value.startswith("#"):
        return value
    if ":" not in value:
        return "minecraft:" + value
    return value


def _is_namespaced(key: str) -> bool:
    """`modid:condition` 这类键一定不是原版配方字段。"""
    return isinstance(key, str) and ":" in key


def convert_ingredient(
    value: Any,
    *,
    item_substitutions: Dict[str, str] | None = None,
    unknown: List[str] | None = None,
) -> Any:
    """把一个 1.21 ingredient 转成 1.20.1 形式。

    - `"stone"` → `{"item": "minecraft:stone"}`
    - `"#logs"` → `{"tag": "minecraft:logs"}`
    - `{"item": "x"}` → 原样（但会把 item 过一遍替换表并记下未知项）
    - `[...]` → 逐个递归
    """
    subs = item_substitutions or {}

    if isinstance(value, str):
        raw = _normalize_id(value)
        if raw.startswith("#"):
            return {"tag": _normalize_id(raw[1:])}
        item = subs.get(raw, raw)
        if unknown is not None and not registry.known("items", item):
            unknown.append(item)
        return {"item": item}

    if isinstance(value, list):
        return [
            convert_ingredient(v, item_substitutions=subs, unknown=unknown) for v in value
        ]

    if isinstance(value, dict):
        out = {}
        for key, inner in value.items():
            if key == "item" and isinstance(inner, str):
                raw = _normalize_id(inner)
                item = subs.get(raw, raw)
                if unknown is not None and not registry.known("items", item):
                    unknown.append(item)
                out[key] = item
            elif key == "tag" and isinstance(inner, str):
                out[key] = _normalize_id(inner).lstrip("#")
            else:
                out[key] = inner
        return out

    return value


def _convert_components(components: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """把 1.21 的 result.components 尽量降级；无法表达的丢弃并记一条说明。"""
    kept: Dict[str, Any] = {}
    notes: List[str] = []
    for key, value in components.items():
        if key == "minecraft:dyed_color" and isinstance(value, int):
            # 1.20.1 没有 dyed_color 组件；皮革染色只能靠 result 之外的机制，丢弃
            notes.append(f"dropped component {key}={value} (no 1.20.1 equivalent)")
        elif key in ("minecraft:custom_name", "minecraft:lore"):
            notes.append(f"dropped component {key} (1.20.1 has no data components)")
        else:
            notes.append(f"dropped component {key} (unknown to 1.20.1)")
    return kept, notes


def convert_recipe(
    recipe: Dict[str, Any],
    *,
    item_substitutions: Dict[str, str] | None = None,
    drop_unknown: bool = False,
) -> RecipeConversion:
    """转换单个配方。返回 `RecipeConversion`，`data is None` 表示该配方应被丢弃。"""
    if not isinstance(recipe, dict):
        return RecipeConversion(None, ["not a JSON object"], True, [])

    notes: List[str] = []
    unknown: List[str] = []
    data = copy.deepcopy(recipe)

    for key in list(data.keys()):
        # 显式列出的条件键，或任何带命名空间的根键（模组自己的条件/元数据），
        # 1.20.1 的配方解析器都不认识，必须剥掉。
        if key in _DROP_ROOT_KEYS or _is_namespaced(key):
            data.pop(key)
            notes.append(f"removed root key {key}")

    rtype = data.get("type")
    if not isinstance(rtype, str):
        return RecipeConversion(None, ["missing type"], True, [])

    # 命名空间不是 minecraft 的配方类型由模组自己注册（如 needsofnature:crafting_wrapper_bottle），
    # 转换器不认识它，但也不能删——原样保留，交给模组解析。
    mod_defined_type = not rtype.startswith("minecraft:")

    if not mod_defined_type and rtype not in KNOWN_RECIPE_TYPES:
        return RecipeConversion(
            None, [f"unsupported recipe type {rtype} on 1.20.1"], True, []
        )

    if mod_defined_type:
        notes.append(f"kept mod-defined recipe type {rtype}")
        # 模组自有类型通常没有 ingredient 字段；若有，仍按通用规则递归转换
        for field in _SINGLE_INGREDIENT_FIELDS:
            if field in data:
                data[field] = convert_ingredient(
                    data[field], item_substitutions=item_substitutions or {}, unknown=unknown
                )
        result = data.get("result")
        if isinstance(result, dict) and "id" in result and "item" not in result:
            result["item"] = result.pop("id")
            notes.append("result.id -> result.item")
        return RecipeConversion(data, notes, False, sorted(set(unknown)))

    subs = item_substitutions or {}

    if rtype == "minecraft:crafting_shaped":
        key_map = data.get("key")
        if isinstance(key_map, dict):
            data["key"] = {
                k: convert_ingredient(v, item_substitutions=subs, unknown=unknown)
                for k, v in key_map.items()
            }
    elif rtype == "minecraft:crafting_shapeless":
        ingredients = data.get("ingredients")
        if isinstance(ingredients, list):
            data["ingredients"] = [
                convert_ingredient(v, item_substitutions=subs, unknown=unknown)
                for v in ingredients
            ]
    else:
        for field in _SINGLE_INGREDIENT_FIELDS:
            if field in data:
                data[field] = convert_ingredient(
                    data[field], item_substitutions=subs, unknown=unknown
                )

    # result
    result = data.get("result")
    if isinstance(result, dict):
        if "id" in result and "item" not in result:
            result["item"] = result.pop("id")
            notes.append("result.id -> result.item")
        if isinstance(result.get("item"), str):
            raw = _normalize_id(result["item"])
            result["item"] = subs.get(raw, raw)
        components = result.pop("components", None)
        if isinstance(components, dict) and components:
            _, comp_notes = _convert_components(components)
            notes.extend(comp_notes)
    elif isinstance(result, str):
        # 极少数 1.21 配方把 result 写成裸字符串
        data["result"] = {"item": subs.get(_normalize_id(result), _normalize_id(result))}
        notes.append("result string -> result object")

    # smithing_transform / smithing_trim 的 result 也是 object，上面已处理

    if unknown:
        unique = sorted(set(unknown))
        notes.append("unknown 1.20.1 item(s): " + ", ".join(unique))
        if drop_unknown:
            return RecipeConversion(
                None, notes + ["dropped because it references 1.20.1-missing items"], True, unique
            )

    return RecipeConversion(data, notes, False, sorted(set(unknown)))


def collect_ingredient_ids(recipe: Any) -> Iterable[str]:
    """递归收集一个配方里出现的所有物品 id（用于 `--check` 体检）。"""
    if isinstance(recipe, str):
        if recipe.startswith("#"):
            return
        yield _normalize_id(recipe)
        return
    if isinstance(recipe, list):
        for item in recipe:
            yield from collect_ingredient_ids(item)
        return
    if isinstance(recipe, dict):
        for key, value in recipe.items():
            if key in ("item", "id") and isinstance(value, str):
                yield _normalize_id(value)
            elif key == "tag":
                continue
            else:
                yield from collect_ingredient_ids(value)
