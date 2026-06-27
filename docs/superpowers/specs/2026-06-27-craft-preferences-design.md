# Craft Preferences (Preferred Variant per Produced Resource)

Date: 2026-06-27
Status: Approved

## Problem

Several resources can be produced by more than one craft (e.g. both the
"Polymer Resin" recipe and the "Heavy Oil Residue" recipe output *both*
Polymer Resin and Heavy Oil Residue, at different ratios). When the solver
hits such a resource during dependency expansion it currently calls the
interactive `chooser`, prompting the user to pick a producer **on every
build**. There is no way to record a durable default.

## Goal

Let the user record, per produced resource, which craft is preferred. When the
solver needs that resource and several crafts produce it, it uses the preferred
craft automatically instead of prompting.

## Non-Goals

- No priority/weight system. Preference is a direct mapping, not a ranking.
- No per-input selection. Preference is keyed by the **produced (output)**
  resource only.
- `add-craft` is unchanged.

## Data Model

New persisted file: `data/preferences.json`.

Shape: a JSON object mapping output resource name -> preferred craft name.

```json
{
  "Polymer Resin": "Polymer Resin",
  "Heavy Oil Residue": "Heavy Oil Residue"
}
```

- Missing or empty file = no preferences (backward compatible).
- A craft name is referenced by its `Craft.name`.

### Store changes (`models.py`)

- `Store` gains `preferences: dict[str, str]` (resource -> craft name),
  defaulting to `{}`.
- `Store.load` reads `preferences.json` via the existing JSON helper (returning
  `{}` when absent). Note: existing `_read_json` returns a list; add a small
  dict-aware read or branch, since preferences is an object not a list.
- `Store.save` writes `preferences.json` alongside the other files.
- Helper: `Store.preferred_craft(resource: str) -> Craft | None` — returns the
  preferred `Craft` for a resource if the preference exists **and** that craft
  currently produces the resource; otherwise `None`.

## Solver Changes (`solver.py`)

In `producer(resource)`:

1. If already memoized in `chosen`, return it (unchanged).
2. Get `producers = store.crafts_producing(resource)`.
   - none -> `None` (unchanged, raw leaf).
   - one -> that craft (unchanged).
   - many ->
     a. Look up `store.preferred_craft(resource)`.
     b. If it returns a craft that is in `producers`, use it (no prompt). Append
        an informational warning: `Multiple crafts produce {resource!r}: using
        preferred {craft.name!r}`.
     c. If the preference is set but invalid (craft missing or no longer
        produces the resource), append a warning
        `Preference for {resource!r} -> {name!r} is invalid; ignoring` and fall
        through to the chooser.
     d. Otherwise call `chooser(resource, producers)` (current behavior).
3. Memoize in `chosen` and return.

The solver reads preferences from the `store` it already receives. No signature
changes to `solve`.

## CLI Changes (`cli.py`)

### New command: `conflicts`

The "separate script to manage conflicts". Interactive.

Behavior:
- Build the set of resources produced by more than one craft (scan
  `store.crafts`).
- If none: print `No conflicts.` and return.
- For each conflicted resource (stable order):
  - Print the resource and its candidate crafts with an index, marking the
    current preference if any, e.g.:
    ```
    Polymer Resin:
      [0] Polymer Resin        (current)
      [1] Heavy Oil Residue
    ```
  - Prompt: `Preferred [index, or empty to skip]: `.
    - Empty -> leave unchanged.
    - Valid index -> set `store.preferences[resource] = craft.name`.
    - Invalid input -> reprint prompt (reuse the re-ask pattern from
      `_read_float`; an index variant).
- After processing all, `store.save()` and print a short summary
  (`Updated preferences for N resources.`).

### `list` command

When listing crafts (`kind in ("all", "crafts")`), also print the preferences
map, e.g. `Preferences: {'Polymer Resin': 'Polymer Resin'}`.

## Error Handling

- Invalid/stale preference entries never crash a build; they are downgraded to a
  warning and the chooser handles selection.
- `preferences.json` containing a non-object or malformed JSON: treat as empty
  with a printed/loggable warning rather than crashing (defensive read).

## Testing

- `preferred_craft` returns craft when valid, `None` when missing or stale.
- Solver picks preferred craft for a multi-producer resource with no chooser
  call; emits the "using preferred" warning.
- Solver falls back to chooser when preference invalid; emits the "invalid"
  warning.
- Solver unchanged for single-producer resources (no preference consulted).
- `conflicts` detects multi-producer resources, sets a preference from an index,
  and persists it; reports `No conflicts.` when there are none.
- `Store.load`/`save` round-trips `preferences.json`; absent file -> `{}`.

## Backward Compatibility

- Existing data dirs without `preferences.json` load with empty preferences and
  behave exactly as today (chooser prompts on conflicts).
- No change to `crafts.json`, `resources.json`, `machines.json` formats.
