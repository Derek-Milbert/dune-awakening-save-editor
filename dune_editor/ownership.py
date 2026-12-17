"""Which premium (MTX / store / promotional) items this account really owns, and the save cleanup of unfinished entries.

Premium ids carry the game's MTX_ / MKT_ / TMobile prefix, but that prefix also covers free gifts, DLC and event rewards, so
the id alone says nothing about ownership. Ownership is therefore taken from a real save: the game itself drops premium skins
the account does not own when it loads a save, so what a save still holds afterwards is owned. The snapshot is kept in
local/owned.json (not part of the repository: it describes one person's account)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import editors
from .editors import EditError, load_json

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / 'local' / 'owned.json'
PREMIUM = re.compile(r'^(MTX_|MKT_|TMobile)', re.I)


def is_premium(ident: str) -> bool:
    return bool(PREMIUM.match(ident))


def load() -> dict:
    try:
        return json.loads(LOCAL.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def snapshot(conn, all_building: bool = False) -> dict:
    """Remember the premium skins this save holds (call it on the save as the game left it, not after staging edits).
    all_building: the account owns every building set (e.g. because they were gifted), so none is flagged as unowned."""
    sets = editors.get_building(conn)['sets']
    data = {'skins': sorted(x for x in editors.get_customization(conn) if is_premium(x)),
            'building': 'all' if all_building else sorted(x for x in sets if is_premium(x)),
            'taken': time.strftime('%Y-%m-%d')}
    LOCAL.parent.mkdir(exist_ok=True)
    LOCAL.write_text(json.dumps(data, indent=1), encoding='utf-8')
    return data


# ---------------------------------------------------------------- premium items the account does not own
# DLC chapters, event gifts, community / platform promotions and streamer rewards are not "shop" content
EXEMPT = re.compile(r'B1C\d|Halloween|Event|Community|Xbox|_PS_|_PS$|TMobile|Twitch|Reward|Console', re.I)
SETTINGS = ROOT / 'local' / 'settings.json'
MODES = ('all', 'unowned', 'off')


def _shop(ident: str, name: str = '') -> bool:
    return is_premium(ident) and not EXEMPT.search(ident + ' ' + name)


def mode() -> str:
    """What the editor does with shop items: 'all' hides every shop item (even ones you own: they stay in the save untouched),
    'unowned' hides the ones the recorded ownership says the account lacks, 'off' hides nothing."""
    try:
        m = json.loads(SETTINGS.read_text(encoding='utf-8')).get('hide_shop')
    except (OSError, ValueError):
        m = None
    return m if m in MODES else ('unowned' if load() else 'off')


def set_mode(m: str) -> str:
    if m not in MODES:
        raise EditError('unknown mode')
    SETTINGS.parent.mkdir(exist_ok=True)
    SETTINGS.write_text(json.dumps({'hide_shop': m}, indent=1), encoding='utf-8')
    return m


def hidden() -> dict:
    """Shop entries the editor hides (see mode()). skins: skin / swatch ids; building: set ids; items: premium item templates
    (unlock items follow their skin, building patents follow their set). 'all' needs no recorded ownership; 'unowned' does."""
    md, own = mode(), load()
    if md == 'off' or (md == 'unowned' and not own):
        return {'skins': [], 'building': [], 'items': []}
    allm = md == 'all'
    owned = set(own.get('skins', [])) if own else set()
    skins = [e['id'] for e in load_json('customization.json') if _shop(e['id'], e['name']) and (allm or e['id'] not in owned)]
    bld = []
    if allm or own.get('building') != 'all':
        have = set(own.get('building', [])) if own and not allm else set()
        bld = [k for k, v in load_json('building.json')['sets'].items() if _shop(k, v['name']) and k not in have]
    hs, hb = set(skins), set(bld)
    unlock = editors.unlock_items()
    by_item: dict = {}
    for skin, item in unlock.items():
        by_item.setdefault(item, []).append(skin)
    items = []
    for k, v in load_json('items.json').items():
        if not _shop(k, v['n']):
            continue
        if v['c'] == 'building':
            if k in hb:
                items.append(k)
        elif k in by_item and all(s in hs for s in by_item[k]):
            items.append(k)
        elif allm and v['c'] in ('cosmetic', 'armor'):          # shop cosmetics without a mapped skin are shop items too
            items.append(k)
    return {'skins': skins, 'building': bld, 'items': items}


# ---------------------------------------------------------------- cleanup of unfinished entries
def _removed() -> dict:
    try:
        return load_json('removed_wip.json')['removed']
    except (OSError, ValueError, KeyError):
        return {'items': {}, 'skins': {}, 'building': {}, 'recipes': {}}


def cleanup_preview(conn) -> dict:
    """Entries of the save that the catalogue build classified as unfinished / test content (data/removed_wip.json)."""
    rm = _removed()
    out = {'building': [{'id': i, 'name': rm['building'][i]} for i in editors.get_building(conn)['sets'] if i in rm['building']],
           'skins': [{'id': i, 'name': rm['skins'][i]} for i in editors.get_customization(conn) if i in rm['skins']],
           'recipes': [{'id': r['id'], 'name': rm['recipes'][r['id']]} for r in editors.get_recipes(conn) if r['id'] in rm['recipes']],
           'items': [{'id': it['id'], 'template': it['template'], 'name': rm['items'][it['template']], 'where': g['label']}
                     for g in editors.get_inventory(conn) for it in g['items'] if it['template'] in rm['items']]}
    out['total'] = sum(len(v) for v in out.values())
    return out


def apply_cleanup(conn) -> dict:
    """Stage the removal of everything cleanup_preview lists."""
    pv = cleanup_preview(conn)
    if not pv['total']:
        raise EditError('nothing to clean up')
    if pv['building']:
        gone = {x['id'] for x in pv['building']}
        editors.set_building(conn, sets=[s for s in editors.get_building(conn)['sets'] if s not in gone])
    if pv['skins']:
        gone = {x['id'] for x in pv['skins']}
        editors.set_customization(conn, [s for s in editors.get_customization(conn) if s not in gone])
    if pv['items']:
        editors.apply_inventory(conn, [{'op': 'remove', 'id': x['id']} for x in pv['items']])
    return {k: len(v) for k, v in pv.items() if k != 'total'}
