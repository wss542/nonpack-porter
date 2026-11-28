"""数据包/资源包目录名在 1.20.1 → 1.21 之间从复数改成了单数。

1.20.1（pack_format 15）用的是复数：`recipes/`、`advancements/`、`loot_tables/`、
`predicates/`、`functions/`、`item_modifiers/`、`structures/`、`tags/blocks/` …
1.21（pack_format 48+）把它们统一改成了单数：`recipe/`、`advancement/` …

这个模块负责把单数还原成复数。未列出的目录一律不动（例如 `worldgen/`、
`damage_type/`、`trim_pattern/`、`chat_type/`、`dimension_type/` 在两个版本里同名）。
"""

from __future__ import annotations

# data/<namespace>/<dir>/... —— 1.20.1 的正确目录名
DATA_DIR_ALIASES = {
    "advancement": "advancements",
    "recipe": "recipes",
    "loot_table": "loot_tables",
    "predicate": "predicates",
    "item_modifier": "item_modifiers",
    "function": "functions",
    "structure": "structures",
    "worldgen": "worldgen",
    "damage_type": "damage_type",
    "dimension": "dimension",
    "dimension_type": "dimension_type",
    "chat_type": "chat_type",
    "trim_pattern": "trim_pattern",
    "trim_material": "trim_material",
}

# data/<namespace>/tags/<kind>/... —— 1.20.1 的正确子目录名
TAG_DIR_ALIASES = {
    "block": "blocks",
    "item": "items",
    "entity_type": "entity_types",
    "fluid": "fluids",
    "game_event": "game_events",
    "function": "functions",
    "banner_pattern": "banner_pattern",
    "cat_variant": "cat_variant",
    "painting_variant": "painting_variant",
    "point_of_interest_type": "point_of_interest_type",
    "instrument": "instrument",
    "worldgen": "worldgen",
    "damage_type": "damage_type",
}


def rewrite_data_path(path: str) -> str:
    """把条目路径里的 1.21 单数目录改成 1.20.1 复数目录。

    只认 `data/<ns>/...` 与 `assets/<ns>/...` 两种前缀；其余原样返回。
    """
    parts = path.split("/")
    if len(parts) < 4 or parts[0] not in ("data", "assets"):
        return path
    if parts[0] != "data":
        return path

    # data/<ns>/<dir>/...
    head = parts[:2]
    rest = parts[2:]

    if rest and rest[0] == "tags" and len(rest) >= 3:
        kind = rest[1]
        mapped = TAG_DIR_ALIASES.get(kind, kind)
        return "/".join(head + ["tags", mapped] + rest[2:])

    if rest:
        mapped = DATA_DIR_ALIASES.get(rest[0], rest[0])
        return "/".join(head + [mapped] + rest[1:])

    return path


def is_recipe_path(path: str) -> bool:
    parts = path.split("/")
    return (
        len(parts) >= 4
        and parts[0] == "data"
        and parts[2] in ("recipe", "recipes")
        and path.endswith(".json")
    )


def is_advancement_path(path: str) -> bool:
    parts = path.split("/")
    return (
        len(parts) >= 4
        and parts[0] == "data"
        and parts[2] in ("advancement", "advancements")
        and path.endswith(".json")
    )


def is_loot_table_path(path: str) -> bool:
    parts = path.split("/")
    return (
        len(parts) >= 4
        and parts[0] == "data"
        and parts[2] in ("loot_table", "loot_tables")
        and path.endswith(".json")
    )
