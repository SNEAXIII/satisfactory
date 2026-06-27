from __future__ import annotations

from pathlib import Path

from cyclopts import App

from satisfactory.catalog import write_catalog
from satisfactory.clihelp import add_unique, confirm_craft, resolve_ref
from satisfactory.models import Craft, CraftItem, Machine, Resource, Store
from satisfactory.render import write_html
from satisfactory.solver import Solution, Target, solve

app = App(name="satisfactory", help="Satisfactory production line calculator")

DATA_DIR = Path("data")


def _store() -> Store:
    return Store.load(DATA_DIR)


def _read_float(prompt: str) -> float:
    """Prompt for a number, re-asking on invalid input instead of crashing."""
    while True:
        raw = input(prompt).strip()
        try:
            return float(raw)
        except ValueError:
            print(f"  {raw!r} is not a number, try again.")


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


@app.command(name="catalog")
def catalog(out: str = "crafts.html") -> None:
    """Generate an HTML page listing all available crafts."""
    store = _store()
    write_catalog(store, Path(out))
    print(f"Wrote {out} ({len(store.crafts)} crafts)")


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
                print(f"  Skipped {res_name!r}.")
                continue
            if resolved not in store.resource_names():
                store.resources.append(Resource(resolved))
            rate = _read_float(f"  {resolved} rate/min @100%: ")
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
        resolved = confirm_craft(craft_name, store.craft_names(), input)
        if resolved is None:
            print(f"No matching craft for {craft_name!r}. Try again.")
            continue
        pct_raw = input("Percent [100]: ").strip()
        pct = float(pct_raw) if pct_raw else 100.0
        targets.append(Target(resolved, pct))
    if not targets:
        print("No targets. Aborted.")
        return
    out = input("Output HTML [ligne.html]: ").strip() or "ligne.html"
    run_build(store, targets, Path(out), _interactive_chooser)


if __name__ == "__main__":
    app()
