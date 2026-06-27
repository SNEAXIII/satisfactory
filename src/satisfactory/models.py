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
