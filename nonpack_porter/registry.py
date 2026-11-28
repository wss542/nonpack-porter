"""1.20.1 注册表快照：用来判断某个 `minecraft:` 物品/方块/实体在 1.20.1 里是否存在。

数据来自 1.20.1 官方 merged jar 的 `net.minecraft.item.Items` /
`net.minecraft.block.Blocks` / `net.minecraft.entity.EntityType` 的静态字段列表，
已固化成 `data/registry-1.20.1.json`，运行时不需要 Java。

只用它做「这个 minecraft:xxx 认不认得」的判断；模组命名空间（`needsofnature:` 等）
一律视为已知（因为模组自己注册，转换器无从得知）。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, Set

_HERE = Path(__file__).resolve().parent
# 安装后数据在包内（nonpack_porter/data/），源码树里也可能只有仓库根的 data/
_CANDIDATES = (
    _HERE / "data" / "registry-1.20.1.json",
    _HERE.parent / "data" / "registry-1.20.1.json",
)


def _data_file() -> Path:
    for path in _CANDIDATES:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "找不到 registry-1.20.1.json，搜索过: " + ", ".join(str(p) for p in _CANDIDATES)
    )

_CACHE: Dict[str, Set[str]] | None = None


def _load() -> Dict[str, Set[str]]:
    global _CACHE
    if _CACHE is None:
        with _data_file().open("r", encoding="utf-8") as f:
            raw = json.load(f)
        _CACHE = {key: set(values) for key, values in raw.items()}
    return _CACHE


def known(kind: str, identifier: str) -> bool:
    """判断 `namespace:path` 是否在 1.20.1 中存在。

    - 非 `minecraft` 命名空间：一律 True（模组物品无从校验）
    - `minecraft` 命名空间：查内置快照
    """
    if not isinstance(identifier, str) or not identifier:
        return True
    namespace, _, path = identifier.partition(":")
    if not path:
        namespace, path = "minecraft", namespace
    if namespace != "minecraft":
        return True
    table = _load().get(kind)
    if table is None:
        return True
    return path in table


def missing(kind: str, identifiers: Iterable[str]) -> Set[str]:
    return {i for i in identifiers if not known(kind, i)}
