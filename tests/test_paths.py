"""路径改名测试。"""

from __future__ import annotations

import pytest

from nonpack_porter.paths import rewrite_data_path


@pytest.mark.parametrize(
    "src,expected",
    [
        ("data/example/recipe/foo.json", "data/example/recipes/foo.json"),
        ("data/example/advancement/recipes/misc/bar.json", "data/example/advancements/recipes/misc/bar.json"),
        ("data/example/loot_table/blocks/baz.json", "data/example/loot_tables/blocks/baz.json"),
        ("data/example/predicate/x.json", "data/example/predicates/x.json"),
        ("data/example/item_modifier/y.json", "data/example/item_modifiers/y.json"),
        ("data/example/function/z.mcfunction", "data/example/functions/z.mcfunction"),
        ("data/example/structure/s.nbt", "data/example/structures/s.nbt"),
        # tags 子目录也要复数化
        ("data/trinkets/tags/item/legs/a.json", "data/trinkets/tags/items/legs/a.json"),
        ("data/minecraft/tags/block/mineable/pickaxe.json", "data/minecraft/tags/blocks/mineable/pickaxe.json"),
        # 已经是复数的不要动
        ("data/example/recipes/foo.json", "data/example/recipes/foo.json"),
        ("data/example/advancements/x.json", "data/example/advancements/x.json"),
        # 同名保留
        ("data/example/worldgen/biome/b.json", "data/example/worldgen/biome/b.json"),
        ("data/example/damage_type/d.json", "data/example/damage_type/d.json"),
        ("data/example/trim_pattern/t.json", "data/example/trim_pattern/t.json"),
        # 非 data/ 前缀完全不碰
        ("assets/example/recipe/foo.json", "assets/example/recipe/foo.json"),
        ("assets/example/geckolib/models/m.geo.json", "assets/example/geckolib/models/m.geo.json"),
        ("pack.mcmeta", "pack.mcmeta"),
        ("pack.png", "pack.png"),
        # 只有一级，不该被当成目录改名
        ("data/recipe", "data/recipe"),
    ],
)
def test_rewrite_data_path(src: str, expected: str) -> None:
    assert rewrite_data_path(src) == expected
