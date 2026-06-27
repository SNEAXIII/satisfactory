from __future__ import annotations

import json
from pathlib import Path

from satisfactory.solver import SolNode, Solution

_TEMPLATE = Path(__file__).parent / "template.html"
_PLACEHOLDER = "__ELEMENTS_JSON__"


def _num(value: float) -> str:
    rounded = round(value, 2)
    if rounded == int(rounded):
        return str(int(rounded))
    return str(rounded)


def _detail(node: SolNode) -> str:
    if node.craft is None:
        return f"{_num(node.rate)}/min (raw)"
    return (
        f"{_num(node.rate)}/min · {_num(node.pct)}%\n"
        f"{node.machines}× {node.machine} @{_num(node.clock)}%"
    )


def solution_to_elements(sol: Solution) -> dict:
    nodes = []
    for n in sol.nodes:
        detail = _detail(n)
        nodes.append(
            {
                "data": {
                    "id": n.id,
                    "label": n.resource,
                    "kind": "raw" if n.craft is None else "craft",
                    "detail": detail,
                    # Full card text precomputed so the template can use a plain
                    # 'data(text)' mapper instead of a function mapper (which
                    # Cytoscape invokes with the element, not a getter).
                    "text": f"{n.resource}\n{detail}",
                }
            }
        )
    edges = [
        {
            "data": {
                "id": f"{e.src}->{e.dst}:{e.resource}",
                "source": e.src,
                "target": e.dst,
                "label": f"{_num(e.rate)}/min",
            }
        }
        for e in sol.edges
    ]
    return {"nodes": nodes, "edges": edges}


def render_html(sol: Solution, template_path: Path | None = None) -> str:
    template = (template_path or _TEMPLATE).read_text(encoding="utf-8")
    payload = json.dumps(solution_to_elements(sol), ensure_ascii=False)
    return template.replace(_PLACEHOLDER, payload)


def write_html(sol: Solution, out_path: Path) -> None:
    Path(out_path).write_text(render_html(sol), encoding="utf-8")
