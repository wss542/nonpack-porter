"""advancement 降级：`items` 的形状与标签字段迁移。"""

from __future__ import annotations

from nonpack_porter.advancements import convert_advancement


def test_bare_string_items_becomes_array():
    doc = {
        "criteria": {
            "has_slime": {
                "trigger": "minecraft:inventory_changed",
                "conditions": {"items": [{"items": "minecraft:slime_ball"}]},
            }
        }
    }
    converted, fixes = convert_advancement(doc)
    assert converted["criteria"]["has_slime"]["conditions"]["items"] == [
        {"items": ["minecraft:slime_ball"]}
    ]
    assert fixes


def test_tag_string_becomes_tag_field():
    doc = {"conditions": {"items": [{"items": "#minecraft:buttons"}]}}
    converted, _fixes = convert_advancement(doc)
    assert converted["conditions"]["items"] == [{"tag": "minecraft:buttons"}]


def test_bare_tag_string_at_items():
    doc = {"conditions": {"items": "#minecraft:logs"}}
    converted, _fixes = convert_advancement(doc)
    assert converted["conditions"] == {"tag": "minecraft:logs"}


def test_item_substitution_applied():
    doc = {"conditions": {"items": [{"items": "minecraft:copper_nugget"}]}}
    converted, _fixes = convert_advancement(
        doc, item_substitutions={"minecraft:copper_nugget": "minecraft:iron_nugget"}
    )
    assert converted["conditions"]["items"] == [{"items": ["minecraft:iron_nugget"]}]


def test_namespaced_root_keys_dropped():
    doc = {"needsofnature:requires_accessories": True, "parent": "minecraft:recipes/root"}
    converted, fixes = convert_advancement(doc)
    assert "needsofnature:requires_accessories" not in converted
    assert converted["parent"] == "minecraft:recipes/root"
    assert any("root key" in fix for fix in fixes)


def test_valid_document_untouched():
    doc = {
        "parent": "minecraft:recipes/root",
        "criteria": {
            "has": {
                "trigger": "minecraft:inventory_changed",
                "conditions": {"items": [{"items": ["minecraft:stone"]}]},
            }
        },
        "rewards": {"recipes": ["minecraft:stone"]},
    }
    converted, fixes = convert_advancement(doc)
    assert converted == doc
    assert fixes == []


def test_non_dict_passthrough():
    assert convert_advancement([]) == ([], [])
