"""配方转换测试。"""

from __future__ import annotations

from nonpack_porter.recipes import convert_ingredient, convert_recipe


def test_ingredient_string_becomes_object():
    assert convert_ingredient("minecraft:stone") == {"item": "minecraft:stone"}
    assert convert_ingredient("stone") == {"item": "minecraft:stone"}


def test_tag_ingredient():
    assert convert_ingredient("#minecraft:logs") == {"tag": "minecraft:logs"}
    assert convert_ingredient("#logs") == {"tag": "minecraft:logs"}


def test_ingredient_list_and_object_passthrough():
    assert convert_ingredient(["minecraft:stone", "minecraft:dirt"]) == [
        {"item": "minecraft:stone"},
        {"item": "minecraft:dirt"},
    ]
    assert convert_ingredient({"item": "minecraft:stone"}) == {"item": "minecraft:stone"}


def test_item_substitution_applies():
    subs = {"minecraft:copper_nugget": "minecraft:iron_nugget"}
    assert convert_ingredient("minecraft:copper_nugget", item_substitutions=subs) == {
        "item": "minecraft:iron_nugget"
    }


def test_shaped_recipe():
    recipe = {
        "type": "minecraft:crafting_shaped",
        "pattern": [" S ", "SDS"],
        "key": {"S": "minecraft:slime_ball", "D": "minecraft:white_dye"},
        "result": {"id": "example:thing", "count": 6},
    }
    out = convert_recipe(recipe)
    assert out.data is not None
    assert out.data["key"]["S"] == {"item": "minecraft:slime_ball"}
    assert out.data["result"] == {"item": "example:thing", "count": 6}


def test_shapeless_with_custom_root_condition():
    recipe = {
        "example:requires_accessories": True,
        "type": "minecraft:crafting_shapeless",
        "ingredients": ["minecraft:clay_ball", "minecraft:magenta_dye"],
        "result": {"id": "example:diaphragm", "count": 3},
    }
    out = convert_recipe(recipe)
    assert out.data is not None
    assert "example:requires_accessories" not in out.data
    assert out.data["ingredients"] == [
        {"item": "minecraft:clay_ball"},
        {"item": "minecraft:magenta_dye"},
    ]
    assert out.data["result"]["item"] == "example:diaphragm"


def test_result_components_are_dropped():
    recipe = {
        "type": "minecraft:crafting_shaped",
        "pattern": ["S"],
        "key": {"S": "minecraft:slime_ball"},
        "result": {
            "id": "example:wrapper",
            "count": 6,
            "components": {"minecraft:dyed_color": 16383998},
        },
    }
    out = convert_recipe(recipe)
    assert out.data is not None
    assert "components" not in out.data["result"]
    assert any("dyed_color" in note for note in out.notes)


def test_mod_defined_recipe_type_is_kept():
    """模组自己注册的 recipe type 不能被丢弃。"""
    recipe = {
        "example:requires_accessories": True,
        "type": "example:crafting_wrapper_bottle",
        "category": "misc",
    }
    out = convert_recipe(recipe)
    assert out.data is not None
    assert out.data["type"] == "example:crafting_wrapper_bottle"
    assert "example:requires_accessories" not in out.data


def test_unknown_minecraft_type_is_dropped():
    recipe = {"type": "minecraft:definitely_not_a_recipe"}
    out = convert_recipe(recipe)
    assert out.data is None


def test_unknown_item_recorded_but_kept_by_default():
    recipe = {
        "type": "minecraft:crafting_shapeless",
        "ingredients": ["minecraft:copper_nugget"],
        "result": {"id": "example:x"},
    }
    out = convert_recipe(recipe)
    assert out.data is not None
    assert out.unknown_items == ["minecraft:copper_nugget"]


def test_unknown_item_dropped_when_requested():
    recipe = {
        "type": "minecraft:crafting_shapeless",
        "ingredients": ["minecraft:copper_nugget"],
        "result": {"id": "example:x"},
    }
    out = convert_recipe(recipe, drop_unknown=True)
    assert out.data is None
