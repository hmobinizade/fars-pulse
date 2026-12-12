"""Categories discovered from the public farsnews.ir homepage navigation."""

from __future__ import annotations

from .models import Category

ORIGIN = "https://farsnews.ir"

# Discovered from homepage <a href="/{slug}/showcase"> labels, 12 Dec 2026.
CATEGORIES: tuple[Category, ...] = (
    Category(slug="politics", name_fa="سیاست", name_en="Politics", url=f"{ORIGIN}/politics/showcase"),
    Category(slug="economy", name_fa="اقتصاد", name_en="Economy", url=f"{ORIGIN}/economy/showcase"),
    Category(slug="world", name_fa="بین الملل", name_en="World", url=f"{ORIGIN}/world/showcase"),
    Category(slug="social", name_fa="جامعه", name_en="Society", url=f"{ORIGIN}/social/showcase"),
    Category(slug="Sports", name_fa="ورزش", name_en="Sports", url=f"{ORIGIN}/Sports/showcase"),
    Category(slug="culture", name_fa="فرهنگ", name_en="Culture", url=f"{ORIGIN}/culture/showcase"),
    Category(slug="ScientificAcademic", name_fa="علم و پیشرفت", name_en="Science", url=f"{ORIGIN}/ScientificAcademic/showcase"),
    Category(slug="ArtsandMedia", name_fa="هنر و رسانه", name_en="Arts and media", url=f"{ORIGIN}/ArtsandMedia/showcase"),
    Category(slug="Provinces", name_fa="استان‌ها", name_en="Provinces", url=f"{ORIGIN}/Provinces/showcase"),
    Category(slug="Photo", name_fa="عکس", name_en="Photo", url=f"{ORIGIN}/Photo/showcase"),
    Category(slug="Multimedia", name_fa="فیلم", name_en="Video", url=f"{ORIGIN}/Multimedia/showcase"),
    Category(slug="University_and_Seminary", name_fa="حوزه و دانشگاه", name_en="University and seminary", url=f"{ORIGIN}/University_and_Seminary/showcase"),
    Category(slug="Fars_Plus", name_fa="فارس پلاس", name_en="Fars Plus", url=f"{ORIGIN}/Fars_Plus/showcase"),
    Category(slug="Life_Fars", name_fa="فارس زندگی", name_en="Life", url=f"{ORIGIN}/Life_Fars/showcase"),
    Category(slug="Tavana", name_fa="توانا", name_en="Tavana", url=f"{ORIGIN}/Tavana/showcase"),
    Category(slug="Faculty_Farsnews", name_fa="دانشکده رسانه فارس", name_en="Fars media faculty", url=f"{ORIGIN}/Faculty_Farsnews/showcase"),
    Category(slug="Book_Farsnews", name_fa="انتشارات خبرگزاری فارس", name_en="Fars publications", url=f"{ORIGIN}/Book_Farsnews/showcase"),
    Category(slug="nojavan", name_fa="نوجوان", name_en="Youth", url=f"{ORIGIN}/nojavan/showcase"),
    Category(slug="Thought_Culture", name_fa="اندیشه", name_en="Thought", url=f"{ORIGIN}/Thought_Culture/showcase"),
    Category(slug="Women", name_fa="زنان", name_en="Women", url=f"{ORIGIN}/Women/showcase"),
    Category(slug="Commerce", name_fa="بازرگانی", name_en="Commerce", url=f"{ORIGIN}/Commerce/showcase"),
    Category(slug="My_Farsnews", name_fa="اخبار فارس من", name_en="Fars Mine", url=f"{ORIGIN}/My_Farsnews/showcase"),
    Category(slug="News_Reflec", name_fa="انعکاس", name_en="Reflection", url=f"{ORIGIN}/News_Reflec/showcase"),
)

_BY_SLUG = {c.slug.lower(): c for c in CATEGORIES}
_BY_NAME_FA = {c.name_fa.replace("‌", " ").strip(): c for c in CATEGORIES}
_BY_NAME_EN = {c.name_en.lower(): c for c in CATEGORIES if c.name_en}


def list_categories() -> list[Category]:
    return list(CATEGORIES)


def resolve_category(value: str) -> Category | None:
    raw = (value or "").strip()
    if not raw:
        return None
    key = raw.lower().rstrip("/")
    if key.startswith("http"):
        key = key.split("farsnews.ir/", 1)[-1]
    key = key.replace("/showcase", "").strip("/")
    if key.lower() in _BY_SLUG:
        return _BY_SLUG[key.lower()]
    folded = raw.replace("‌", " ").strip()
    if folded in _BY_NAME_FA:
        return _BY_NAME_FA[folded]
    if raw.lower() in _BY_NAME_EN:
        return _BY_NAME_EN[raw.lower()]
    return None
