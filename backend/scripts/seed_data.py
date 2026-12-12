"""Synthetic development data. Nothing here describes a real child.

Vocabulary: 24 everyday Tunisian Derja (aeb) words for a starter AAC board, in board order
(4 rows x 6 columns). Transliterations use the common Latin "Arabizi" chat spelling
(3 = ع, 7 = ح, 9 = ق). Spellings vary across regions; have a native speaker / SLP review
the list before showing it to children.

Pictograms: placeholders only. Each one is a Unicode emoji character rendered by the
device's own font. They are NOT from a licensed AAC symbol set, and no image URL is stored.
"""

PLACEHOLDER_SOURCE = "kelma-placeholder"
PLACEHOLDER_LICENSE = (
    "Placeholder: Unicode emoji rendered by the device font. Not from a licensed AAC "
    "symbol set; replace before production use."
)

# (text, transliteration, English gloss, category, pictogram slug, glyph, keywords)
DERJA_STARTER_WORDS: list[tuple[str, str, str, str, str, str, list[str]]] = [
    ("نحب", "n7eb", "I want", "core", "want", "🙋", ["want", "like"]),
    ("ما نحبش", "ma n7ebch", "I don't want", "core", "dont-want", "🙅", ["no", "refuse"]),
    ("إيه", "iyeh", "yes", "core", "yes", "✅", ["yes", "agree"]),
    ("لا", "le", "no", "core", "no", "❌", ["no"]),
    ("زيد", "zid", "more", "core", "more", "➕", ["more", "again"]),
    ("يزي", "yezzi", "enough / stop", "core", "stop", "✋", ["stop", "enough", "finished"]),
    ("عاوني", "3awenni", "help me", "core", "help", "🆘", ["help"]),
    ("شنوة", "chnowa", "what", "questions", "what", "❓", ["what", "question"]),
    ("وين", "win", "where", "questions", "where", "📍", ["where", "place"]),
    ("ماما", "mama", "mom", "people", "mom", "👩", ["mother", "mom"]),
    ("بابا", "baba", "dad", "people", "dad", "👨", ["father", "dad"]),
    ("ماء", "ma", "water", "food", "water", "💧", ["water", "drink", "thirsty"]),
    ("خبز", "khobz", "bread", "food", "bread", "🍞", ["bread", "food"]),
    ("ناكل", "nekel", "eat", "actions", "eat", "🍽️", ["eat", "hungry", "food"]),
    ("نشرب", "nochrob", "drink", "actions", "drink", "🥤", ["drink", "thirsty"]),
    ("نلعب", "nel3eb", "play", "actions", "play", "🧸", ["play", "toy"]),
    ("نرقد", "norgod", "sleep", "actions", "sleep", "😴", ["sleep", "tired", "bed"]),
    ("بيت الراحة", "bit er-ra7a", "toilet", "places", "toilet", "🚽", ["toilet", "bathroom"]),
    ("برّا", "barra", "outside / go out", "places", "outside", "🌳", ["outside", "out"]),
    ("فرحان", "fer7an", "happy", "feelings", "happy", "😀", ["happy", "glad"]),
    ("مقلق", "m9ale9", "upset", "feelings", "upset", "😠", ["upset", "angry", "annoyed"]),
    ("يوجعني", "youja3ni", "it hurts", "feelings", "hurt", "🤕", ["pain", "hurt", "sick"]),
    ("توّا", "taw", "now", "time", "now", "⏰", ["now"]),
    ("عيشك", "3aychek", "thank you", "social", "thank-you", "🙏", ["thanks", "thank you"]),
]

assert len(DERJA_STARTER_WORDS) == 24, "the starter board is 4 x 6"

ADAM = {
    "display_name": "Adam",
    "birth_year": 2019,
    "primary_language": "aeb",
    "communication_level": "emerging",
    "preferences": {"voice": "default", "grid": "4x6"},
    "notes": "Synthetic development profile. Not a real child.",
}

# (event_type, tile position or None, minutes after the base time, payload)
EXAMPLE_EVENTS: list[tuple[str, int | None, int, dict]] = [
    ("board_opened", None, 0, {}),
    ("tile_tap", 0, 1, {}),  # نحب  — I want
    ("tile_tap", 11, 1, {}),  # ماء  — water
    ("sentence_spoken", None, 2, {"text": "نحب ماء", "tiles": [0, 11]}),
    ("tile_tap", 15, 10, {}),  # نلعب — play
    ("tile_tap", 4, 11, {}),  # زيد  — more
    ("tile_tap", 23, 20, {}),  # عيشك — thank you
    ("board_closed", None, 25, {}),
]
