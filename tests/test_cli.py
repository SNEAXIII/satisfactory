from pathlib import Path

from satisfactory.cli import run_build
from satisfactory.models import Craft, CraftItem, Machine, Resource, Store
from satisfactory.solver import Target


def first(_resource, crafts):
    return crafts[0]


def build_store() -> Store:
    store = Store("unused")
    store.resources = [Resource("Iron Ingot"), Resource("Iron Plate")]
    store.machines = [Machine("Constructor")]
    store.crafts = [
        Craft("Iron Plate", "Constructor",
              [CraftItem("Iron Ingot", 30.0)], [CraftItem("Iron Plate", 20.0)]),
    ]
    return store


def test_run_build_writes_html(tmp_path):
    out = tmp_path / "line.html"
    sol = run_build(build_store(), [Target("Iron Plate", 100.0)], out, first)
    assert out.exists()
    html = out.read_text(encoding="utf-8")
    assert "Iron Plate" in html
    assert any(n.id == "Iron Plate" for n in sol.nodes)
