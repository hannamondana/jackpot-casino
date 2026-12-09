"""NFT gift market catalogue: names, animation keys, base prices and modifiers.

Prices are intentionally local-first: NetGram/Bot API does not expose a stable
public market feed, so the catalogue ships with baseline star values and can be
overridden through ``gift_prices.json`` (see ``GIFT_PRICES_FILE``) or the admin
endpoint ``POST /api/admin/gift-prices``.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

GIFT_PRICES_FILE = Path(
    os.getenv("GIFT_PRICES_FILE", str(Path(__file__).with_name("gift_prices.json")))
)
DEFAULT_PRICE = 100

# Telegram gift name -> baseline sale value in stars. Values are baseline
# market approximations; rare backdrop/model attributes add modifiers below.
BASE_PRICES: dict[str, int] = {
    "Bear": 500,
    "Toy Bear": 700,
    "Scared Cat": 25000,
    "Durov Cap": 18000,
    "WestSide Sign": 22000,
    "Evil Eye": 3500,
    "Myth Mask": 6000,
    "Sakura Flower": 2800,
    "New Year's Bear": 9000,
    "Polar Bear": 7500,
    "Clown Bear": 6500,
    "Easter Bear": 7000,
    "Irish Bear": 6800,
    "Zombie Bear": 8000,
    "Astral Shard": 30000,
    "Ion Gem": 28000,
    "Swiss Watch": 24000,
    "Love Potion": 5200,
    "Snoop Cigar": 12000,
    "Light Sword": 26000,
    "Swag Bag": 15000,
    "Ginger Cookie": 4200,
    "Mad Pumpkin": 3300,
    "I love you": 4500,
    "Homemade Cake": 2600,
    "Mousse Cake": 2400,
    "Crystal Ball": 18000,
    "Gem Signet": 16000,
    "Flying Broom": 3000,
    "Jack in the Box": 3200,
    "Tama Gadget": 2800,
    "Instant Ramen": 900,
    "Peach": 800,
    "Snake Box": 1500,
    "Plush Pepe": 5000,
    "Snoop Dogg": 20000,
    "SnoopDogg Car": 26000,
    "Durov's Coat": 22000,
    "Durov's Boots": 14000,
    "Durov Glasses": 11000,
    "Durov's Figurine": 18000,
    "Liberty Figure": 9000,
    "Heroic Helmet": 7000,
    "Timeless Book": 6500,
    "Lush Bouquet": 3800,
    "Eternal Rose": 4200,
    "Roses": 3600,
    "Pretty Posy": 3000,
    "Spring Basket": 3200,
    "Valentine Box": 3400,
    "Cookie Heart": 2800,
    "Berry Box": 2600,
    "Bunny Muffin": 2400,
    "Jelly Bunny": 2200,
    "Jolly Chimp": 2100,
    "Kissed Frog": 1900,
    "Mood Pack": 1700,
    "Money Pot": 1600,
    "Magic Potion": 1500,
    "Genie Lamp": 1400,
    "Hex Pot": 1300,
    "Restless Jar": 1200,
    "Vice Cream": 1100,
    "Ice Cream Bar": 1000,
    "Whip Cupcake": 950,
    "Happy Brownie": 900,
    "Coconut": 850,
    "Pool Float": 800,
    "Snow Globe": 750,
    "Desk Calendar": 700,
    "Star Notepad": 650,
    "Input Key": 600,
    "Redo": 550,
    "Sharp Tongue": 500,
    "Nail Bracelet": 500,
    "Bow Tie": 450,
    "Party Sparkler": 400,
    "Fresh Socks": 350,
    "Snow Mittens": 350,
    "Xmas Stocking": 350,
    "Santa Hat": 350,
    "Jester Hat": 350,
    "Witch Hat": 350,
    "B-day Candle": 300,
    "Eternal Candle": 300,
    "Love Candle": 300,
    "Clover Pin": 300,
    "Hanging Star": 300,
    "Faith Amulet": 300,
    "Lucky Locket": 300,
    "Heart Locket": 300,
    "Signet Ring": 300,
    "Diamond Ring": 300,
    "Moon Pendant": 300,
    "Neko Helmet": 300,
    "Sky Stilettos": 300,
    "Mighty Arm": 300,
    "Voodoo Doll": 300,
    "Trojan Horse": 300,
    "Coffin": 300,
    "Grave Stone": 300,
    "Spy Agaric": 300,
    "Skull Flower": 300,
    "Electric Skull": 300,
    "Chill Flame": 300,
    "Holiday Drink": 300,
    "Record Player": 300,
    "Dove Of Peace": 300,
    "Sandcastle": 300,
    "Lunar Snake": 300,
    "Pet Snake": 300,
    "1 May": 250,
    "9 May Star": 250,
    "Algorithm Cup": 250,
    "Intelligence Cup": 250,
    "Oscar": 250,
    "Victory Medal": 250,
    "UFC коробка": 5000,
}

BACKDROP_MODIFIERS = {
    "black": 5000,
    "gold": 3000,
    "golden": 3000,
    "diamond": 2500,
    "crystal": 2500,
    "ruby": 2000,
    "emerald": 2000,
    "sapphire": 1800,
    "blue": 1000,
    "red": 1000,
    "green": 1000,
    "pink": 500,
    "purple": 500,
}
MODEL_MODIFIERS = {
    "darksaber": 4000,
    "dark saber": 4000,
    "gold": 3000,
    "diamond": 2500,
    "crystal": 2500,
    "ruby": 2000,
    "emerald": 2000,
    "legendary": 1500,
    "mythic": 1500,
}
PATTERN_MODIFIERS = {
    "gold": 1200,
    "diamond": 1000,
    "crystal": 1000,
    "ruby": 800,
    "emerald": 800,
}


def slugify(value: str) -> str:
    value = unicodedata.normalize("NFKC", value or "").strip().lower()
    value = re.sub(r"[^\w\-]+", "-", value, flags=re.UNICODE)
    return value.strip("-") or "gift"


def _load_overrides() -> dict[str, Any]:
    try:
        if GIFT_PRICES_FILE.is_file():
            data = json.loads(GIFT_PRICES_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        return {}
    return {}


def save_overrides(overrides: dict[str, Any]) -> None:
    GIFT_PRICES_FILE.parent.mkdir(parents=True, exist_ok=True)
    GIFT_PRICES_FILE.write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding="utf-8")


def _override_for(name: str) -> dict[str, Any] | None:
    overrides = _load_overrides()
    key = name.strip().lower()
    for candidate, value in overrides.items():
        if str(candidate).strip().lower() == key and isinstance(value, dict):
            return value
    return None


_PRICE_INDEX = {name.lower(): name for name in BASE_PRICES}


def normalize_gift_name(raw: str | None) -> str:
    """Map a gift id/slug/emoji-ish string onto a catalogue name when possible."""
    clean = (raw or "").strip()
    if not clean:
        return ""
    variants = [
        clean,
        clean.replace("_", " ").replace("-", " "),
        clean.replace("_", " ").replace("-", " ").title(),
        clean.title(),
    ]
    for variant in variants:
        canonical = _PRICE_INDEX.get(variant.strip().lower())
        if canonical:
            return canonical
    pretty = clean.replace("_", " ").replace("-", " ").strip()
    if re.search(r"[A-Za-zА-Яа-я]", pretty):
        return " ".join(word if word.isupper() else word.capitalize() for word in pretty.split())
    return clean


def _field(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def attributes_from_unique_gift(gift: Any) -> list[dict[str, Any]]:
    """Convert a NetGram ``UniqueGift`` model/symbol/backdrop into price modifiers."""
    attributes: list[dict[str, Any]] = []
    for kind in ("model", "symbol", "backdrop"):
        part = _field(gift, kind)
        name = _field(part, "name")
        if name:
            attributes.append({"type": kind, "name": str(name)})
    return attributes


def gift_meta(name: str) -> dict[str, Any]:
    clean = normalize_gift_name(name) or "Gift"
    override = _override_for(clean) or {}
    return {
        "name": clean,
        "label": str(override.get("label") or clean),
        "art": str(override.get("art") or slugify(clean)),
        "tier": str(override.get("tier") or "rare"),
        "base_price": int(override.get("base_price") or BASE_PRICES.get(clean, DEFAULT_PRICE)),
    }


def _attribute_name(attr: Any) -> tuple[str, str]:
    if isinstance(attr, dict):
        attr_type = str(attr.get("type") or attr.get("attribute_type") or "").lower()
        name = str(attr.get("name") or "").strip()
        return attr_type, name
    attr_type = str(getattr(attr, "type", "") or getattr(attr, "attribute_type", "") or "").lower()
    name = str(getattr(attr, "name", "") or "").strip()
    return attr_type, name


def attribute_modifiers(attributes: Any) -> dict[str, int]:
    modifiers = {"backdrop": 0, "model": 0, "pattern": 0, "other": 0}
    if not attributes:
        return modifiers
    if isinstance(attributes, dict):
        attributes = attributes.get("items") or attributes.get("attributes") or []
    for attr in attributes:
        attr_type, name = _attribute_name(attr)
        lowered = name.lower()
        bucket = "other"
        if "backdrop" in attr_type or "backdrop" in lowered:
            bucket = "backdrop"
        elif "model" in attr_type or "model" in lowered:
            bucket = "model"
        elif "pattern" in attr_type or "pattern" in lowered:
            bucket = "pattern"
        table = {"backdrop": BACKDROP_MODIFIERS, "model": MODEL_MODIFIERS, "pattern": PATTERN_MODIFIERS}.get(bucket, {})
        for key, value in table.items():
            if key in lowered:
                modifiers[bucket] += value
                break
    return modifiers


def price_for_gift(name: str, attributes: Any = None) -> dict[str, Any]:
    meta = gift_meta(name)
    modifiers = attribute_modifiers(attributes)
    total = int(meta["base_price"]) + sum(modifiers.values())
    return {
        **meta,
        "price": max(1, total),
        "modifiers": modifiers,
        "modifier_total": sum(modifiers.values()),
    }


def public_catalog() -> list[dict[str, Any]]:
    names = sorted(set(BASE_PRICES) | set(_load_overrides()))
    return [gift_meta(name) for name in names]
