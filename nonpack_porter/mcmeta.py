"""pack.mcmeta 降级：把 1.20.2+ / 1.21.x 的 pack.mcmeta 改写成 1.20.1 能认的形式。

1.20.1 只认：

    {"pack": {"pack_format": 15, "description": "..."}}

它不认识 `supported_formats` / `min_format` / `max_format`，也没有 `overlays` 机制
（overlay 目录在 1.20.1 下永远不会被读取，等于死文件）。
1.20.1 的数据包 / 资源包 pack_format 都是 15（注意 1.21.6 之后拆成 data/major/minor）。
"""

from __future__ import annotations

import json
from typing import Any, Dict

TARGET_PACK_FORMAT = 15
TARGET_VERSION_LABEL = "1.20.1"

# 1.20.1 完全忽略、留着只会误导读者的键
_DROP_PACK_KEYS = (
    "supported_formats",
    "min_format",
    "max_format",
    "max_supported_formats",
    "min_supported_formats",
    "format",
)

# 这些顶层区块是模组自己读的元数据，必须原样保留
_KEEP_TOP_LEVEL = (
    "animationframework",
    "filter",
)


def downgrade_mcmeta(
    meta: Dict[str, Any],
    *,
    description_suffix: str = " (1.20.1 port)",
    extra_top_level: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """把一个任意版本读来的 pack.mcmeta 字典改写成 1.20.1 形式。

    保留所有未知顶层区块（模组元数据），只重写 `pack` 段并丢掉 overlay 声明。
    """
    if not isinstance(meta, dict):
        raise TypeError("pack.mcmeta 必须是 JSON 对象")

    pack = meta.get("pack")
    if not isinstance(pack, dict):
        pack = {}

    description = pack.get("description", "")
    if not isinstance(description, str):
        # 1.21.6+ 起 description 可以是 JSON 文本组件对象，这里拍平成字符串
        description = json.dumps(description, ensure_ascii=False)
    if description_suffix and not description.endswith(description_suffix):
        description = description + description_suffix

    new_pack: Dict[str, Any] = {"pack_format": TARGET_PACK_FORMAT}
    if description:
        new_pack["description"] = description

    result: Dict[str, Any] = {"pack": new_pack}

    # overlays 在 1.20.1 是无效机制，只丢弃；其余顶层区块原样保留
    for key, value in meta.items():
        if key in ("pack", "overlays"):
            continue
        result[key] = value

    if extra_top_level:
        for key, value in extra_top_level.items():
            result[key] = value

    return result


def mcmeta_overlay_dirs(meta: Dict[str, Any]) -> list[str]:
    """取出 pack.mcmeta 里声明过的 overlay 目录名（1.20.1 下这些目录应当整体剔除）。"""
    overlays = meta.get("overlays")
    if not isinstance(overlays, dict):
        return []
    entries = overlays.get("entries")
    if not isinstance(entries, list):
        return []
    dirs = []
    for entry in entries:
        if isinstance(entry, dict):
            name = entry.get("directory")
            if isinstance(name, str) and name:
                dirs.append(name.strip("/"))
    return dirs


def describe_format(meta: Dict[str, Any]) -> str:
    """人类可读的格式摘要，用于报告。"""
    pack = meta.get("pack") if isinstance(meta, dict) else None
    if not isinstance(pack, dict):
        return "<no pack block>"
    parts = []
    if "pack_format" in pack:
        parts.append(f"pack_format={pack['pack_format']}")
    for key in ("supported_formats", "min_format", "max_format"):
        if key in pack:
            parts.append(f"{key}={json.dumps(pack[key], ensure_ascii=False)}")
    return ", ".join(parts) or "<empty pack block>"
