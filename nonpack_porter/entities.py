"""通用 JSON 数据修复：把引用 1.20.1 不存在实体的条目剔掉。

1.21 的内容包经常用「一个 JSON 里放一个 entries 数组」的形式声明各类实体档案
（出生实体、性别概率、液体产出……）。1.20.1 缺 1.21 新加入的实体（breeze /
armadillo / bogged / parched 之类），这些条目会让整个文件解析失败，必须逐条剔除，
而不是整包丢弃。

这里不假设任何具体模组的字段名，只按「值看起来是一个实体 id，且该值在 1.20.1
实体注册表里不存在」来判断；判断依据来自内置的 1.20.1 注册表快照。
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Tuple

from . import registry

# 常见的「这里是实体 id」字段名
ENTITY_FIELD_NAMES = (
    "entity",
    "entity_type",
    "entityType",
    "birth_entity",
    "birthEntity",
    "offspring_entity",
    "target_entity",
    "mob",
)

# 常见的「这里是物品 id」字段名（做 1.21→1.20.1 的物品替换）
ITEM_FIELD_NAMES = (
    "item",
    "id",
    "result",
    "output",
    "input",
)


def looks_like_id(value: Any) -> bool:
    return (
        isinstance(value, str)
        and ":" in value
        and not value.startswith("#")
        and "/" not in value
        and " " not in value
    )


def entry_entity_refs(entry: Dict[str, Any]) -> List[str]:
    refs = []
    for key in ENTITY_FIELD_NAMES:
        value = entry.get(key)
        if looks_like_id(value):
            refs.append(value)
    return refs


def filter_entity_entries(
    document: Any,
    *,
    extra_drop: List[str] | None = None,
    item_substitutions: Dict[str, str] | None = None,
) -> Tuple[Any, List[str], List[str]]:
    """过滤一个 JSON 文档里引用 1.20.1 不存在实体的条目。

    返回 `(新文档, 被剔除的实体 id 列表, 被替换的物品列表)`。
    """
    dropped: List[str] = []
    substituted: List[str] = []
    drop_set = set(extra_drop or ())
    subs = item_substitutions or {}

    def bad_entity(eid: str) -> bool:
        return eid in drop_set or not registry.known("entity_types", eid)

    def walk(node: Any) -> Any:
        if isinstance(node, list):
            out = []
            for item in node:
                if isinstance(item, dict):
                    refs = entry_entity_refs(item)
                    bad = [r for r in refs if bad_entity(r)]
                    if bad:
                        dropped.extend(bad)
                        continue
                out.append(walk(item))
            return out

        if not isinstance(node, dict):
            return node

        # 顶层单个对象也可能就是一条实体档案
        refs = entry_entity_refs(node)
        if refs:
            bad = [r for r in refs if bad_entity(r)]
            if bad:
                dropped.extend(bad)
                return None

        out: Dict[str, Any] = {}
        for key, value in node.items():
            if key in ITEM_FIELD_NAMES and isinstance(value, str) and value in subs:
                substituted.append(f"{value} -> {subs[value]}")
                out[key] = subs[value]
            else:
                out[key] = walk(value)
        return out

    result = walk(copy.deepcopy(document))
    return result, sorted(set(dropped)), sorted(set(substituted))
