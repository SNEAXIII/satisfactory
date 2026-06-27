import json

from satisfactory.render import render_html, solution_to_elements, write_html
from satisfactory.solver import SolEdge, SolNode, Solution


def sample() -> Solution:
    return Solution(
        nodes=[
            SolNode("Iron Plate", "Iron Plate", "Iron Plate", "Constructor",
                    20.0, 100.0, 1, 100.0),
            SolNode("raw:Iron Ingot", "Iron Ingot", None, None, 30.0, 0.0, 0, 0.0),
        ],
        edges=[SolEdge("raw:Iron Ingot", "Iron Plate", "Iron Ingot", 30.0)],
        warnings=[],
    )


def test_elements_structure():
    els = solution_to_elements(sample())
    node_ids = {n["data"]["id"] for n in els["nodes"]}
    assert node_ids == {"Iron Plate", "raw:Iron Ingot"}
    craft = next(n for n in els["nodes"] if n["data"]["id"] == "Iron Plate")
    assert craft["data"]["kind"] == "craft"
    assert "Constructor" in craft["data"]["detail"]
    assert "100%" in craft["data"]["detail"]
    raw = next(n for n in els["nodes"] if n["data"]["id"] == "raw:Iron Ingot")
    assert raw["data"]["kind"] == "raw"
    assert "raw" in raw["data"]["detail"]
    edge = els["edges"][0]
    assert edge["data"]["source"] == "raw:Iron Ingot"
    assert edge["data"]["target"] == "Iron Plate"
    assert "30/min" in edge["data"]["label"]


def test_render_html_injects_json():
    html = render_html(sample())
    assert "__ELEMENTS_JSON__" not in html
    assert "Iron Plate" in html
    assert "cytoscape" in html.lower()
    # The injected payload must be valid JSON embedded in the page.
    start = html.index("const ELEMENTS = ") + len("const ELEMENTS = ")
    end = html.index(";", start)
    json.loads(html[start:end])


def test_write_html(tmp_path):
    out = tmp_path / "line.html"
    write_html(sample(), out)
    assert out.exists()
    assert "Iron Plate" in out.read_text(encoding="utf-8")
