"""Build data/recipes.json: the Tier 6 / unique crafting recipes (weapons, armor, stillsuits, tools, vehicle parts and the
augmentations) that a save can hold in its known-recipe list.
    retoc to-legacy --no-shaders --no-script-objects -f "Systems/Crafting/" <Paks> <out>
usage: python tools/build_recipe_data.py <Content/Dune/Systems dir> [--previous old_recipes.json]
(data/items.json must already be built: names, descriptions and tiers come from the item a recipe produces.)
The recipe table (DT_ItemsCraftingRecipes) is keyed by recipe id ("Kindjal_Unique_Blood_06_recipe"); a recipe is kept when it is
an augmentation (T6_Augment_*) or a *_Unique_* recipe whose product is Tier 6, plus everything the previous catalogue had.
With --previous, recipes that are not in it and whose product is flagged new in items.json are flagged "new": 1."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_item_data import read_table  # noqa: E402
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UNIQUE = re.compile(r'_Unique_|Unique\d|^Unique')


def product(rid, items):
    base = re.sub(r'_?[Rr]ecipe$', '', rid)
    return next((c for c in (base, base + '_Schematic') if c in items), None)


def category(rid, it):
    if rid.startswith('T6_Augment_'):
        if re.search(r'Vehicle', rid): return 'Augment (vehicle)'
        return 'Augment (armor)' if re.search(r'Armor|Shield|Powerpack|ColdProtection|Volume', rid) else 'Augment (weapon)'
    g, c = (it or {}).get('g', ''), (it or {}).get('c', '')
    if c == 'armor': return 'Stillsuit' if 'Stillsuit' in g or 'Stillsuit' in rid else 'Armor'
    if c == 'weapon' or c == 'tool':
        return 'Melee' if 'MeleeWeapons' in g else 'Ranged' if 'RangedWeapons' in g else 'Other'
    if c == 'vehicle': return 'Vehicle part'
    return 'Other'


def main(systems, previous=None):
    items = json.load(open(os.path.join(ROOT, 'data', 'items.json'), encoding='utf-8'))
    prev = {e['id']: e for e in json.load(open(previous, encoding='utf-8'))} if previous else {}
    a = open(os.path.join(systems, 'Crafting', 'DT_ItemsCraftingRecipes.uasset'), 'rb').read()
    x = open(os.path.join(systems, 'Crafting', 'DT_ItemsCraftingRecipes.uexp'), 'rb').read()
    _, rows = read_table(a, x)
    out = []
    for rid in sorted(rows):
        pid = product(rid, items); it = items.get(pid) if pid else None
        old = prev.get(rid)
        keep = old is not None or rid.startswith('T6_Augment_') or (UNIQUE.search(rid) and it and it.get('t') == 6)
        if not keep: continue
        if it and it.get('ph') and not old: continue                       # unfinished / unused recipe
        name = (old or {}).get('name') or (it or {}).get('n') or rid
        e = {'id': rid, 'name': name, 'short': (old or {}).get('short') or (it or {}).get('s', ''),
             'long': (old or {}).get('long') or (it or {}).get('l', ''),
             'kind': (old or {}).get('kind') or ('augment' if rid.startswith('T6_Augment_') else 'unique'),
             'pool': (old or {}).get('pool'), 'pools': (old or {}).get('pools') or [],
             'cat': (old or {}).get('cat') if old and old.get('cat') != 'Other' else category(rid, it)}
        if it and it.get('i'): e['i'] = it['i']
        if previous and not old and it and it.get('new'): e['new'] = 1
        out.append(e)
    json.dump(out, open(os.path.join(ROOT, 'data', 'recipes.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    from collections import Counter
    print(len(out), 'recipes;', 'new', sum('new' in e for e in out), dict(Counter(e['cat'] for e in out)))


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: raise SystemExit(__doc__)
    prev = None
    if '--previous' in a: i = a.index('--previous'); prev = a[i + 1]; del a[i:i + 2]
    main(a[0], prev)
