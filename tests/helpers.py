"""测试用的小工具：在临时目录里造 zip。"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple


def make_pack(path: Path, entries: Iterable[Tuple[str, Any]]) -> Path:
    """把 (路径, 内容) 列表写成 zip；dict/list 会自动序列化成 JSON。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in entries:
            if isinstance(content, (dict, list)):
                data = json.dumps(content, ensure_ascii=False).encode("utf-8")
            elif isinstance(content, str):
                data = content.encode("utf-8")
            else:
                data = content
            zf.writestr(name, data)
    return path


def read_pack(path: Path) -> Dict[str, bytes]:
    with zipfile.ZipFile(path) as zf:
        return {name: zf.read(name) for name in zf.namelist()}


def read_json(pack: Dict[str, bytes], name: str) -> Any:
    return json.loads(pack[name].decode("utf-8"))
