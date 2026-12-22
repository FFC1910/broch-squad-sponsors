"""Build the Squad Sponsors graphic and data file from sponsors.ods.

    python build.py            -> output/squad-sponsors.png + output/sponsors.json
    python build.py --check    -> read and check the spreadsheet only
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

HERE = Path(__file__).parent
ASSETS = HERE / "assets"

# ---- Things you may want to change ----------------------------------------
TITLE = "SQUAD SPONSORS"
PRICE = "£100 + VAT"
CONTACT = "finlay.noble@fraserburghfc.co.uk"
# ---------------------------------------------------------------------------

W, H = 1350, 1080
WHITE, GREY, RED, BLACK = (255, 255, 255), (150, 152, 156), (214, 32, 39), (8, 8, 8)
LEFT, RIGHT = 36, W - 36
COL_HOME, COL_AWAY = 372, 846
TABLE_TOP, TABLE_BOTTOM = 142, 984

T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
X = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"


class SheetError(Exception):
    pass


def read_rows(path):
    """Yield (row number, [cell text, ...]) for each non-empty row of the first sheet."""
    with zipfile.ZipFile(path) as z:
        sheet = next(ET.fromstring(z.read("content.xml")).iter(T + "table"))
    number = 1
    for row in sheet.iter(T + "table-row"):
        cells = []
        for cell in row:
            if cell.tag not in (T + "table-cell", T + "covered-table-cell"):
                continue
            text = " ".join("".join(p.itertext()) for p in cell.findall(X + "p"))
            repeat = int(cell.get(T + "number-columns-repeated", "1"))
            cells += [" ".join(text.split())] * min(repeat, 50)
        repeat = int(row.get(T + "number-rows-repeated", "1"))
        if any(cells):
            for i in range(min(repeat, 100)):
                yield number + i, cells
        number += repeat


def is_available(text):
    return text.strip().lower() in ("", "available", "tbc", "n/a", "-")


def load(path):
    """Return (data, warnings). Sections are found by their heading text."""
    players, staff, warnings = [], [], []
    section = name_col = None
    for number, cells in read_rows(path):
        cells = cells + [""] * 5
        lower = [c.lower() for c in cells]
        if "player" in lower:
            section, name_col = "players", lower.index("player")
            if lower[name_col + 1:name_col + 3] != ["home sponsor", "away sponsor"]:
                raise SheetError(f"Row {number}: expected 'Home Sponsor' then 'Away Sponsor' after 'Player'.")
            continue
        if "backroom staff" in lower:
            section, name_col = "staff", lower.index("backroom staff")
            continue
        if section is None:
            continue
        name, first, second = cells[name_col:name_col + 3]
        if not name:
            warnings.append(f"Row {number}: has text but no name, so it was skipped.")
            continue
        columns = {"home": first, "away": second} if section == "players" else {"sponsor": first}
        for label, value in columns.items():
            if not value:
                warnings.append(f"Row {number}: {name} has a blank {label} sponsor; shown as available.")
        entry = {"name": name, **{k: None if is_available(v) else v for k, v in columns.items()}}
        (players if section == "players" else staff).append(entry)
    if not players:
        raise SheetError("No players found. The first sheet needs a row headed Player / Home Sponsor / Away Sponsor.")
    seen = set()
    for person in players + staff:
        key = person["name"].lower()
        if key in seen:
            raise SheetError(f"{person['name']} is listed twice.")
        seen.add(key)
    return {"players": players, "staff": staff}, warnings


def count_available(data):
    return sum(v is None for p in data["players"] + data["staff"] for v in p.values())


def font(size, heavy=False):
    if heavy:
        return ImageFont.truetype(str(ASSETS / "Montserrat-ExtraBold.ttf"), size)
    f = ImageFont.truetype(str(ASSETS / "Montserrat-Variable.ttf"), size)
    f.set_variation_by_axes([600])
    return f


def fitted(draw, text, max_width, size, heavy=False):
    """Shrink long names to fit; never cut them short."""
    while size > 9 and draw.textlength(text, font=font(size, heavy)) > max_width:
        size -= 1
    return font(size, heavy)


def glow(canvas, name, xy, height, floor=60):
    """Lay white-on-black artwork over the dark background without its box."""
    art = Image.open(ASSETS / name).convert("RGB").point(lambda v: min(255, max(0, int((v - floor) * 255 / (235 - floor)))))
    art = art.resize((round(art.width * height / art.height), height), Image.LANCZOS)
    x = xy[0] if xy[0] >= 0 else W + xy[0] - art.width
    box = (x, xy[1], x + art.width, xy[1] + height)
    canvas.paste(ImageChops.lighter(canvas.crop(box), art), box)


def render(data):
    img = Image.open(ASSETS / "background.png").convert("RGB").resize((W, H))
    img = Image.blend(img, Image.new("RGB", (W, H), BLACK), 0.15)
    glow(img, "badge.png", (LEFT, 14), 114, 45)
    glow(img, "main_sponsor.png", (-LEFT, 994), 72)
    d = ImageDraw.Draw(img)

    d.text((156, 62), TITLE, font=font(56, True), fill=WHITE, anchor="lm")
    d.text((158, 108), "Fraserburgh FC players and backroom staff", font=font(20), fill=GREY, anchor="lm")
    free = count_available(data)
    if free:
        d.rounded_rectangle((RIGHT - 330, 30, RIGHT, 118), 12, fill=RED)
        d.text((RIGHT - 165, 60), f"{free} SPONSORSHIP{'S' if free != 1 else ''}", font=font(25, True), fill=WHITE, anchor="mm")
        d.text((RIGHT - 165, 92), f"AVAILABLE  |  {PRICE}", font=font(20, True), fill=WHITE, anchor="mm")

    staff_rows = (len(data["staff"]) + 1) // 2
    head, gap = 32, 12 if staff_rows else 0
    fixed = head + (head + gap if staff_rows else 0)
    row = min(36, (TABLE_BOTTOM - TABLE_TOP - fixed) / (len(data["players"]) + staff_rows))
    size = max(10, min(20, int(row * 0.66)))

    def heading(y, x0, x1, text, fill, ink):
        d.rectangle((x0, y, x1, y + head - 1), fill=fill)
        d.text((x0 + 12, y + head / 2), text, font=font(18, True), fill=ink, anchor="lm")

    def cell(x0, x1, y, text, heavy=False):
        f = fitted(d, text or "AVAILABLE", x1 - x0 - 20, size, heavy or text is None)
        if text is None:
            wide = d.textlength("AVAILABLE", font=f)
            d.rounded_rectangle((x0 + 8, y + 3, x0 + 28 + wide, y + row - 4), 6, fill=RED)
            d.text((x0 + 18, y + row / 2), "AVAILABLE", font=f, fill=WHITE, anchor="lm")
        else:
            d.text((x0 + 12, y + row / 2), text, font=f, fill=WHITE, anchor="lm")

    def stripe(i, y, x0=LEFT, x1=RIGHT):
        d.rectangle((x0, y, x1, y + row - 1), fill=(30, 33, 38) if i % 2 else (18, 20, 23))

    y = TABLE_TOP
    heading(y, LEFT, COL_HOME, "PLAYER", WHITE, BLACK)
    heading(y, COL_HOME, COL_AWAY, "HOME SPONSOR", WHITE, BLACK)
    heading(y, COL_AWAY, RIGHT, "AWAY SPONSOR", RED, WHITE)
    y += head
    for i, p in enumerate(data["players"]):
        stripe(i, y)
        cell(LEFT, COL_HOME, y, p["name"], True)
        cell(COL_HOME, COL_AWAY, y, p["home"])
        cell(COL_AWAY, RIGHT, y, p["away"])
        y += row

    if staff_rows:
        y += gap
        heading(y, LEFT, RIGHT, "BACKROOM STAFF", WHITE, BLACK)
        y += head
        mid = W // 2
        for i, p in enumerate(data["staff"]):
            col, line = divmod(i, staff_rows)
            x0, x1 = (LEFT, mid) if col == 0 else (mid, RIGHT)
            ry = y + line * row
            stripe(line, ry, x0, x1)
            cell(x0, x0 + 256, ry, p["name"], True)
            cell(x0 + 256, x1, ry, p["sponsor"])

    d.text((LEFT, 1016), "TO SPONSOR A PLAYER OR COACH", font=font(20, True), fill=WHITE, anchor="lm")
    d.text((LEFT, 1046), CONTACT, font=font(22), fill=WHITE, anchor="lm")
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", type=Path, default=HERE / "sponsors.ods")
    ap.add_argument("--out", type=Path, default=HERE / "output")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    try:
        data, warnings = load(args.sheet)
    except (SheetError, zipfile.BadZipFile, OSError, KeyError) as e:
        sys.exit(f"ERROR: could not use {args.sheet.name}: {e}")

    print(f"{len(data['players'])} players, {len(data['staff'])} staff, {count_available(data)} available")
    for w in warnings:
        print("CHECK:", w)
    json_path = args.out / "sponsors.json"
    if json_path.exists():
        old = json.loads(json_path.read_text(encoding="utf-8"))
        before = {p["name"]: p for g in ("players", "staff") for p in old[g]}
        after = {p["name"]: p for g in ("players", "staff") for p in data[g]}
        for name in sorted(before.keys() | after.keys()):
            if name not in after:
                print("REMOVED:", name)
            elif name not in before:
                print("ADDED:", name)
            else:
                for k, v in after[name].items():
                    if v != before[name].get(k):
                        print(f"CHANGED: {name} {k}: {before[name].get(k) or 'Available'} -> {v or 'Available'}")
    if args.check:
        return
    args.out.mkdir(parents=True, exist_ok=True)
    render(data).save(args.out / "squad-sponsors.png")
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Saved", args.out / "squad-sponsors.png")


if __name__ == "__main__":
    main()
