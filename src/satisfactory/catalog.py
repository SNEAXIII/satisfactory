from __future__ import annotations

from html import escape
from pathlib import Path

from satisfactory.models import Craft, Store
from satisfactory.render import _num

_CSS = """
  html, body { margin: 0; background: #1c1f24; color: #e6e6e6;
    font-family: "Segoe UI", system-ui, sans-serif; }
  h1 { padding: 16px 20px; margin: 0; font-size: 18px; font-weight: 600;
    border-bottom: 1px solid #2b2f36; }
  .grid { display: grid; gap: 14px; padding: 20px;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); }
  .craft { background: #23272e; border: 1px solid #343a43; border-radius: 8px;
    overflow: hidden; }
  .craft .title { display: flex; justify-content: space-between; align-items: baseline;
    padding: 10px 12px; background: #2b2f36; }
  .craft .name { font-weight: 600; }
  .craft .machine { font-size: 12px; color: #9aa6b2; }
  .io { display: flex; align-items: center; gap: 10px; padding: 12px; }
  .col { flex: 1; display: flex; flex-direction: column; gap: 4px; min-width: 0; }
  .arrow { color: #f0a32b; font-size: 18px; flex: 0 0 auto; }
  .item { font-size: 13px; }
  .item .rate { color: #f0a32b; }
  .out .item .rate { color: #6fcf6f; }
  .empty { padding: 30px 20px; color: #9aa6b2; }
""".strip()


def _items_html(items, css_class: str) -> str:
    if not items:
        return '<div class="col"><span class="item">—</span></div>'
    rows = "".join(
        f'<div class="item">{escape(it.resource)} '
        f'<span class="rate">{_num(it.rate)}/min</span></div>'
        for it in items
    )
    return f'<div class="col {css_class}">{rows}</div>'


def _craft_card(craft: Craft) -> str:
    return (
        '<div class="craft">'
        '<div class="title">'
        f'<span class="name">{escape(craft.name)}</span>'
        f'<span class="machine">{escape(craft.machine)}</span>'
        "</div>"
        '<div class="io">'
        f"{_items_html(craft.inputs, 'in')}"
        '<span class="arrow">&#9654;</span>'
        f"{_items_html(craft.outputs, 'out')}"
        "</div>"
        "</div>"
    )


def render_catalog(store: Store) -> str:
    if store.crafts:
        body = (
            '<div class="grid">'
            + "".join(_craft_card(c) for c in store.crafts)
            + "</div>"
        )
    else:
        body = '<div class="empty">No crafts defined yet. Add one with: satisfactory add-craft</div>'
    count = len(store.crafts)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        "<title>Satisfactory Crafts</title>\n"
        f"<style>{_CSS}</style>\n"
        "</head>\n<body>\n"
        f"<h1>Available crafts ({count})</h1>\n"
        f"{body}\n"
        "</body>\n</html>\n"
    )


def write_catalog(store: Store, out_path: Path) -> None:
    Path(out_path).write_text(render_catalog(store), encoding="utf-8")
