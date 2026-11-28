"""nonpack-porter 命令行入口。

    python -m nonpack_porter <输入.zip|目录> <输出.zip>
    nonpack-porter <输入.zip> <输出.zip> --dry-run

见 README.md 了解全部选项。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .converter import convert_pack
from .mcmeta import describe_format, mcmeta_overlay_dirs
from . import paths, registry
from .recipes import convert_recipe


def _load_subs(pairs: list[str]) -> dict[str, str]:
    subs: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"--substitute 需要 old=new 形式，收到: {pair}")
        old, new = pair.split("=", 1)
        subs[old.strip()] = new.strip()
    return subs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nonpack-porter",
        description="把 Minecraft 1.21+ 的数据包/资源包降级成 1.20.1 可用形式。",
        epilog="示例: nonpack-porter MyPack-1.21.zip MyPack-1.20.1.zip",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", help="输入 zip 或解包目录")
    parser.add_argument("dest", nargs="?", help="输出 zip 路径（--dry-run 时可省略）")
    parser.add_argument(
        "--substitute",
        action="append",
        default=[],
        metavar="OLD=NEW",
        help="物品替换，可重复，例如 minecraft:copper_nugget=minecraft:iron_nugget",
    )
    parser.add_argument(
        "--drop-entity",
        action="append",
        default=[],
        metavar="ID",
        help="额外强制剔除的实体 id（除了内置 1.20.1 表自动识别的）",
    )
    parser.add_argument(
        "--drop-broken-recipes",
        action="store_true",
        help="引用 1.20.1 不存在物品的配方直接丢弃（默认保留并告警）",
    )
    parser.add_argument(
        "--map-name",
        default=None,
        help="覆盖 animationframework.name（模组自定义元数据）",
    )
    parser.add_argument(
        "--description-suffix",
        default=" (1.20.1 port)",
        help="追加到 pack 描述后的后缀（默认 ' (1.20.1 port)'）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只分析、不写文件",
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="以 JSON 输出报告（便于脚本消费）",
    )
    parser.add_argument("--version", action="version", version=f"nonpack-porter {__version__}")
    return parser


def inspect(source: Path) -> dict:
    """只读分析：条目统计 + 需要改的目录名 + 会丢的配方。"""
    import zipfile

    info: dict = {"source": str(source), "entries": 0, "dirs": {}, "overlays": []}
    if source.is_dir():
        files = []
        for root, _dirs, names in __import__("os").walk(source):
            for name in names:
                files.append(
                    (Path(root) / name).relative_to(source).as_posix()
                )
        entries = [(name, b"") for name in files]
    else:
        with zipfile.ZipFile(source) as zf:
            entries = [(i.filename, b"") for i in zf.infolist() if not i.is_dir()]

    info["entries"] = len(entries)
    for name, _ in entries:
        new = paths.rewrite_data_path(name)
        if new != name:
            key = "/".join(name.split("/")[:-1]) + " -> " + "/".join(new.split("/")[:-1])
            info["dirs"][key] = info["dirs"].get(key, 0) + 1

    if not source.is_dir():
        with zipfile.ZipFile(source) as zf:
            if "pack.mcmeta" in zf.namelist():
                meta = json.loads(zf.read("pack.mcmeta").decode("utf-8-sig"))
                info["mcmeta"] = describe_format(meta)
                info["overlays"] = mcmeta_overlay_dirs(meta)
    return info


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    source = Path(args.source)
    if not source.exists():
        print(f"错误: 找不到 {source}", file=sys.stderr)
        return 2

    if args.dry_run:
        data = inspect(source)
        if args.as_json:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            print(f"source: {data['source']}")
            print(f"entries: {data['entries']}")
            if data.get("mcmeta"):
                print(f"pack.mcmeta: {data['mcmeta']}")
            if data["overlays"]:
                print("overlay dirs: " + ", ".join(data["overlays"]))
            if data["dirs"]:
                print("directory renames needed:")
                for key, count in sorted(data["dirs"].items()):
                    print(f"  {key}  ({count})")
            else:
                print("directory renames needed: none")
        return 0

    if not args.dest:
        print("错误: 需要输出路径（或用 --dry-run）", file=sys.stderr)
        return 2

    report = convert_pack(
        source,
        args.dest,
        map_name=args.map_name,
        item_substitutions=_load_subs(args.substitute),
        extra_drop_entities=args.drop_entity,
        drop_broken_recipes=args.drop_broken_recipes,
        description_suffix=args.description_suffix,
    )

    if args.as_json:
        print(
            json.dumps(
                {
                    "source": report.source,
                    "output": report.output,
                    "source_format": report.source_format,
                    "entries_in": report.entries_in,
                    "entries_out": report.entries_out,
                    "overlay_dirs_skipped": report.overlay_dirs_skipped,
                    "overlay_files_skipped": report.overlay_files_skipped,
                    "renamed_dirs": report.renamed_dirs,
                    "recipes_converted": report.recipes_converted,
                    "recipes_dropped": report.recipes_dropped,
                    "recipes_with_unknown_items": report.recipes_with_unknown_items,
                    "entities_dropped": report.entities_dropped,
                    "item_substitutions": report.item_substitutions,
                    "json_errors": report.json_errors,
                    "warnings": report.warnings,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(report.text())
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
