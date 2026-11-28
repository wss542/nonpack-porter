#!/usr/bin/env python3
"""从 1.20.1 的 merged jar 重新生成 `nonpack_porter/data/registry-1.20.1.json`。

用法：

    python tools/extract_registry.py path/to/minecraft-merged.jar
    python tools/extract_registry.py path/to/jar --out nonpack_porter/data/registry-1.20.1.json

原理：用 `javap` 反汇编 `net.minecraft.item.Items` / `net.minecraft.block.Blocks` /
`net.minecraft.entity.EntityType`，把静态字段名（`STONE`、`OAK_LOG`…）取出来转小写，
就得到 1.20.1 注册表里的路径名。

需要 JDK 的 `javap` 在 PATH 里，或用 `--javap` 指定。

注意：merged jar 必须是 **Yarn 映射过**的那份（loom 的
`minecraftMaven/.../minecraft-merged-<ver>-<mappings>.jar`）；intermediary 版本的
字段名是 `field_xxxx`，抽出来没有意义。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CLASSES = {
    "items": "net.minecraft.item.Items",
    "blocks": "net.minecraft.block.Blocks",
    "entity_types": "net.minecraft.entity.EntityType",
}

# public static final net.minecraft.item.Item STONE;
_FIELD = re.compile(
    r"^\s*(?:public|protected|private)?\s*static\s+final\s+[\w.$<>\[\], ?]+\s+([A-Z][A-Z0-9_]*)\s*;"
)


def find_javap(explicit: str | None) -> str:
    if explicit:
        return explicit
    found = shutil.which("javap")
    if found:
        return found
    # 常见 Windows JDK 位置兜底
    for base in (
        Path(r"C:\Program Files\Microsoft"),
        Path(r"C:\Program Files\Java"),
        Path(r"C:\Program Files\Eclipse Adoptium"),
    ):
        if not base.is_dir():
            continue
        for child in base.iterdir():
            candidate = child / "bin" / "javap.exe"
            if candidate.is_file():
                return str(candidate)
    raise SystemExit("找不到 javap，请用 --javap 指定完整路径")


def dump_fields(javap: str, jar: Path, class_name: str) -> list[str]:
    result = subprocess.run(
        [javap, "-cp", str(jar), class_name],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise SystemExit(f"javap 失败 ({class_name}):\n{result.stderr or result.stdout}")
    names = []
    for line in result.stdout.splitlines():
        match = _FIELD.match(line)
        if match:
            names.append(match.group(1).lower())
    if not names:
        raise SystemExit(
            f"没有从 {class_name} 抽到任何字段，jar 可能不是 Yarn 映射版本（字段名会是 field_xxxx）"
        )
    return sorted(set(names))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("jar", type=Path, help="1.20.1 merged jar（Yarn 映射版）")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "nonpack_porter" / "data" / "registry-1.20.1.json",
    )
    parser.add_argument("--javap", default=None, help="javap 可执行文件路径")
    args = parser.parse_args(argv)

    if not args.jar.is_file():
        raise SystemExit(f"jar 不存在: {args.jar}")

    javap = find_javap(args.javap)
    data = {}
    for key, class_name in CLASSES.items():
        names = dump_fields(javap, args.jar, class_name)
        data[key] = names
        print(f"{key}: {len(names)} entries", file=sys.stderr)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
