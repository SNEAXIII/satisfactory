# Satisfactory Production Line Calculator — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python CLI + HTML tool that stores Satisfactory resources/machines/crafts and generates a flux-tendu production-line tree (Cytoscape.js) for one or more target products.

**Architecture:** A small package `satisfactory` with focused modules — `models` (dataclasses + JSON store), `fuzzy` (Levenshtein suggestions), `solver` (demand propagation → machines/clock), `render` (HTML generation), `cli` (cyclopts commands). Data persists as JSON in `data/`. The solver produces a DAG of nodes/edges that `render` injects into a self-contained HTML template.

**Tech Stack:** Python 3.12, uv (package manager), cyclopts (CLI), rapidfuzz (Levenshtein), pytest (tests), Cytoscape.js + dagre via CDN (rendering).

## Global Constraints

- Python: `>=3.12` (dev env has 3.12.7).
- Package manager: **uv** only. Run everything via `uv run ...`.
- Runtime deps: `cyclopts`, `rapidfuzz`. Dev deps: `pytest`.
- Overclock hard cap: **250%** per machine.
- No images/icons in HTML. Self-contained HTML, libs via CDN.
- Rates are floats, qty/min. JSON files live in `data/`.
- v1 = add + list + build only. No edit/delete. No power(MW)/conveyor logistics.
- Package layout: `src/satisfactory/`, tests in `tests/`.

---

### Task 1: Project scaffolding (uv + package + pytest)

**Files:**
- Create: `pyproject.toml`
- Create: `src/satisfactory/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/test_smoke.py`

**Interfaces:**
- Consumes: nothing.
- Produces: importable package `satisfactory` with `__version__: str`; `uv run pytest` working.

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[project]
name = "satisfactory"
version = "0.1.0"
description = "Satisfactory production line calculator"
requires-python = ">=3.12"
dependencies = [
    "cyclopts>=3.0",
    "rapidfuzz>=3.0",
]

[project.scripts]
satisfactory = "satisfactory.cli:app"

