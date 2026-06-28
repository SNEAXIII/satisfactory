---
name: add-craft
description: >-
  Add a Satisfactory crafting recipe to this project's data files. Use whenever
  the user wants to add, register, or enter a craft / recipe — typically from a
  screenshot of the in-game recipe panel (e.g. "ajoute ce craft", "add this
  recipe", "register this craft"). Drives the project's own
  `satisfactory add-craft` CLI (via piped stdin) so resources and machines are
  deduped automatically instead of hand-editing JSON.
---

# Add a craft

Add a crafting recipe by driving the project's CLI, NOT by hand-editing
`data/*.json`. The CLI dedupes: an exact-name resource/machine is reused, and an
unknown one prompts to create it. Hand edits skip that and risk duplicates or
name mismatches.

## First: check for an existing craft — duplicates REQUIRE validation

Before anything else, read `data/crafts.json` (or run `uv run satisfactory list`)
and look for a craft with the same name as the one being added. The CLI does NOT
dedupe craft names — it blindly appends — so adding an existing one silently
creates a duplicate that breaks the solver's recipe lookup. Always check the live
file, never your memory of it: the data is edited outside the conversation, so a
craft you "added earlier" may be gone and one you never touched may be present.

If a craft with that name already exists, this is a HARD STOP. Do NOT run the
CLI. Surface it to the user and get an explicit decision before doing anything —
ask with a question prompt (e.g. AskUserQuestion), don't just proceed on a guess:

- **Identical** (same machine, inputs, outputs/rates) → say it already exists
  identically and recommend skipping. Only add a second copy if the user
  explicitly validates that they want the duplicate.
- **Different** (rates, machine, or items differ — e.g. an alternate recipe) →
  show the diff and ask the user to choose: replace the existing entry, add the
  variant under a distinct name, or skip.

Never add a duplicate-named craft without that explicit user validation. Adding
silently is the failure mode this guard exists to prevent.

## Read the recipe first

From the screenshot / user text, extract:

- **Craft name** — usually the primary output's name.
- **Machine** — the "Produced in:" line.
- **Inputs** — each resource + its **per-minute** rate (the "X per min" line, NOT
  the stack count on the icon).
- **Outputs** — each resource + per-minute rate.

## How the CLI prompts (interactive `add-craft`)

The command `uv run satisfactory add-craft` asks, in order:

1. `Craft name:`
2. `Machine:` — exact match reused; otherwise `Create machine 'X'? [y/N]`
3. Inputs loop, repeated until an empty resource name:
   - `input resource:` — exact match reused; unknown → `Create resource 'X'? [y/N]`
     (answer `y` to create)
   - `<resource> rate/min @100%:` — a number; empty/non-number re-asks, so always
     give a real rate
4. Outputs loop — same shape as inputs, finished by an empty resource name.

## Drive it with piped stdin

Feed the answers as one line each via a heredoc. Empty line = finish that loop.
Answer `y` to every "Create …?" prompt for resources/machines that should be new.

Build the stdin in this order:
`craft name`, `machine`, [`y` if new machine], then per input
(`resource`, [`y` if new], `rate`) … blank line, then per output
(`resource`, [`y` if new], `rate`) … blank line.

**Example** — Circuit Board (Assembler): inputs Copper Sheet 27.5/min (new) +
Silica 27.5/min (exists); output Circuit Board 12.5/min (new):

```bash
uv run satisfactory add-craft <<'EOF'
Circuit Board
Assembler
Copper Sheet
y
27.5
Silica
27.5

Circuit Board
y
12.5

EOF
```

(The blank line after the last input ends the input loop; the blank line after
the last output ends the output loop.)

### One craft per Bash call — never chain heredocs

Run exactly one `add-craft` per Bash invocation. Do NOT chain several with `&&`
or `;` in one command. A heredoc body runs until its `EOF` line, so a trailing
`&& \` or a second `<<'EOF'` gets swallowed into the first recipe's answers —
the lines misalign, the wrong text lands in `Machine:`/resource prompts, and you
get half-written or broken crafts. One recipe, one call, then the next.

When several recipes depend on each other (one produces a resource another
consumes), add them in dependency-friendly order across separate calls. Order
isn't strictly required — the CLI will prompt to create a not-yet-existing
resource — but doing producers first keeps the "Create …?" answers predictable.

## Before running

- Confirm the existing-craft check above is done.
- Only answer `y` to create a resource/machine you actually mean to add. If the
  CLI shows a close suggestion, it means the name isn't an exact match; confirm
  spelling so the new resource lines up with other crafts' input/output names.

## After running

Report the craft name, machine, and any new resources/machines created. Verify
with `uv run satisfactory list` or by reading `data/crafts.json`.

Check the craft actually got full inputs AND outputs. The CLI calls `save()`
only after both loops finish, so a hard crash (e.g. `EOFError` from stdin
running out) writes nothing — but if you accidentally answer `N` to an output's
"Create …?" prompt, the resource is skipped and the craft saves with empty
`outputs`, which silently breaks the solver. Quick scan for damage:

```bash
python -c "import json;d=json.load(open('data/crafts.json',encoding='utf-8'));print('BROKEN:',[c['name'] for c in d if not c['inputs'] or not c['outputs']] or 'none')"
```

There's no delete command. To remove a broken or duplicate craft, edit
`data/crafts.json` by hand (remove the object), then re-add it correctly.
