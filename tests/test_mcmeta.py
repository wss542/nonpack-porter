"""pack.mcmeta 降级测试。"""

from __future__ import annotations

from nonpack_porter.mcmeta import TARGET_PACK_FORMAT, downgrade_mcmeta, mcmeta_overlay_dirs


def test_downgrades_format_and_drops_overlays():
    meta = {
        "pack": {
            "pack_format": 64,
            "supported_formats": [34, 121],
            "min_format": 34,
            "max_format": 121,
            "description": "Some Pack",
        },
        "overlays": {
            "entries": [
                {"directory": "pre_1_21_6", "formats": [34, 55]},
                {"directory": "from_26_1", "formats": [84, 121]},
            ]
        },
    }
    out = downgrade_mcmeta(meta)
    assert out["pack"]["pack_format"] == TARGET_PACK_FORMAT
    assert out["pack"]["description"] == "Some Pack (1.20.1 port)"
    for key in ("supported_formats", "min_format", "max_format"):
        assert key not in out["pack"]
    assert "overlays" not in out


def test_keeps_mod_top_level_blocks():
    meta = {
        "pack": {"pack_format": 64, "description": "Pack"},
        "animationframework": {
            "id": "example:default_pack",
            "default_model_revision": 2,
            "name": "Example Pack",
        },
        "custommod": {"anything": [1, 2, 3]},
    }
    out = downgrade_mcmeta(meta)
    assert out["animationframework"]["id"] == "example:default_pack"
    assert out["animationframework"]["default_model_revision"] == 2
    assert out["custommod"] == {"anything": [1, 2, 3]}


def test_overlay_dirs_extracted():
    meta = {"overlays": {"entries": [{"directory": "a"}, {"formats": [1, 2]}, {"directory": "b"}]}}
    assert mcmeta_overlay_dirs(meta) == ["a", "b"]


def test_missing_pack_block_is_tolerated():
    out = downgrade_mcmeta({})
    assert out["pack"]["pack_format"] == TARGET_PACK_FORMAT
