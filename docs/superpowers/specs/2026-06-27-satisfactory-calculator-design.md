# Satisfactory Production Line Calculator — Design

Date: 2026-06-27

## But

Calculatrice pour le jeu Satisfactory. L'utilisateur définit des ressources,
des machines et des crafts (recettes) via une CLI. Il peut ensuite générer une
ligne de production complète en flux tendu pour un ou plusieurs produits finaux,
rendue sous forme d'arbre visuel interactif en HTML/JavaScript.

## Concepts du domaine

- **Resource** (élément) : une matière (ex: Iron Plate, Screw). Identifiée par son nom.
- **Machine** : un bâtiment de production (ex: Assembler, Constructor). Identifiée par son nom.
- **Craft** (recette) : transforme des inputs en outputs sur une machine donnée.
  - inputs : liste de `{resource, rate}` où `rate` = qté/min à 100% d'efficacité
  - outputs : liste de `{resource, rate}` (qté/min à 100%) — un craft peut avoir
    plusieurs outputs (byproducts)
- **Overclock** : une machine tourne de 0% à **250%** max. Le débit (in et out)
  est multiplié par `clock/100`.
- **Flux tendu** : aucune surproduction. Le clock étant continu (fractionnaire),
  les débits s'ajustent exactement au besoin.

## Modèle de données

Stockage = fichiers JSON dans `data/` (lisibles, versionnables) :

- `data/resources.json` — `[{"name": "Iron Plate"}, ...]`
- `data/machines.json`  — `[{"name": "Assembler"}, ...]`
- `data/crafts.json`    — `[{"name", "machine", "inputs":[{"resource","rate"}], "outputs":[{"resource","rate"}]}, ...]`

Modèle Python (`dataclasses`) :

- `Resource(name)`
- `Machine(name)`
- `CraftItem(resource, rate)`
- `Craft(name, machine, inputs: list[CraftItem], outputs: list[CraftItem])`
- `Store` : charge / sauve les 3 fichiers JSON, expose lookups par nom.

## CLI (cyclopts + uv)

Gestion de paquets via **uv**. CLI via **cyclopts**. Fuzzy match via **rapidfuzz**
(distance de Levenshtein).

Commandes :

```
satisfactory add-resource <name>
satisfactory add-machine  <name>
satisfactory add-craft                 # interactif
satisfactory list [resources|machines|crafts]
satisfactory build                     # interactif → génère le HTML
```

### Validation à la saisie (`add-craft`)

Chaque référence (machine, resource) est validée contre l'existant :

- match exact → accepté
- sinon → **bloque la saisie**, affiche les 3 plus proches (rapidfuzz) et
  propose de créer l'entité manquante.

### `build` (interactif)

```
satisfactory build
  > Craft cible ? Heavy Modular Frame
  > %age ? (défaut 100) 500
  > Autre cible ? (entrée vide = terminer) Modular Frame
  > %age ? 150
  > Autre cible ? <vide>
  > Fichier HTML ? (défaut ligne.html)
```

- Le target est exprimé en **%age total** du craft (pas en nombre de machines).
- Plusieurs cibles → une seule ligne de production mutualisée.
- Multi-recette pour un même élément → **warn + prompt de choix** (mémorisé pour
  le reste du parcours).
- Génère le fichier HTML.

## Conversion %age → machines + clock

Pour tout craft (cible **ou** nœud amont), un %age total est converti :

```
machines = ceil(pct / 250)
clock    = pct / machines      # réparti également, le moins de machines possible
```

Exemples : 100% → 1×100% · 300% → 2×150% · 500% → 2×250% · 600% → 3×200%.

## Solver (flux tendu)

1. Chaque cible → rate de sortie requis = `base_output_rate × pct/100` par output.
2. Parcours récursif amont : pour chaque input requis, trouver le craft qui le produit.
   - 0 craft → ressource brute (feuille : "à fournir X/min").
   - >1 craft → **warn + prompt choix** (mémorisé).
3. Craft choisi : rate requis connu → `pct = rate_requis / base_rate × 100`
   → machines + clock via la conversion ci-dessus.
4. **Mutualisation** : un même craft demandé par plusieurs branches → les rates
   requis sont **sommés** avant calcul machines/clock (produit une seule fois).
5. **Détection de cycle** : warn + arrêt de la branche circulaire.

Sortie : graphe de nœuds `{craft, rate, machines, clock, inputs[], outputs[]}`
+ feuilles ressources brutes. Sert au rendu.

## Rendu HTML (Cytoscape.js)

- Fichier `.html` **self-contained**, Cytoscape.js via CDN, **sans images**.
- Nœud craft = card texte :

  ```
  ┌─────────────────────────┐
  │ Modular Frame           │
  │ 3/min · 150%            │
  │ 2× Assembler @150%      │
  └─────────────────────────┘
  ```

- Nœud ressource brute = nom + rate à fournir/min (style distinct).
- Arêtes = flèches input → craft, label = rate/min.
- Layout auto type arbre (`dagre` ou `breadthfirst`), gauche → droite (comme les
  screenshots de référence).
- Interactif : zoom, drag, pan.
- Python génère le HTML : template + données JSON injectées.

## Structure du projet

```
satisfactory/
  pyproject.toml          # uv ; deps : cyclopts, rapidfuzz
  data/
    resources.json
    machines.json
    crafts.json
  src/satisfactory/
    __init__.py
    models.py             # dataclasses + Store (JSON)
    cli.py                # commandes cyclopts
    fuzzy.py              # match rapidfuzz
    solver.py             # flux tendu
    render.py             # génération HTML / Cytoscape
    template.html
  tests/
```

## Hors périmètre (YAGNI)

- Pas d'icônes / images.
- Pas de base de données (JSON suffit).
- Pas de gestion de puissance (MW) ni de logistique (convoyeurs/débit max).
- Pas d'édition/suppression via CLI dans la v1 (ajout seulement) — à voir plus tard.
