"""进度（advancement）的 1.21 → 1.20.1 降级。

1.21 起 `ItemPredicate` 的 `items` 字段允许写成单个字符串（物品 id 或 `#tag`），
也可以把 `#tag` 直接放进 `items` 数组；1.20.1 的 `items` 只接受**物品 id 数组**，
标签必须走独立的 `tag` 字段。不改就会报：

- `Expected items to be a JsonArray, was "min...ld"`（裸字符串）
- `Non [a-z0-9_.-] character in namespace of location: #minecraft:buttons`（数组里的 `#tag`）

这里做三件事：
1. `items` 的裸字符串包成单元素数组
2. `items` 里的 `#tag` 改写成同级的 `tag` 字段
3. 应用到 1.20.1 已不存在的物品 id 时按 `item_substitutions` 改写
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple


def _looks_like_id(value: Any) -> bool:
    """看起来像物品 id 或标签 id（`minecraft:stone`、`#minecraft:logs`）。"""
    if not isinstance(value, str):
        return False
    raw = value[1:] if value.startswith("#") else value
    return ":" in raw and "/" not in raw and " " not in raw


def _apply_sub(value: str, substitutions: Dict[str, str]) -> str:
    if not substitutions:
        return value
    tag = value.startswith("#")
    ident = value[1:] if tag else value
    mapped = substitutions.get(ident)
    if mapped is None:
        return value
    return f"#{mapped}" if tag else mapped


def _convert_items(
    field: str,
    value: Any,
    substitutions: Dict[str, str],
    fixes: List[str],
) -> Optional[Dict[str, Any]]:
    """把 `items` 字段改写成 1.20.1 能接受的形状；无需改动时返回 None。"""
    if isinstance(value, str):
        if not _looks_like_id(value):
            return None
        if value.startswith("#"):
            tag = _apply_sub(value, substitutions)[1:]
            fixes.append(f"{field}: {value!r} -> tag {tag!r}")
            return {"tag": tag}
        ident = _apply_sub(value, substitutions)
        fixes.append(f"{field}: {value!r} -> [ {ident!r} ]")
        return {"items": [ident]}

    if isinstance(value, list) and value:
        tags = [v for v in value if isinstance(v, str) and v.startswith("#")]
        ids = [v for v in value if isinstance(v, str) and not v.startswith("#")]
        if tags and not ids:
            tag = _apply_sub(tags[0], substitutions)[1:]
            note = f"{field}: {tags!r} -> tag {tag!r}"
            if len(tags) > 1:
                note += " (1.20.1 只允许单个 tag，其余已丢弃)"
            fixes.append(note)
            return {"tag": tag}
        if tags and ids:
            fixes.append(f"{field}: 混合 tag/物品，已丢弃 tag {tags!r}")
            ids = [_apply_sub(v, substitutions) for v in ids]
            return {"items": ids}
        mapped = [_apply_sub(v, substitutions) if isinstance(v, str) else v for v in ids]
        if mapped != ids:
            fixes.append(f"{field}: substituted {ids!r} -> {mapped!r}")
            return {"items": mapped}
    return None


def _walk(
    node: Any,
    fixes: List[str],
    path: str,
    substitutions: Dict[str, str],
) -> Any:
    if isinstance(node, dict):
        result: Dict[str, Any] = {}
        for key, value in node.items():
            child_path = f"{path}.{key}" if path else key
            if key == "items":
                replacement = _convert_items(child_path, value, substitutions, fixes)
                if replacement is not None:
                    result.update(replacement)
                    continue
            result[key] = _walk(value, fixes, child_path, substitutions)
        return result
    if isinstance(node, list):
        return [
            _walk(item, fixes, f"{path}[{index}]", substitutions)
            for index, item in enumerate(node)
        ]
    return node


def convert_advancement(
    document: Any,
    *,
    item_substitutions: Optional[Dict[str, str]] = None,
) -> Tuple[Any, List[str]]:
    """返回 (转换后的文档, 修复说明列表)。文档不是 dict 时原样返回。"""
    if not isinstance(document, dict):
        return document, []
    fixes: List[str] = []
    converted = _walk(copy.deepcopy(document), fixes, "", dict(item_substitutions or {}))
    # 1.20.1 的进度解码器不认识带命名空间的自定义根键（模组加载条件等），直接删掉
    if isinstance(converted, dict):
        for key in list(converted.keys()):
            if isinstance(key, str) and ":" in key:
                converted.pop(key)
                fixes.append(f"dropped mod-defined root key {key!r}")
    return converted, fixes
