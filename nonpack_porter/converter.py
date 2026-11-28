"""转换器主体：读一个 zip（或目录），产出 1.20.1 兼容的 zip。

流程：
1. 读原始 `pack.mcmeta`，记录它的 format 声明，并取出 `overlays` 里声明的 overlay 目录名
2. 遍历全部条目：
   - overlay 目录整体跳过（1.20.1 没有 overlay 机制，这些文件永远不会被读到）
   - `data/<ns>/recipe/` → `data/<ns>/recipes/`，并做配方语法转换
   - 其余 `data/<ns>/<sing>/` → `data/<ns>/<plural>/`
   - 含实体条目的 JSON：剔除 1.20.1 不认识的实体
   - 其余文件逐字节复制（不做任何重新编码，保证二进制资源不损坏）
3. 写入新的 `pack.mcmeta`（pack_format 15 + 保留模组自己的顶层区块）
"""

from __future__ import annotations

import json
import os
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import paths, registry
from .advancements import convert_advancement
from .entities import filter_entity_entries
from .mcmeta import describe_format, downgrade_mcmeta, mcmeta_overlay_dirs
from .recipes import convert_recipe


@dataclass
class ConversionReport:
    """转换结果报告。"""

    source: str = ""
    output: str = ""
    source_format: str = ""
    entries_in: int = 0
    entries_out: int = 0
    overlay_dirs_skipped: List[str] = field(default_factory=list)
    overlay_files_skipped: int = 0
    renamed_dirs: Dict[str, int] = field(default_factory=dict)
    recipes_converted: int = 0
    recipes_dropped: List[str] = field(default_factory=list)
    recipes_with_unknown_items: Dict[str, List[str]] = field(default_factory=dict)
    advancements_converted: int = 0
    advancement_fixes: List[str] = field(default_factory=list)
    root_keys_stripped: Dict[str, int] = field(default_factory=dict)
    entities_dropped: Dict[str, int] = field(default_factory=dict)
    item_substitutions: Dict[str, str] = field(default_factory=dict)
    json_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def merge_entities(self, names: List[str]) -> None:
        for name in names:
            self.entities_dropped[name] = self.entities_dropped.get(name, 0) + 1

    def add_rename(self, old: str, new: str) -> None:
        if old == new:
            return
        key = f"{old} -> {new}"
        self.renamed_dirs[key] = self.renamed_dirs.get(key, 0) + 1

    def text(self) -> str:
        lines = []
        lines.append(f"source: {self.source}")
        lines.append(f"output: {self.output}")
        lines.append(f"pack.mcmeta: {self.source_format}  =>  pack_format=15 (1.20.1)")
        lines.append(f"entries: {self.entries_in} in, {self.entries_out} out")
        if self.overlay_dirs_skipped:
            lines.append(
                "overlay dirs skipped: "
                + ", ".join(self.overlay_dirs_skipped)
                + f" ({self.overlay_files_skipped} files)"
            )
        if self.renamed_dirs:
            lines.append("directory renames:")
            for key, count in sorted(self.renamed_dirs.items()):
                lines.append(f"  {key}  ({count})")
        lines.append(f"recipes converted: {self.recipes_converted}")
        if self.recipes_dropped:
            lines.append(f"recipes dropped: {len(self.recipes_dropped)}")
            for name in self.recipes_dropped:
                lines.append(f"  - {name}")
        if self.recipes_with_unknown_items:
            lines.append("recipes referencing 1.20.1-missing items (kept, may fail to load):")
            for name, items in sorted(self.recipes_with_unknown_items.items()):
                lines.append(f"  - {name}: {', '.join(items)}")
        if self.advancements_converted:
            lines.append(
                f"advancements fixed: {self.advancements_converted} file(s), "
                f"{len(self.advancement_fixes)} field(s)"
            )
        if self.entities_dropped:
            lines.append("entity entries dropped (not in 1.20.1):")
            for name, count in sorted(self.entities_dropped.items()):
                lines.append(f"  - {name}  x{count}")
        if self.item_substitutions:
            lines.append("item substitutions:")
            for old, new in sorted(self.item_substitutions.items()):
                lines.append(f"  {old} -> {new}")
        if self.json_errors:
            lines.append(f"json parse errors: {len(self.json_errors)}")
            for item in self.json_errors:
                lines.append(f"  - {item}")
        if self.warnings:
            lines.append("warnings:")
            for item in self.warnings:
                lines.append(f"  - {item}")
        return "\n".join(lines)


def _load_json(raw: bytes) -> Any:
    return json.loads(raw.decode("utf-8-sig"))