[dependency-groups]
dev = ["pytest>=8.0"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/satisfactory"]

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

- [ ] **Step 2: Create package init**

`src/satisfactory/__init__.py`:
```python
__version__ = "0.1.0"
```

`tests/__init__.py`: (empty file)

- [ ] **Step 3: Write the smoke test**

`tests/test_smoke.py`:
```python
import satisfactory


def test_version_present():
    assert satisfactory.__version__ == "0.1.0"
```

- [ ] **Step 4: Sync env and run the test**

Run: `uv sync` then `uv run pytest tests/test_smoke.py -v`
Expected: PASS (1 passed). `uv sync` resolves cyclopts, rapidfuzz, pytest.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml uv.lock src/satisfactory/__init__.py tests/__init__.py tests/test_smoke.py
git commit -m "feat: scaffold uv package with pytest"
```

---

### Task 2: Domain models + JSON store

**Files:**
- Create: `src/satisfactory/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `@dataclass Resource(name: str)`
  - `@dataclass Machine(name: str)`
  - `@dataclass CraftItem(resource: str, rate: float)`
  - `@dataclass Craft(name: str, machine: str, inputs: list[CraftItem], outputs: list[CraftItem])`
    - method `output_rate(resource: str) -> float` (base rate of that output; raises `KeyError` if absent)
  - `class Store(data_dir: Path)`:
    - `resources: list[Resource]`, `machines: list[Machine]`, `crafts: list[Craft]`
    - classmethod `load(data_dir: Path) -> Store` (missing files → empty lists)
    - `save() -> None` (writes the 3 JSON files, pretty-printed)
    - `resource_names() -> list[str]`, `machine_names() -> list[str]`, `craft_names() -> list[str]`
    - `crafts_producing(resource: str) -> list[Craft]` (crafts whose outputs include `resource`)

- [ ] **Step 1: Write failing tests**

`tests/test_models.py`:
```python
from pathlib import Path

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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'satisfactory.models'`.

- [ ] **Step 3: Implement `models.py`**

`src/satisfactory/models.py`:
```python
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Resource:
    name: str


@dataclass
class Machine:
    name: str


@dataclass
class CraftItem:
    resource: str
    rate: float


@dataclass
class Craft:
    name: str
    machine: str
    inputs: list[CraftItem] = field(default_factory=list)
    outputs: list[CraftItem] = field(default_factory=list)

    def output_rate(self, resource: str) -> float:
        for item in self.outputs:
            if item.resource == resource:
                return item.rate
        raise KeyError(f"{self.name} has no output {resource!r}")


def _items(raw: list[dict]) -> list[CraftItem]:
    return [CraftItem(d["resource"], float(d["rate"])) for d in raw]


def _dump_items(items: list[CraftItem]) -> list[dict]:
    return [{"resource": it.resource, "rate": it.rate} for it in items]


class Store:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.resources: list[Resource] = []
        self.machines: list[Machine] = []
        self.crafts: list[Craft] = []

    @classmethod
    def load(cls, data_dir: Path) -> Store:
        store = cls(data_dir)
        store.resources = [
            Resource(d["name"]) for d in _read_json(store._path("resources.json"))
        ]
        store.machines = [
            Machine(d["name"]) for d in _read_json(store._path("machines.json"))
        ]
        store.crafts = [
            Craft(
                d["name"],
                d["machine"],
                _items(d.get("inputs", [])),
                _items(d.get("outputs", [])),
            )
            for d in _read_json(store._path("crafts.json"))
        ]
        return store

    def save(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        _write_json(self._path("resources.json"), [{"name": r.name} for r in self.resources])
        _write_json(self._path("machines.json"), [{"name": m.name} for m in self.machines])
        _write_json(
            self._path("crafts.json"),
            [
                {
                    "name": c.name,
                    "machine": c.machine,
                    "inputs": _dump_items(c.inputs),
                    "outputs": _dump_items(c.outputs),
                }
                for c in self.crafts
            ],
        )

    def _path(self, name: str) -> Path:
        return self.data_dir / name

    def resource_names(self) -> list[str]:
        return [r.name for r in self.resources]

    def machine_names(self) -> list[str]:
        return [m.name for m in self.machines]

    def craft_names(self) -> list[str]:
        return [c.name for c in self.crafts]

    def crafts_producing(self, resource: str) -> list[Craft]:
        return [c for c in self.crafts if any(o.resource == resource for o in c.outputs)]


def _read_json(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: list[dict]) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_models.py -v`
Expected: PASS (5 passed).

- [ ] **Step 5: Commit**

```bash
git add src/satisfactory/models.py tests/test_models.py
git commit -m "feat: add domain models and JSON store"
```

---

### Task 3: Fuzzy matching (Levenshtein suggestions)

**Files:**
- Create: `src/satisfactory/fuzzy.py`
- Test: `tests/test_fuzzy.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `closest(name: str, candidates: list[str], limit: int = 3) -> list[str]`
    — candidate names ranked by Levenshtein similarity to `name`, best first, length ≤ `limit`. Empty list if `candidates` empty.
  - `exact(name: str, candidates: list[str]) -> bool` — True if `name` is in `candidates` (case-sensitive exact).

- [ ] **Step 1: Write failing tests**

`tests/test_fuzzy.py`:
```python
from satisfactory.fuzzy import closest, exact


def test_exact():
    assert exact("Assembler", ["Assembler", "Constructor"]) is True
    assert exact("assembler", ["Assembler"]) is False


def test_closest_ranks_by_similarity():
    candidates = ["Assembler", "Constructor", "Smelter", "Foundry"]
    result = closest("Assemblr", candidates, limit=2)
    assert result[0] == "Assembler"
    assert len(result) == 2


def test_closest_empty_candidates():
    assert closest("anything", []) == []
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_fuzzy.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'satisfactory.fuzzy'`.

- [ ] **Step 3: Implement `fuzzy.py`**

`src/satisfactory/fuzzy.py`:
```python
from __future__ import annotations

from rapidfuzz import fuzz, process


def exact(name: str, candidates: list[str]) -> bool:
    return name in candidates


def closest(name: str, candidates: list[str], limit: int = 3) -> list[str]:
    if not candidates:
        return []
    matches = process.extract(
        name, candidates, scorer=fuzz.ratio, limit=limit
    )
    return [m[0] for m in matches]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_fuzzy.py -v`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add src/satisfactory/fuzzy.py tests/test_fuzzy.py
git commit -m "feat: add rapidfuzz-based suggestions"
```

---

### Task 4: Solver — percent→machines conversion + demand propagation

**Files:**
- Create: `src/satisfactory/solver.py`
- Test: `tests/test_solver.py`

**Interfaces:**
- Consumes: `satisfactory.models` (`Store`, `Craft`).
- Produces:
  - `pct_to_machines_clock(pct: float) -> tuple[int, float]` — `machines = ceil(pct/250)` (min 1 when pct>0, 0 when pct<=0); `clock = pct/machines` (0.0 when machines==0).
  - `@dataclass Target(craft: str, pct: float = 100.0)`
  - `@dataclass SolNode(id: str, resource: str, craft: str | None, machine: str | None, rate: float, pct: float, machines: int, clock: float)`
  - `@dataclass SolEdge(src: str, dst: str, resource: str, rate: float)`
  - `@dataclass Solution(nodes: list[SolNode], edges: list[SolEdge], warnings: list[str])`
  - `solve(store: Store, targets: list[Target], chooser) -> Solution`
    where `chooser: Callable[[str, list[Craft]], Craft]` resolves which craft produces a resource when more than one exists. Default behavior is provided by the CLI; tests pass a stub.
    - Raw resources (no producing craft) become nodes with `id="raw:<resource>"`, `craft=None`, `machine=None`, `pct/machines/clock = 0`, `rate` = total required.
    - Shared crafts are produced once: demand for a resource is summed across all consumers before computing machines/clock.
    - Cycles are detected; the cycle edge is skipped and a warning is appended.

**Algorithm notes:** Demand is accumulated by recursion. For a target `(craft, pct)`, the craft's factor is `pct/100`; required output rate for each of its outputs is `base_rate * factor`. Each input contributes `input.rate * factor` of demand to its producing resource, recursed. Demand for the same resource from multiple branches sums into one map keyed by resource. After accumulation, one node per chosen craft is emitted with `factor = demand[primary_resource] / base_output(primary_resource)`, `pct = factor*100`. For a craft chosen to satisfy resource R, the primary resource is R.

- [ ] **Step 1: Write failing tests**

`tests/test_solver.py`:
```python
import math

import pytest

from satisfactory.models import Craft, CraftItem, Machine, Resource, Store
from satisfactory.solver import (
    Target,
    pct_to_machines_clock,
    solve,
)


def first(_resource, crafts):
    return crafts[0]


@pytest.mark.parametrize(
    "pct,machines,clock",
    [
        (100.0, 1, 100.0),
        (300.0, 2, 150.0),
        (500.0, 2, 250.0),
        (600.0, 3, 200.0),
        (0.0, 0, 0.0),
    ],
)
def test_pct_conversion(pct, machines, clock):
    m, c = pct_to_machines_clock(pct)
    assert m == machines
    assert math.isclose(c, clock)


def build_store() -> Store:
    store = Store("unused")
    store.resources = [Resource("Iron Ingot"), Resource("Iron Plate"), Resource("Screw")]
    store.machines = [Machine("Constructor")]
    # Iron Plate: 30 Iron Ingot -> 20 Iron Plate
    store.crafts = [
        Craft("Iron Plate", "Constructor",
              [CraftItem("Iron Ingot", 30.0)], [CraftItem("Iron Plate", 20.0)]),
        # Screw: 10 Iron Ingot -> 40 Screw
        Craft("Screw", "Constructor",
              [CraftItem("Iron Ingot", 10.0)], [CraftItem("Screw", 40.0)]),
    ]
    return store


def test_single_target_raw_leaf():
    store = build_store()
    sol = solve(store, [Target("Iron Plate", 100.0)], first)
    ids = {n.id for n in sol.nodes}
    assert "Iron Plate" in ids
    assert "raw:Iron Ingot" in ids
    plate = next(n for n in sol.nodes if n.id == "Iron Plate")
    assert plate.machines == 1 and math.isclose(plate.clock, 100.0)
    assert math.isclose(plate.rate, 20.0)
    raw = next(n for n in sol.nodes if n.id == "raw:Iron Ingot")
    assert math.isclose(raw.rate, 30.0)
    edge = next(e for e in sol.edges if e.src == "raw:Iron Ingot")
    assert edge.dst == "Iron Plate"
    assert math.isclose(edge.rate, 30.0)


def test_overclock_target():
    store = build_store()
    sol = solve(store, [Target("Iron Plate", 500.0)], first)
    plate = next(n for n in sol.nodes if n.id == "Iron Plate")
    assert plate.machines == 2
    assert math.isclose(plate.clock, 250.0)
    assert math.isclose(plate.rate, 100.0)  # 20 * 5


def test_shared_intermediate_summed():
    store = build_store()
    # Both targets consume Iron Ingot (raw). Demand must sum.
    sol = solve(
        store,
        [Target("Iron Plate", 100.0), Target("Screw", 100.0)],
        first,
    )
    raw = next(n for n in sol.nodes if n.id == "raw:Iron Ingot")
    # Iron Plate@100% needs 30; Screw@100% needs 10 -> 40 total
    assert math.isclose(raw.rate, 40.0)
    # raw Iron Ingot feeds two consumers
    consumers = {e.dst for e in sol.edges if e.src == "raw:Iron Ingot"}
    assert consumers == {"Iron Plate", "Screw"}


def test_cycle_warns_and_stops():
    store = Store("unused")
    store.machines = [Machine("M")]
    # A -> B and B -> A : cycle
    store.crafts = [
        Craft("A", "M", [CraftItem("Bmat", 1.0)], [CraftItem("Amat", 1.0)]),
        Craft("B", "M", [CraftItem("Amat", 1.0)], [CraftItem("Bmat", 1.0)]),
    ]
    sol = solve(store, [Target("A", 100.0)], first)
    assert any("cycle" in w.lower() for w in sol.warnings)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_solver.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'satisfactory.solver'`.

- [ ] **Step 3: Implement `solver.py`**

`src/satisfactory/solver.py`:
```python
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable

from satisfactory.models import Craft, Store


def pct_to_machines_clock(pct: float) -> tuple[int, float]:
    if pct <= 0:
        return 0, 0.0
    machines = math.ceil(pct / 250.0)
    return machines, pct / machines


@dataclass
class Target:
    craft: str
    pct: float = 100.0


@dataclass
class SolNode:
    id: str
    resource: str
    craft: str | None
    machine: str | None
    rate: float
    pct: float
    machines: int
    clock: float


@dataclass
class SolEdge:
    src: str
    dst: str
    resource: str
    rate: float


@dataclass
class Solution:
    nodes: list[SolNode] = field(default_factory=list)
    edges: list[SolEdge] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


Chooser = Callable[[str, list[Craft]], Craft]


def solve(store: Store, targets: list[Target], chooser: Chooser) -> Solution:
    warnings: list[str] = []
    # resource -> chosen craft producing it (memoized choice)
    chosen: dict[str, Craft] = {}
    # resource -> total demanded rate/min
    demand: dict[str, float] = defaultdict(float)
    # node id of the consumer for each edge we record during accumulation
    raw_edges: list[SolEdge] = []

    def producer(resource: str) -> Craft | None:
        if resource in chosen:
            return chosen[resource]
        producers = store.crafts_producing(resource)
        if not producers:
            return None
        if len(producers) == 1:
            craft = producers[0]
        else:
            craft = chooser(resource, producers)
            warnings.append(
                f"Multiple crafts produce {resource!r}: chose {craft.name!r}"
            )
        chosen[resource] = craft
        return craft

    def add_demand(resource: str, rate: float, consumer_id: str, stack: tuple[str, ...]) -> None:
        demand[resource] += rate
        craft = producer(resource)
        if craft is None:
            raw_edges.append(SolEdge(f"raw:{resource}", consumer_id, resource, rate))
            return
        if craft.name in stack:
            warnings.append(f"Cycle detected at craft {craft.name!r}; branch stopped")
            return
        raw_edges.append(SolEdge(craft.name, consumer_id, resource, rate))
        factor = rate / craft.output_rate(resource)
        for item in craft.inputs:
            add_demand(item.resource, item.rate * factor, craft.name, stack + (craft.name,))

    # Seed demand from targets.
    for target in targets:
        craft = _find_craft(store, target.craft)
        factor = target.pct / 100.0
        for out in craft.outputs:
            demand[out.resource] += out.rate * factor
        chosen.setdefault(craft.outputs[0].resource, craft)
        for item in craft.inputs:
            add_demand(item.resource, item.rate * factor, craft.name, (craft.name,))

    # Build nodes: one per chosen craft + one per raw resource.
    nodes: list[SolNode] = []
    seen_ids: set[str] = set()

    # Target crafts and chosen crafts.
    craft_by_primary: dict[str, Craft] = {}
    for target in targets:
        craft = _find_craft(store, target.craft)
        craft_by_primary[craft.outputs[0].resource] = craft
    craft_by_primary.update(chosen)

    for resource, craft in craft_by_primary.items():
        if craft.name in seen_ids:
            continue
        base = craft.output_rate(resource)
        factor = demand[resource] / base if base else 0.0
        pct = factor * 100.0
        machines, clock = pct_to_machines_clock(pct)
        nodes.append(
            SolNode(
                id=craft.name,
                resource=resource,
                craft=craft.name,
                machine=craft.machine,
                rate=demand[resource],
                pct=pct,
                machines=machines,
                clock=clock,
            )
        )
        seen_ids.add(craft.name)

    for resource, rate in demand.items():
        if store.crafts_producing(resource):
            continue
        node_id = f"raw:{resource}"
        if node_id in seen_ids:
            continue
        nodes.append(
            SolNode(node_id, resource, None, None, rate, 0.0, 0, 0.0)
        )
        seen_ids.add(node_id)

    # Deduplicate edges (src,dst,resource) summing rate.
    agg: dict[tuple[str, str, str], float] = defaultdict(float)
    for e in raw_edges:
        agg[(e.src, e.dst, e.resource)] += e.rate
    edges = [SolEdge(s, d, r, rate) for (s, d, r), rate in agg.items()]

    return Solution(nodes=nodes, edges=edges, warnings=warnings)


def _find_craft(store: Store, name: str) -> Craft:
    for craft in store.crafts:
        if craft.name == name:
            return craft
    raise KeyError(f"No craft named {name!r}")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_solver.py -v`
Expected: PASS (9 passed — 5 parametrized + 4).

Note on the cycle test: `add_demand` for `Amat` resolves producer `A`, recurses to its input `Bmat` (producer `B`), which recurses to `Amat` again. The stack now contains `A`, so when `Bmat`'s recursion resolves producer `A` and finds `A.name` in stack it appends the cycle warning and stops. Verify this path produces the warning.

- [ ] **Step 5: Commit**

```bash
git add src/satisfactory/solver.py tests/test_solver.py
git commit -m "feat: add flux-tendu solver with demand propagation"
```

---

### Task 5: HTML rendering (Cytoscape.js)

**Files:**
- Create: `src/satisfactory/render.py`
- Create: `src/satisfactory/template.html`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `satisfactory.solver` (`Solution`, `SolNode`, `SolEdge`).
- Produces:
  - `solution_to_elements(sol: Solution) -> dict` — Cytoscape elements `{"nodes": [...], "edges": [...]}`. Each node data: `{id, label, kind ("craft"|"raw"), detail}` where for crafts `label = resource`, `detail = "{rate}/min · {pct}%\n{machines}× {machine} @{clock}%"`; for raw `label = resource`, `detail = "{rate}/min (raw)"`. Each edge data: `{id, source, target, label}` where `label = "{rate}/min"`. Numbers rounded to 2 decimals, trailing `.0` trimmed.
  - `render_html(sol: Solution, template_path: Path | None = None) -> str` — returns full HTML with `__ELEMENTS_JSON__` replaced by the JSON of `solution_to_elements`.
  - `write_html(sol: Solution, out_path: Path) -> None` — writes the rendered HTML.

- [ ] **Step 1: Write the template**

`src/satisfactory/template.html`:
```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Satisfactory Production Line</title>
<style>
  html, body { margin: 0; height: 100%; background: #1c1f24; color: #e6e6e6;
    font-family: "Segoe UI", system-ui, sans-serif; }
  #cy { width: 100%; height: 100vh; }
</style>
<script src="https://cdn.jsdelivr.net/npm/cytoscape@3.30.2/dist/cytoscape.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/dagre@0.8.5/dist/dagre.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/cytoscape-dagre@2.5.0/cytoscape-dagre.min.js"></script>
</head>
<body>
<div id="cy"></div>
<script>
  const ELEMENTS = __ELEMENTS_JSON__;
  const cy = cytoscape({
    container: document.getElementById('cy'),
    elements: ELEMENTS,
    style: [
      { selector: 'node', style: {
          'shape': 'round-rectangle', 'background-color': '#2b2f36',
          'border-width': 1, 'border-color': '#444b55',
          'label': data => data('label') + '\n' + data('detail'),
          'text-wrap': 'wrap', 'text-valign': 'center', 'text-halign': 'center',
          'color': '#e6e6e6', 'font-size': 11, 'padding': '10px',
          'width': 'label', 'height': 'label', 'text-justification': 'left' } },
      { selector: 'node[kind = "raw"]', style: {
          'background-color': '#3a2f24', 'border-color': '#7a5a36' } },
      { selector: 'edge', style: {
          'curve-style': 'bezier', 'target-arrow-shape': 'triangle',
          'line-color': '#5a6573', 'target-arrow-color': '#5a6573',
          'width': 1.5, 'label': 'data(label)', 'font-size': 9,
          'color': '#9aa6b2', 'text-background-color': '#1c1f24',
          'text-background-opacity': 1, 'text-background-padding': 2 } }
    ],
    layout: { name: 'dagre', rankDir: 'LR', nodeSep: 30, rankSep: 80 }
  });
</script>
</body>
</html>
```

- [ ] **Step 2: Write failing tests**

`tests/test_render.py`:
```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/test_render.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'satisfactory.render'`.

- [ ] **Step 4: Implement `render.py`**

`src/satisfactory/render.py`:
```python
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
    nodes = [
        {
            "data": {
                "id": n.id,
                "label": n.resource,
                "kind": "raw" if n.craft is None else "craft",
                "detail": _detail(n),
            }
        }
        for n in sol.nodes
    ]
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
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/test_render.py -v`
Expected: PASS (3 passed).

- [ ] **Step 6: Commit**

```bash
git add src/satisfactory/render.py src/satisfactory/template.html tests/test_render.py
git commit -m "feat: render solution to Cytoscape HTML"
```

---

### Task 6: CLI helpers (add/resolve logic, testable)

**Files:**
- Create: `src/satisfactory/clihelp.py`
- Test: `tests/test_clihelp.py`

**Interfaces:**
- Consumes: `satisfactory.models` (`Store`), `satisfactory.fuzzy`.
- Produces:
  - `add_unique(name: str, existing: list[str]) -> tuple[bool, list[str]]` — returns `(True, [])` if name is new (caller appends), `(False, suggestions)` if it already exists (suggestions = `closest`). Used by add-resource/add-machine.
  - `ResolveResult` dataclass: `(ok: bool, name: str | None, suggestions: list[str])`.
  - `resolve_ref(name: str, candidates: list[str]) -> ResolveResult` — `ok=True, name=name` on exact match; else `ok=False, suggestions=closest(name, candidates)`.

- [ ] **Step 1: Write failing tests**

`tests/test_clihelp.py`:
```python
from satisfactory.clihelp import add_unique, resolve_ref


def test_add_unique_new():
    ok, suggestions = add_unique("Foundry", ["Assembler", "Constructor"])
    assert ok is True
    assert suggestions == []


def test_add_unique_duplicate_suggests():
    ok, suggestions = add_unique("Assembler", ["Assembler", "Constructor"])
    assert ok is False
    assert "Assembler" in suggestions


def test_resolve_exact():
    res = resolve_ref("Iron Plate", ["Iron Plate", "Iron Rod"])
    assert res.ok is True
    assert res.name == "Iron Plate"


def test_resolve_miss_suggests():
    res = resolve_ref("Iron Plat", ["Iron Plate", "Iron Rod"])
    assert res.ok is False
    assert res.suggestions[0] == "Iron Plate"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_clihelp.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'satisfactory.clihelp'`.

- [ ] **Step 3: Implement `clihelp.py`**

`src/satisfactory/clihelp.py`:
```python
from __future__ import annotations

from dataclasses import dataclass

from satisfactory.fuzzy import closest, exact


def add_unique(name: str, existing: list[str]) -> tuple[bool, list[str]]:
    if name in existing:
        return False, closest(name, existing)
    return True, []


@dataclass
class ResolveResult:
    ok: bool
    name: str | None
    suggestions: list[str]


def resolve_ref(name: str, candidates: list[str]) -> ResolveResult:
    if exact(name, candidates):
        return ResolveResult(True, name, [])
    return ResolveResult(False, None, closest(name, candidates))
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_clihelp.py -v`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add src/satisfactory/clihelp.py tests/test_clihelp.py
git commit -m "feat: add CLI helper resolution logic"
```

---

### Task 7: CLI wiring (cyclopts commands)

**Files:**
- Create: `src/satisfactory/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `models`, `clihelp`, `solver`, `render`.
- Produces: `app` (cyclopts `App`) with commands. A module-level `DATA_DIR = Path("data")` used by commands; tests monkeypatch it. Commands:
  - `add_resource(name)` — adds if unique, else prints suggestions.
  - `add_machine(name)` — same.
  - `list_(kind="all")` — prints resources/machines/crafts (cyclopts command name `list`).
  - `build()` — interactive: loops asking craft + pct, resolves targets, runs solver with an interactive chooser, writes HTML. (Interactive loop is not unit-tested; the testable core is `run_build(store, targets, out_path, chooser) -> Solution`.)
  - `run_build(store, targets, out_path, chooser) -> Solution` — pure-ish: solves and writes HTML, returns the Solution (for tests).

- [ ] **Step 1: Write failing tests**

`tests/test_cli.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'satisfactory.cli'`.

- [ ] **Step 3: Implement `cli.py`**

`src/satisfactory/cli.py`:
```python
from __future__ import annotations

from pathlib import Path

from cyclopts import App

from satisfactory.clihelp import add_unique, resolve_ref
from satisfactory.models import Craft, CraftItem, Machine, Resource, Store
from satisfactory.render import write_html
from satisfactory.solver import Solution, Target, solve

app = App(name="satisfactory", help="Satisfactory production line calculator")

DATA_DIR = Path("data")


def _store() -> Store:
    return Store.load(DATA_DIR)


@app.command(name="add-resource")
def add_resource(name: str) -> None:
    """Add a resource (element)."""
    store = _store()
    ok, suggestions = add_unique(name, store.resource_names())
    if not ok:
        print(f"Resource {name!r} already exists. Similar: {suggestions}")
        return
    store.resources.append(Resource(name))
    store.save()
    print(f"Added resource {name!r}.")


@app.command(name="add-machine")
def add_machine(name: str) -> None:
    """Add a machine."""
    store = _store()
    ok, suggestions = add_unique(name, store.machine_names())
    if not ok:
        print(f"Machine {name!r} already exists. Similar: {suggestions}")
        return
    store.machines.append(Machine(name))
    store.save()
    print(f"Added machine {name!r}.")


@app.command(name="list")
def list_(kind: str = "all") -> None:
    """List resources, machines, or crafts."""
    store = _store()
    if kind in ("all", "resources"):
        print("Resources:", store.resource_names())
    if kind in ("all", "machines"):
        print("Machines:", store.machine_names())
    if kind in ("all", "crafts"):
        print("Crafts:", store.craft_names())


def _resolve_or_create(label: str, name: str, candidates: list[str]) -> str | None:
    res = resolve_ref(name, candidates)
    if res.ok:
        return res.name
    print(f"Unknown {label} {name!r}. Closest: {res.suggestions}")
    answer = input(f"Create {label} {name!r}? [y/N] ").strip().lower()
    return name if answer == "y" else None


@app.command(name="add-craft")
def add_craft() -> None:
    """Add a craft interactively."""
    store = _store()
    name = input("Craft name: ").strip()
    machine = _resolve_or_create("machine", input("Machine: ").strip(), store.machine_names())
    if machine is None:
        print("Aborted.")
        return
    if machine not in store.machine_names():
        store.machines.append(Machine(machine))

    def read_items(kind: str) -> list[CraftItem]:
        items: list[CraftItem] = []
        print(f"-- {kind} (empty name to finish) --")
        while True:
            res_name = input(f"  {kind} resource: ").strip()
            if not res_name:
                break
            resolved = _resolve_or_create("resource", res_name, store.resource_names())
            if resolved is None:
                continue
            if resolved not in store.resource_names():
                store.resources.append(Resource(resolved))
            rate = float(input(f"  {resolved} rate/min @100%: ").strip())
            items.append(CraftItem(resolved, rate))
        return items

    inputs = read_items("input")
    outputs = read_items("output")
    store.crafts.append(Craft(name, machine, inputs, outputs))
    store.save()
    print(f"Added craft {name!r}.")


def _interactive_chooser(resource: str, crafts: list[Craft]) -> Craft:
    print(f"WARNING: multiple crafts produce {resource!r}:")
    for i, c in enumerate(crafts):
        print(f"  [{i}] {c.name}")
    idx = int(input("Choose index: ").strip())
    return crafts[idx]


def run_build(store: Store, targets: list[Target], out_path: Path, chooser) -> Solution:
    sol = solve(store, targets, chooser)
    for w in sol.warnings:
        print("WARN:", w)
    write_html(sol, out_path)
    print(f"Wrote {out_path}")
    return sol


@app.command(name="build")
def build() -> None:
    """Build a production line interactively and generate HTML."""
    store = _store()
    targets: list[Target] = []
    print("-- targets (empty craft name to finish) --")
    while True:
        craft_name = input("Target craft: ").strip()
        if not craft_name:
            break
        res = resolve_ref(craft_name, store.craft_names())
        if not res.ok:
            print(f"Unknown craft. Closest: {res.suggestions}")
            continue
        pct_raw = input("Percent [100]: ").strip()
        pct = float(pct_raw) if pct_raw else 100.0
        targets.append(Target(res.name, pct))
    if not targets:
        print("No targets. Aborted.")
        return
    out = input("Output HTML [ligne.html]: ").strip() or "ligne.html"
    run_build(store, targets, Path(out), _interactive_chooser)


if __name__ == "__main__":
    app()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_cli.py -v`
Expected: PASS (1 passed).

- [ ] **Step 5: Run the full suite**

Run: `uv run pytest -v`
Expected: PASS (all tests across all modules green).

- [ ] **Step 6: Commit**

```bash
git add src/satisfactory/cli.py tests/test_cli.py
git commit -m "feat: wire cyclopts CLI commands"
```

---

### Task 8: End-to-end manual verification + seed data + README

**Files:**
- Create: `data/resources.json`, `data/machines.json`, `data/crafts.json` (seed from the reference screenshots)
- Create: `README.md`

**Interfaces:**
- Consumes: the whole CLI.
- Produces: working seed dataset + a generated `ligne.html` proving the pipeline end to end.

- [ ] **Step 1: Seed data via CLI**

Run these (idempotent — duplicates are reported, not fatal):
```bash
uv run satisfactory add-machine Constructor
uv run satisfactory add-machine Assembler
uv run satisfactory add-resource "Iron Ingot"
uv run satisfactory add-resource "Iron Plate"
uv run satisfactory add-resource "Steel Ingot"
uv run satisfactory add-resource "Steel Pipe"
uv run satisfactory add-resource Screw
uv run satisfactory add-resource "Reinforced Iron Plate"
uv run satisfactory add-resource "Modular Frame"
```

- [ ] **Step 2: Add crafts via `add-craft`**

Add at least: Iron Plate (Constructor), Screw (Constructor), Reinforced Iron Plate (Assembler: 90 Iron Plate + 250 Screw -> 15 RIP), Steel Pipe, Modular Frame (Assembler: 2 RIP/min-equivalent + 10 Steel Pipe -> 3 Modular Frame) — matching the reference screenshots. Use the interactive prompts.

- [ ] **Step 3: Build a line and open the HTML**

Run: `uv run satisfactory build`
Enter target `Modular Frame`, percent `300`, finish, output `ligne.html`.
Expected: prints `Wrote ligne.html`; any multi-recipe resource triggers the choice prompt.

- [ ] **Step 4: Visually verify**

Open `ligne.html` in a browser. Confirm: a left→right tree, craft cards show `N/min · pct%` and `M× Machine @clock%`, raw resources styled distinctly, edges labelled with rate/min. Confirm overclock split obeys 250% cap (e.g. 300% → 2 machines @150%).

- [ ] **Step 5: Write `README.md`**

Document: install (`uv sync`), the five commands with examples, the data-file location, the 250% rule, and how to open the generated HTML.

- [ ] **Step 6: Commit**

```bash
git add data/ README.md
git commit -m "docs: add seed data and README; verify end-to-end"
```

---

## Self-Review

**Spec coverage:**
- Resources/machines/crafts model + JSON store → Task 2. ✓
- cyclopts + uv → Task 1 (pyproject) + Task 7. ✓
- rapidfuzz Levenshtein suggestions + block-on-unknown → Task 3 + Task 6 + Task 7 (`_resolve_or_create`). ✓
- add-resource / add-machine / add-craft (interactive, validated) → Task 7. ✓
- build: target = pct, default 100; multi-target mutualized; pct→machines/clock (≤250%, fewest machines) → Task 4 (`pct_to_machines_clock`, `solve`) + Task 7. ✓
- multi-recipe → warn + prompt choice → Task 4 (chooser + warnings) + Task 7 (`_interactive_chooser`). ✓
- flux tendu, shared intermediates summed, cycle detection → Task 4. ✓
- HTML Cytoscape.js, no images, cards + arrows, auto LR tree → Task 5. ✓
- Project structure → Tasks 1–7 match the spec layout (note: `clihelp.py` added beyond the spec's module list to keep CLI logic testable; `cli.py` stays thin). ✓
- End-to-end proof → Task 8. ✓

**Placeholder scan:** No TBD/TODO; every code step has complete code; commands have expected output. Task 8 Step 2 describes data entry through the interactive tool rather than literal keystrokes, which is appropriate for a manual seeding step.

**Type consistency:** `Target`, `Solution`, `SolNode`, `SolEdge`, `solve`, `pct_to_machines_clock` defined in Task 4 and consumed identically in Tasks 5 & 7. `Store`, `Craft`, `CraftItem` from Task 2 used consistently. `resolve_ref`/`ResolveResult`/`add_unique` from Task 6 used in Task 7. `render_html`/`write_html`/`solution_to_elements` from Task 5 used in Task 7. Consistent.
