from satisfactory.catalog import render_catalog, write_catalog
from satisfactory.models import Craft, CraftItem, Machine, Resource, Store


def build_store() -> Store:
    store = Store("unused")
    store.resources = [
        Resource("Raw Quartz"),
        Resource("Silica"),
        Resource("Limestone"),
        Resource("Concrete"),
    ]
    store.machines = [Machine("Constructor"), Machine("Assembler")]
    store.crafts = [
        Craft("Silica", "Constructor",
              [CraftItem("Raw Quartz", 22.5)], [CraftItem("Silica", 37.5)]),
        Craft("Concrete", "Assembler",
              [CraftItem("Silica", 15.0), CraftItem("Limestone", 60.0)],
              [CraftItem("Concrete", 50.0)]),
    ]
    return store


def test_catalog_lists_every_craft():
    html = render_catalog(build_store())
    assert "Silica" in html
    assert "Concrete" in html
    # machine names shown
    assert "Constructor" in html
    assert "Assembler" in html
    # rates rendered (trailing .0 trimmed via shared _num)
    assert "22.5/min" in html
    assert "60/min" in html
    assert "50/min" in html


def test_catalog_shows_inputs_and_outputs():
    html = render_catalog(build_store())
    # both inputs of Concrete appear
    assert "Silica" in html and "Limestone" in html
    # self-contained: no leftover placeholder, no external CDN needed
    assert "__CRAFTS__" not in html
    assert "<html" in html.lower()


def test_catalog_escapes_names():
    store = Store("unused")
    store.machines = [Machine("M&Co")]
    store.resources = [Resource("A<b>"), Resource("Out")]
    store.crafts = [
        Craft("Weird <one>", "M&Co",
              [CraftItem("A<b>", 1.0)], [CraftItem("Out", 2.0)]),
    ]
    html = render_catalog(store)
    assert "<one>" not in html  # raw angle brackets must be escaped
    assert "&lt;one&gt;" in html
    assert "M&amp;Co" in html


def test_empty_catalog():
    html = render_catalog(Store("unused"))
    assert "<html" in html.lower()
    assert "No crafts" in html


def test_write_catalog(tmp_path):
    out = tmp_path / "crafts.html"
    write_catalog(build_store(), out)
    assert out.exists()
    assert "Concrete" in out.read_text(encoding="utf-8")