def _dump_json(value: Any) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _iter_source(source: Path) -> Tuple[List[Tuple[str, bytes]], bool]:
    """把 zip 或目录读成 (相对路径, 字节) 列表。"""
    items: List[Tuple[str, bytes]] = []
    if source.is_dir():
        for root, _dirs, files in os.walk(source):
            for name in files:
                full = Path(root) / name
                rel = full.relative_to(source).as_posix()
                items.append((rel, full.read_bytes()))
        return items, True

    with zipfile.ZipFile(source) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            items.append((info.filename, zf.read(info)))
    return items, False


def convert_pack(
    source: str | os.PathLike[str],
    dest: str | os.PathLike[str],
    *,
    map_name: Optional[str] = None,
    item_substitutions: Optional[Dict[str, str]] = None,
    extra_drop_entities: Optional[List[str]] = None,
    drop_broken_recipes: bool = False,
    description_suffix: str = " (1.20.1 port)",
) -> ConversionReport:
    """把 `source`（zip 或目录）转换成 1.20.1 兼容包，写到 `dest`。"""
    source_path = Path(source)
    dest_path = Path(dest)
    if not source_path.exists():
        raise FileNotFoundError(f"input not found: {source_path}")

    report = ConversionReport(source=str(source_path), output=str(dest_path))
    subs = dict(item_substitutions or {})
    report.item_substitutions = dict(subs)
    drop_entities = list(extra_drop_entities or [])

    items, _is_dir = _iter_source(source_path)
    report.entries_in = len(items)

    raw_meta: Dict[str, Any] = {}
    for name, data in items:
        if name == "pack.mcmeta":
            try:
                raw_meta = _load_json(data)
            except Exception as exc:  # noqa: BLE001
                report.json_errors.append(f"pack.mcmeta: {exc}")
            break

    report.source_format = describe_format(raw_meta)
    overlay_dirs = mcmeta_overlay_dirs(raw_meta)
    report.overlay_dirs_skipped = list(overlay_dirs)
    overlay_prefixes = tuple(d.strip("/") + "/" for d in overlay_dirs)

    new_entries: List[Tuple[str, bytes]] = []

    for name, data in items:
        if name == "pack.mcmeta":
            continue
        if overlay_prefixes and name.startswith(overlay_prefixes):
            report.overlay_files_skipped += 1
            continue

        new_name = paths.rewrite_data_path(name)
        report.add_rename(
            "/".join(name.split("/")[:-1]), "/".join(new_name.split("/")[:-1])
        )

        if paths.is_recipe_path(new_name):
            try:
                recipe = _load_json(data)
            except Exception as exc:  # noqa: BLE001
                report.json_errors.append(f"{name}: {exc}")
                continue
            conversion = convert_recipe(
                recipe,
                item_substitutions=subs,
                drop_unknown=drop_broken_recipes,
            )
            if conversion.data is None:
                report.recipes_dropped.append(name)
                continue
            if conversion.unknown_items:
                report.recipes_with_unknown_items[name] = conversion.unknown_items
            report.recipes_converted += 1
            new_entries.append((new_name, _dump_json(conversion.data)))
            continue

        # 进度：把 1.21 允许的裸字符串 `items` 包成数组，否则整条进度会被作废
        if paths.is_advancement_path(new_name):
            try:
                document = _load_json(data)
            except Exception as exc:  # noqa: BLE001
                report.json_errors.append(f"{name}: {exc}")
                new_entries.append((new_name, data))
                continue
            converted, fixes = convert_advancement(document, item_substitutions=subs)
            if fixes:
                report.advancements_converted += 1
                for fix in fixes:
                    report.advancement_fixes.append(f"{name}: {fix}")
                new_entries.append((new_name, _dump_json(converted)))
            else:
                new_entries.append((new_name, data))
            continue

        # 含实体条目的 JSON：按内置 1.20.1 实体表过滤
        if new_name.endswith(".json") and new_name.startswith("data/"):
            try:
                document = _load_json(data)
            except Exception:
                # 不是合法 JSON（或本来就是二进制）→ 原样复制
                new_entries.append((new_name, data))
                continue
            filtered, dropped, substituted = filter_entity_entries(
                document, extra_drop=drop_entities, item_substitutions=subs
            )
            if dropped:
                report.merge_entities(dropped)
                report.warnings.append(
                    f"{name}: dropped {len(dropped)} entry reference(s) to 1.20.1-missing entities"
                )
                for item in substituted:
                    report.warnings.append(f"{name}: substituted item {item}")
                new_entries.append((new_name, _dump_json(filtered)))
                continue
            new_entries.append((new_name, data))
            continue

        new_entries.append((new_name, data))

    # 新 pack.mcmeta
    new_meta = downgrade_mcmeta(raw_meta, description_suffix=description_suffix)
    if map_name:
        af = new_meta.get("animationframework")
        if isinstance(af, dict):
            af.setdefault("name", map_name)
        else:
            new_meta["animationframework"] = {"name": map_name}

    new_entries.append(("pack.mcmeta", _dump_json(new_meta)))
    report.entries_out = len(new_entries)

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for name, data in new_entries:
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)

    return report
