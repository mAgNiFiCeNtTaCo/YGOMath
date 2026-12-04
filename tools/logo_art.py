"""Downloads the official art crops of a few iconic Yu-Gi-Oh! cards from YGOPRODeck for the app logo, and draws a
contact sheet to pick from.

    python tools\\logo_art.py ["Card name" ...]

The art is Konami's: it is saved under specs/logo/real/ (gitignored) and never goes into the public repo.
YGOPRODeck asks that pictures are downloaded and kept, not hot-linked; requests are spaced 300 ms apart.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "specs" / "logo" / "real"
UA = {"User-Agent": "YGOMath-logo-tool/1.0"}
CARDS = ["Dark Magician", "Blue-Eyes White Dragon", "Exodia the Forbidden One", "Dark Magician Girl",
         "Puzzle Reborn", "Millennium Revelation", "Golem that Guards the Millennium Treasures",
         "Millennium-Eyes Illusionist", "Millennium Ankh", "Black Luster Soldier", "Slifer the Sky Dragon",
         "Obelisk the Tormentor", "The Winged Dragon of Ra", "Pot of Greed"]


def get(url):
    time.sleep(0.3)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def main(names):
    OUT.mkdir(parents=True, exist_ok=True)
    got = []
    for name in names:
        dest = OUT / (name.replace(" ", "_").replace("/", "-") + ".jpg")
        if not dest.exists():
            try:
                info = json.loads(get("https://db.ygoprodeck.com/api/v7/cardinfo.php?name=" + urllib.parse.quote(name)))
                cid = info["data"][0]["card_images"][0]["id"]
                dest.write_bytes(get("https://images.ygoprodeck.com/images/cards_cropped/%d.jpg" % cid))
            except Exception as e:      # one missing card shouldn't stop the sheet
                print("skipped %s: %s" % (name, e))
                continue
        got.append((name, dest))
        print("ok", name)
    from PIL import Image, ImageDraw
    cols, cell = 5, 240
    rows = (len(got) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 26)), (12, 10, 20))
    d = ImageDraw.Draw(sheet)
    for k, (name, f) in enumerate(got):
        x, y = (k % cols) * cell, (k // cols) * (cell + 26)
        sheet.paste(Image.open(f).convert("RGB").resize((cell - 8, cell - 8)), (x + 4, y + 4))
        d.text((x + 6, y + cell - 2), "%d. %s" % (k + 1, name[:34]), fill=(255, 227, 154))
    sheet.save(OUT / "sheet.png")
    print("sheet:", OUT / "sheet.png")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or CARDS))
