"""Dev-only generator for seed/items.json (run: python seed/make_seed.py).

Makes 12 fake items with tiny generated placeholder images (no downloads).
Every image is drawn here and says SAMPLE. Needs Pillow (requirements-dev.txt).
"""

import base64
import io
import json
from pathlib import Path

from PIL import Image, ImageDraw

COLORS = {
    "black": (40, 40, 40),
    "silver": (170, 175, 185),
    "white": (235, 235, 235),
    "red": (190, 50, 50),
    "green": (50, 140, 80),
    "blue": (50, 90, 190),
    "brown": (120, 80, 50),
    "grey": (110, 110, 110),
}

# lat/lng: a made-up campus near (12.9716, 77.5946). hours_ago keeps events inside 5 days.
PLACES = {
    "Central Library": (12.9722, 77.5940),
    "Main Cafeteria": (12.9709, 77.5953),
    "Engineering Block": (12.9731, 77.5961),
    "Sports Complex": (12.9698, 77.5929),
    "Bus Stop Gate 2": (12.9741, 77.5948),
    "Auditorium": (12.9715, 77.5972),
}

# (kind, title, description, category, color, brand, distinguishing, place, hours_ago, hidden)
ITEMS = [
    (
        "lost",
        "Black leather wallet",
        "Black leather bifold wallet, lost after lunch.",
        "wallet",
        "black",
        "none",
        ["worn corners"],
        "Main Cafeteria",
        100,
        "A folded photo of a golden retriever sits behind the card slot.",
    ),
    (
        "found",
        "Black wallet found near tables",
        "Black leather wallet found on a cafeteria table.",
        "wallet",
        "black",
        "none",
        ["worn corners"],
        "Main Cafeteria",
        98,
        "A folded photo of a golden retriever sits behind the card slot.",
    ),
    (
        "lost",
        "Silver phone with cracked corner",
        "Silver smartphone in a clear case, top-right corner of the screen is cracked.",
        "phone",
        "silver",
        "unknown",
        ["cracked corner", "clear case"],
        "Central Library",
        70,
        "Lock screen text reads 'Call Meera'.",
    ),
    (
        "found",
        "Phone found on library stairs",
        "Silver phone, clear case, crack in one screen corner. Found on the stairs.",
        "phone",
        "silver",
        "unknown",
        ["cracked corner", "clear case"],
        "Central Library",
        66,
        "Lock screen text reads 'Call Meera'.",
    ),
    (
        "lost",
        "White earbuds in charging case",
        "White wireless earbuds in a small white case.",
        "earbuds",
        "white",
        "unknown",
        ["blue sticker on case"],
        "Sports Complex",
        45,
        "A tiny blue star sticker is under the case lid.",
    ),
    (
        "found",
        "Earbuds case at the gym bench",
        "White earbuds case left on a bench near the courts.",
        "earbuds",
        "white",
        "unknown",
        ["sticker inside lid"],
        "Sports Complex",
        40,
        "A tiny blue star sticker is under the case lid.",
    ),
    (
        "lost",
        "Keys with red tag",
        "Three keys on a ring with a red plastic tag.",
        "keys",
        "red",
        "none",
        ["red tag", "three keys"],
        "Engineering Block",
        30,
        "The tag has the number 14 scratched into the back.",
    ),
    (
        "found",
        "Keys with green tag",
        "Two keys on a ring with a green tag, found near the labs.",
        "keys",
        "green",
        "none",
        ["green tag", "two keys"],
        "Engineering Block",
        26,
        "A small brass padlock key is on the ring.",
    ),
    (
        "lost",
        "Student ID card (sample name)",
        "Plastic student ID card in a blue lanyard. Fake sample card.",
        "ID card",
        "blue",
        "none",
        ["blue lanyard"],
        "Bus Stop Gate 2",
        20,
        "The back has a pencil doodle of a cat.",
    ),
    (
        "lost",
        "Black folding umbrella",
        "Compact black folding umbrella with a wooden handle.",
        "umbrella",
        "black",
        "none",
        ["wooden handle"],
        "Auditorium",
        12,
        "A red thread is tied around the handle.",
    ),
    (
        "found",
        "Laptop charger",
        "Grey laptop charger with a long cable, found in a lecture hall.",
        "laptop charger",
        "grey",
        "unknown",
        ["cable wrapped in tape"],
        "Auditorium",
        8,
        "Initials 'RK' are marked on the brick in marker.",
    ),
    (
        "found",
        "Steel water bottle",
        "Silver steel water bottle with a dented base.",
        "water bottle",
        "silver",
        "none",
        ["dented base"],
        "Central Library",
        4,
        "A sticker of a mountain is under the bottle.",
    ),
]


def make_image(category: str, color: str) -> str:
    img = Image.new("RGB", (160, 120), COLORS["white"])
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((30, 25, 130, 85), 10, fill=COLORS[color], outline=(0, 0, 0), width=2)
    d.text((8, 92), f"SAMPLE {category}", fill=(0, 0, 0))
    d.text((8, 104), "generated placeholder", fill=(60, 60, 60))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=60)
    return base64.b64encode(buf.getvalue()).decode()


def build() -> list[dict]:
    rows = []
    for kind, title, desc, cat, color, brand, dist, place, hours, hidden in ITEMS:
        lat, lng = PLACES[place]
        rows.append(
            {
                "kind": kind,
                "title": title,
                "description": desc,
                "category": cat,
                "attributes": {"color": color, "brand": brand, "distinguishing": dist},
                "location_text": place,
                "lat": lat,
                "lng": lng,
                "hours_ago": hours,
                "hidden_details": hidden,
                "image_mime": "image/jpeg",
                "image_b64": make_image(cat, color),
            }
        )
    return rows


if __name__ == "__main__":
    out = Path(__file__).with_name("items.json")
    out.write_text(json.dumps(build(), indent=1), encoding="utf-8")
    print(out.stat().st_size, "bytes")
