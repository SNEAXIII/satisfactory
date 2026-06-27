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


def test_multi_output_uses_binding_output():
    store = Store("unused")
    store.machines = [Machine("Refinery"), Machine("Assembler")]
    store.crafts = [
        Craft("Plastic", "Refinery",
              [CraftItem("Crude", 30.0)],
              [CraftItem("Plastic", 20.0), CraftItem("Rubber", 10.0)]),
        Craft("PlasticUser", "Assembler",
              [CraftItem("Plastic", 10.0)], [CraftItem("Widget", 1.0)]),
        Craft("RubberUser", "Assembler",
              [CraftItem("Rubber", 40.0)], [CraftItem("Tire", 1.0)]),
    ]
    sol = solve(
        store,
        [Target("PlasticUser", 100.0), Target("RubberUser", 100.0)],
        first,
    )
    plastic = next(n for n in sol.nodes if n.id == "Plastic")
    # Rubber demand 40 / base 10 = factor 4 (binding); Plastic 10 / 20 = 0.5.
    assert plastic.machines == 2
    assert math.isclose(plastic.pct, 400.0)
    assert any("multiple demanded outputs" in w.lower() for w in sol.warnings)
