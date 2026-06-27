from pathlib import Path

import pytest

from satisfactory.models import Craft, CraftItem, Machine, Resource, Store


def make_store(tmp_path: Path) -> Store:
    store = Store(tmp_path)
    store.resources = [Resource("Iron Plate"), Resource("Screw")]
    store.machines = [Machine("Assembler")]
    store.crafts = [
        Craft(
            "Reinforced Iron Plate",
            "Assembler",
            inputs=[CraftItem("Iron Plate", 90.0), CraftItem("Screw", 250.0)],
            outputs=[CraftItem("Reinforced Iron Plate", 15.0)],
        )
    ]
    return store


def test_output_rate():
    craft = Craft("X", "M", [], [CraftItem("A", 12.0), CraftItem("B", 3.0)])
    assert craft.output_rate("A") == 12.0
    assert craft.output_rate("B") == 3.0


def test_output_rate_missing_raises():
    craft = Craft("X", "M", [], [CraftItem("A", 12.0)])
    with pytest.raises(KeyError):
        craft.output_rate("B")


def test_save_then_load_roundtrip(tmp_path):
    store = make_store(tmp_path)
    store.save()
    loaded = Store.load(tmp_path)
    assert loaded.resource_names() == ["Iron Plate", "Screw"]
    assert loaded.machine_names() == ["Assembler"]
    assert loaded.craft_names() == ["Reinforced Iron Plate"]
    craft = loaded.crafts[0]
    assert craft.machine == "Assembler"
    assert craft.inputs[0].resource == "Iron Plate"
    assert craft.inputs[0].rate == 90.0
    assert craft.output_rate("Reinforced Iron Plate") == 15.0


def test_load_missing_files_is_empty(tmp_path):
    store = Store.load(tmp_path)
    assert store.resources == []
    assert store.machines == []
    assert store.crafts == []


def test_crafts_producing(tmp_path):
    store = make_store(tmp_path)
    producers = store.crafts_producing("Reinforced Iron Plate")
    assert [c.name for c in producers] == ["Reinforced Iron Plate"]
    assert store.crafts_producing("Iron Plate") == []
