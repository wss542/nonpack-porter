"""端到端测试：造一个 1.21 风格的小包，跑完整转换。"""

from __future__ import annotations

from pathlib import Path

import pytest

from nonpack_porter.converter import convert_pack

from .helpers import make_pack, read_json, read_pack


@pytest.fixture()
def source_pack(tmp_path: Path) -> Path:
    return make_pack(
        tmp_path / "src" / "sample-1.21.zip",
        [
            (
                "pack.mcmeta",
                {
                    "pack": {
                        "pack_format": 64,
                        "supported_formats": [34, 121],
                        "description": "Sample Pack",
                    },
                    "overlays": {"entries": [{"directory": "pre_1_21_6", "formats": [34, 55]}]},
                    "animationframework": {
                        "id": "example:sample",
                        "default_model_revision": 2,
                        "name": "Sample",
                    },
                },
            ),
            ("pack.png", b"\x89PNG\r\n\x1a\nfake"),
            ("pre_1_21_6/assets/example/overlay.txt", "should be dropped"),
            (
                "data/example/recipe/thing.json",
                {
                    "type": "minecraft:crafting_shapeless",
                    "ingredients": ["minecraft:stone", "#minecraft:logs"],
                    "result": {"id": "example:thing", "count": 2},
                },
            ),
            (
                "data/example/recipe/custom.json",
                {"type": "example:special_crafting", "category": "misc"},
            ),
            (
                "data/example/advancement/recipes/misc/thing.json",
                {"display": {"title": "Thing"}},
            ),
            (
                "data/example/non_entity_profiles/entity_profiles.json",
                {
                    "mixed_liquid_color": 123,
                    "entries": [
                        {"entity": "minecraft:cow", "birth_entity": "minecraft:cow"},
                        {"entity": "minecraft:breeze", "birth_entity": "minecraft:breeze"},
                    ],
                },
            ),
            ("assets/example/geckolib/models/thing.geo.json", {"format_version": "1.12.0"}),
            ("assets/example/texture.png", b"\x89PNG\r\n\x1a\nbinary"),
        ],
    )


def test_end_to_end(source_pack: Path, tmp_path: Path) -> None:
    dest = tmp_path / "out" / "sample-1.20.1.zip"
    report = convert_pack(source_pack, dest, description_suffix=" (port)")

    assert dest.is_file()
    pack = read_pack(dest)

    # pack.mcmeta
    meta = read_json(pack, "pack.mcmeta")
    assert meta["pack"]["pack_format"] == 15
    assert meta["pack"]["description"] == "Sample Pack (port)"
    assert "overlays" not in meta
    assert meta["animationframework"]["id"] == "example:sample"

    # overlay 目录整体消失
    assert not any(name.startswith("pre_1_21_6/") for name in pack)

    # 目录改名
    assert "data/example/recipes/thing.json" in pack
    assert "data/example/advancements/recipes/misc/thing.json" in pack
    assert "data/example/recipe/thing.json" not in pack

    # 配方转换
    recipe = read_json(pack, "data/example/recipes/thing.json")
    assert recipe["ingredients"] == [{"item": "minecraft:stone"}, {"tag": "minecraft:logs"}]
    assert recipe["result"] == {"item": "example:thing", "count": 2}

    # 模组自定义 type 保留
    assert "data/example/recipes/custom.json" in pack
    assert read_json(pack, "data/example/recipes/custom.json")["type"] == "example:special_crafting"

    # 未知实体被剔除
    profiles = read_json(pack, "data/example/non_entity_profiles/entity_profiles.json")
    entities = [e["entity"] for e in profiles["entries"]]
    assert entities == ["minecraft:cow"]
    assert report.entities_dropped == {"minecraft:breeze": 1}

    # 二进制资源逐字节一致
    assert pack["assets/example/texture.png"] == b"\x89PNG\r\n\x1a\nbinary"
    assert pack["pack.png"] == b"\x89PNG\r\n\x1a\nfake"
    # assets 下的路径不动
    assert "assets/example/geckolib/models/thing.geo.json" in pack

    assert report.recipes_converted == 2
    assert report.overlay_files_skipped == 1


def test_directory_source(tmp_path: Path) -> None:
    src = tmp_path / "unpacked"
    (src / "data" / "example" / "recipe").mkdir(parents=True)
    (src / "pack.mcmeta").write_text(
        '{"pack":{"pack_format":64,"description":"Dir Pack"}}', encoding="utf-8"
    )
    (src / "data" / "example" / "recipe" / "r.json").write_text(
        '{"type":"minecraft:crafting_shapeless","ingredients":["minecraft:stone"],'
        '"result":{"id":"example:r"}}',
        encoding="utf-8",
    )

    dest = tmp_path / "out.zip"
    convert_pack(src, dest)
    pack = read_pack(dest)
    assert "data/example/recipes/r.json" in pack
    assert read_json(pack, "pack.mcmeta")["pack"]["pack_format"] == 15


def test_drop_broken_recipes(tmp_path: Path) -> None:
    src = make_pack(
        tmp_path / "bad.zip",
        [
            ("pack.mcmeta", {"pack": {"pack_format": 64, "description": "Bad"}}),
            (
                "data/example/recipe/broken.json",
                {
                    "type": "minecraft:crafting_shapeless",
                    "ingredients": ["minecraft:copper_nugget"],
                    "result": {"id": "example:x"},
                },
            ),
        ],
    )
    dest = tmp_path / "out.zip"
    report = convert_pack(src, dest, drop_broken_recipes=True)
    pack = read_pack(dest)
    assert "data/example/recipes/broken.json" not in pack
    assert report.recipes_dropped == ["data/example/recipe/broken.json"]
