"""Build ygomath/pull_rates.json (what the app reads) from research/pull_rates.json (what the research found).

    python tools\\build_pull_rates.py           write ygomath\\pull_rates.json
    python tools\\build_pull_rates.py --check   say whether the built file is up to date (changes nothing)

What changes on the way (every source link and "confirmed" flag is kept):
  1. Two rows with the same rarity name in one set (two sources that differ) become one row: the one with a
     per-pack chance wins, the other is kept under "other_sources" so nothing is lost. The maths picks rarities
     by name, so a name may appear only once.
  2. A core set whose Starlight Rare has no tally of its own (Chaos Origins, Burst Protocol, Doom of Dimensions)
     gets the generic core estimate (CORE-GENERIC, 8 in 552 packs), marked "derived_from" and confirmed=false.
     research/pull_rates.json says to do this in its notes.
  3. TCGCSV group ids that the research already looked up are added ("tcgcsv_group"), which saves one web
     request per price update.
The output keeps the research file's order and is written with LF line ends.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "research" / "pull_rates.json"
OUT = ROOT / "ygomath" / "pull_rates.json"

# research/prices.md A1, read 2026-12-02 from https://tcgcsv.com/tcgplayer/2/groups
TCGCSV_GROUPS = {"BETB": 24815, "GLVI": 24822, "MAMS": 24808, "MAMO": 24707, "CORI": 24675, "BLGG": 24621,
                 "BLZD": 24581}
GENERIC = "CORE-GENERIC"
KEYS = ("code", "name", "release", "product", "packs_per_box", "cards_per_pack", "boxes_per_case")


def merge_duplicates(rarities):
    out, by_name = [], {}
    for r in rarities:
        r = dict(r)
        first = by_name.get(r["rarity"])
        if first is None:
            by_name[r["rarity"]] = r
            out.append(r)
            continue
        # keep the row with a per-pack chance; the other one is kept as another source
        if first.get("per_pack") is None and r.get("per_pack") is not None:
            keep, other = r, first
            others = first.pop("other_sources", [])
            out[out.index(first)] = keep
            by_name[r["rarity"]] = keep
            keep["other_sources"] = others + [other]
        else:
            first.setdefault("other_sources", []).append(r)
    return out


def build(data):
    generic = next((s for s in data["sets"] if s["code"] == GENERIC), None)
    generic_star = next((r for r in (generic or {}).get("rarities", []) if r["rarity"] == "Starlight Rare"), None)
    sets = []
    for s in data["sets"]:
        entry = {k: s.get(k) for k in KEYS}
        rar = merge_duplicates(s.get("rarities", []))
        if generic_star and s["code"] != GENERIC and s.get("cards_per_pack") == 9 and s.get("packs_per_box") == 24:
            for r in rar:
                if r["rarity"] == "Starlight Rare" and r.get("per_pack") is None and r.get("per_box") is None:
                    r["other_sources"] = r.get("other_sources", []) + [
                        {k: r.get(k) for k in ("rarity", "per_pack", "per_box", "text", "source", "confirmed")}]
                    r.update(per_pack=generic_star["per_pack"], per_box=generic_star["per_box"],
                             text="Generic core-set estimate, no tally for this set: " + generic_star["text"],
                             source=generic_star["source"], confirmed=False, derived_from=GENERIC)
        entry["rarities"] = rar
        entry["notes"] = s.get("notes", "")
        if s["code"] in TCGCSV_GROUPS:
            entry["tcgcsv_group"] = TCGCSV_GROUPS[s["code"]]
        sets.append(entry)
    return {"checked": data.get("checked"), "built_from": "research/pull_rates.json",
            "notes": data.get("notes", ""), "sets": sets}


def render(built) -> bytes:
    return (json.dumps(built, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    new = render(build(json.loads(SRC.read_text(encoding="utf-8"))))
    if "--check" in argv:
        same = OUT.exists() and OUT.read_bytes() == new
        print("ygomath/pull_rates.json is up to date." if same else
              "ygomath/pull_rates.json is missing or older than research/pull_rates.json: run tools/build_pull_rates.py")
        return 0 if same else 1
    OUT.write_bytes(new)
    print("Wrote %s (%d products)." % (OUT, len(json.loads(new)["sets"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
