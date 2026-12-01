"""Build data/keystones.json: display name, description and icon of every specialization trait ("keystone").
    retoc to-legacy --no-shaders --no-script-objects -f "Systems/Specialization/" <Paks> <out>
    retoc to-legacy --no-shaders --no-script-objects -f "Dune/Localization/" <Paks> <out>
usage: python tools/build_keystone_data.py <extracted Content/Dune dir> <dir with the dump_localization.py JSON files>
Each trait has a DA_<Track>Keystone_<Name>[_Major|_Super]_GUIData asset. Its .uexp holds the loc keys of the name and the
description as plain strings, and its .uasset name table holds the icon texture (T_UI_...). The save stores a trait as
<Track>_<Track>Keystone_<Name><unlock level>, so the catalogue is keyed by <Name>."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


ALIASES = {'ArmoirAugmentSlots': 'ArmorAugment', 'ByproductSalvage': 'ByProductSalvage', 'ClimbingStaminaBonus': 'ClimbingStamina',
           'CrashedShipBonusLoot': 'CrashedShipBonusLoot10', 'ExtraLootOnCorpses': 'BonusCorpseLoot', 'MeleeWeaponAugmentSlots': 'MeleeAugment',
           'NoDurabilityOnAugmenting': 'NoDurabilityLossOnAugmenting', 'RangedWeaponAugmentSlots': 'RangedAugment',
           'RecognitionSpeedReduction': 'RecognitionReduction', 'RefiningYield': 'RefiningYield_1', 'ScanningResistance': 'ScanningRangeResistance',
           'SubFiefLimit': 'SubfiefLimit', 'SurveyTimeDecrease': 'SurveyTime', 'SuspensorDrainReduction': 'SuspensorDrain',
           'UtilityAugmentSlots': 'UtilityAugment', 'VehicleAugmentSlots': 'VehicleAugment', 'VehicleHeatDiddipation': 'VehicleHeatDissipation',
           'VehicleSandstormDamageReduction': 'VehicleSandStormDamageReduction', 'VehicleTravelDeterioration': 'OverlandMapTravelSpeed'}


def main(content, loc_dir):
    loc = {}
    for t in ('ST_Localization_Progression', 'ST_Localization_Abilities'):
        loc.update(json.load(open(os.path.join(loc_dir, t + '.json'), encoding='utf-8')))
    gui = os.path.join(content, 'Systems', 'Specialization', 'GUI')
    out = {}
    for f in sorted(os.listdir(gui)):
        m = re.match(r'DA_(\w+?)Keystone_(.+?)(_Major|_Super)?_?GUIData\.uasset$', f, re.I)
        if not m: continue
        base = f[:-7]
        a = open(os.path.join(gui, f), 'rb').read(); x = open(os.path.join(gui, base + '.uexp'), 'rb').read()
        keys = [k.decode() for k in re.findall(rb'(?:PROGRESSION|SKILLS)/[A-Za-z0-9_]+', x)]
        name = next((loc[k] for k in keys if k.endswith('_NAME') and k in loc), None)
        desc = next((loc[k] for k in keys if k.endswith('_DESC') and k in loc), None)
        icon = next((n.decode() for n in re.findall(rb'T_UI_[A-Za-z0-9_]+', a)), None)
        e = {k: v for k, v in (('n', name), ('d', desc), ('i', icon)) if v}
        key = m.group(2)
        tier = (m.group(3) or '').strip('_')
        if tier: e['tier'] = tier                       # Major / Super variants of a trait
        out.setdefault(key, e)                          # the plain (non-Major) asset wins; Major/Super only fill gaps
        if not tier: out[key] = e
    for save_name, gui_name in ALIASES.items():          # traits whose save name differs from their GUI asset name
        if gui_name in out: out[save_name] = out[gui_name]
    json.dump(out, open(os.path.join(ROOT, 'data', 'keystones.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    print(len(out), 'traits;', sum('n' in e for e in out.values()), 'named,', sum('d' in e for e in out.values()), 'described,', sum('i' in e for e in out.values()), 'with icon')


if __name__ == '__main__':
    if len(sys.argv) < 3: raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
