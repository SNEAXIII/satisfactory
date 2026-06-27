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
