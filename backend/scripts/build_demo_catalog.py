"""Build the 70-concept demo catalog manifest from the frontend pictogram index.

Reads frontend/public/assets/pictograms/index.json, applies the reviewed
multilingual metadata below, copies the chosen colour SVG into
backend/media/pictograms/, and writes a JSON array for scripts.import_symbols.

Image rule (hybrid): prefer a non-gendered file, else the "-boy" variant.
"""

import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "frontend/public/assets/pictograms/index.json"
SRC = ROOT / "frontend/public/assets/pictograms/colour"
DEST = ROOT / "backend/media/pictograms"
OUT = ROOT / "backend/demo_symbols.json"

CREATOR = "Kelma team"
LICENSE = "Kelma team original artwork — internal hackathon demo use"

# id -> (label_ar MSA, label_fr, label_en, keywords, category)
META: dict[str, tuple[str, str, str, list[str], str]] = {
    # Core communication
    "hello": ("مرحبا", "salut", "hello", ["hello", "hi", "greetings"], "core-communication"),
    "thank-you": ("شكرا", "merci", "thank you", ["thanks", "thank you"], "core-communication"),
    "yes": ("نعم", "oui", "yes", ["yes", "agree"], "core-communication"),
    "no": ("لا", "non", "no", ["no", "refuse"], "core-communication"),
    "stop": ("كفى", "stop", "stop / enough", ["stop", "enough", "finished"], "core-communication"),
    "confused": ("لا أفهم", "je ne comprends pas", "I don't understand", ["confused", "what", "don't understand"], "core-communication"),
    "what": ("ماذا", "quoi", "what", ["what", "question"], "core-communication"),
    "where": ("أين", "où", "where", ["where", "place"], "core-communication"),
    "want": ("أريد", "je veux", "I want", ["want", "need", "like"], "core-communication"),
    "dont-want": ("لا أريد", "je ne veux pas", "I don't want", ["don't want", "no", "refuse"], "core-communication"),
    "give": ("أعطني", "donne-moi", "give me", ["give", "hand over"], "core-communication"),
    "help": ("ساعدني", "aide-moi", "help me", ["help", "assist"], "core-communication"),
    "more": ("المزيد", "encore", "more", ["more", "again"], "core-communication"),
    "now": ("الآن", "maintenant", "now", ["now"], "core-communication"),
    "big": ("كبير", "grand", "big", ["big", "large"], "core-communication"),
    "small": ("صغير", "petit", "small", ["small", "little"], "core-communication"),
    "hot": ("ساخن", "chaud", "hot", ["hot", "warm"], "core-communication"),
    "cold": ("بارد", "froid", "cold", ["cold", "cool"], "core-communication"),
    "eat": ("آكل", "manger", "eat", ["eat", "hungry", "food"], "core-communication"),
    "drink": ("أشرب", "boire", "drink", ["drink", "thirsty"], "core-communication"),
    # Food and drinks
    "water": ("ماء", "eau", "water", ["water", "drink", "thirsty"], "food-drinks"),
    "milk": ("حليب", "lait", "milk", ["milk"], "food-drinks"),
    "juice": ("عصير", "jus", "juice", ["juice"], "food-drinks"),
    "tea": ("شاي", "thé", "tea", ["tea"], "food-drinks"),
    "bread": ("خبز", "pain", "bread", ["bread", "food"], "food-drinks"),
    "apple": ("تفاحة", "pomme", "apple", ["apple", "fruit"], "food-drinks"),
    "banana": ("موز", "banane", "banana", ["banana", "fruit"], "food-drinks"),
    "cheese": ("جبن", "fromage", "cheese", ["cheese"], "food-drinks"),
    "couscous": ("كسكس", "couscous", "couscous", ["couscous", "tunisian food"], "food-drinks"),
    "dates": ("تمر", "dattes", "dates", ["dates", "fruit"], "food-drinks"),
    # Emotions and needs
    "happy": ("سعيد", "heureux", "happy", ["happy", "glad"], "emotions-needs"),
    "sad": ("حزين", "triste", "sad", ["sad"], "emotions-needs"),
    "angry": ("غاضب", "en colère", "angry", ["angry", "mad"], "emotions-needs"),
    "upset": ("منزعج", "contrarié", "upset", ["upset", "angry", "annoyed", "worried"], "emotions-needs"),
    "scared": ("خائف", "effrayé", "scared", ["scared", "afraid"], "emotions-needs"),
    "tired": ("متعب", "fatigué", "tired", ["tired"], "emotions-needs"),
    "pain": ("ألم في البطن", "j'ai mal au ventre", "my tummy hurts", ["pain", "belly hurts"], "emotions-needs"),
    "hurt": ("يؤلمني", "ça fait mal", "it hurts", ["hurt", "pain"], "emotions-needs"),
    "sick": ("مريض", "malade", "sick", ["sick", "ill"], "emotions-needs"),
    "toilet": ("المرحاض", "toilettes", "toilet", ["toilet", "bathroom", "potty"], "emotions-needs"),
    # School and learning
    "school": ("مدرسة", "école", "school", ["school"], "school-learning"),
    "book": ("كتاب", "livre", "book", ["book", "read"], "school-learning"),
    "pen": ("قلم", "stylo", "pen", ["pen", "pencil"], "school-learning"),
    "crayons": ("ألوان", "crayons", "crayons", ["crayons", "colors", "drawing"], "school-learning"),
    "bag": ("حقيبة", "sac", "bag", ["bag", "schoolbag"], "school-learning"),
    "apron": ("مريلة", "tablier", "apron", ["apron"], "school-learning"),
    "draw": ("أرسم", "dessiner", "draw", ["draw", "painting"], "school-learning"),
    "puzzle": ("لغز", "puzzle", "puzzle", ["puzzle"], "school-learning"),
    "blocks": ("مكعبات", "cubes", "blocks", ["blocks", "building"], "school-learning"),
    "playdough": ("صلصال", "pâte à modeler", "playdough", ["playdough", "clay"], "school-learning"),
    # Daily activities
    "wake": ("أستيقظ", "se réveiller", "wake up", ["wake", "morning"], "daily-activities"),
    "wash": ("أغسل وجهي", "se laver le visage", "wash my face", ["wash", "face"], "daily-activities"),
    "brushteeth": ("أنظف أسناني", "se brosser les dents", "brush my teeth", ["teeth", "brush"], "daily-activities"),
    "washhands": ("أغسل يدي", "se laver les mains", "wash my hands", ["hands", "wash"], "daily-activities"),
    "shower": ("أستحم", "prendre une douche", "shower", ["shower", "bath"], "daily-activities"),
    "dress": ("ألبس ملابسي", "m'habiller", "get dressed", ["dress", "clothes"], "daily-activities"),
    "breakfast": ("أفطر", "petit-déjeuner", "breakfast", ["breakfast", "morning"], "daily-activities"),
    "goschool": ("أذهب إلى المدرسة", "aller à l'école", "go to school", ["school", "go"], "daily-activities"),
    "sleep": ("أنام", "dormir", "sleep", ["sleep", "bed", "tired"], "daily-activities"),
    "play": ("ألعب", "jouer", "play", ["play", "toy", "fun"], "daily-activities"),
    # People and places
    "mama": ("أمي", "maman", "mom", ["mom", "mother", "mama"], "people-places"),
    "baba": ("أبي", "papa", "dad", ["dad", "father"], "people-places"),
    "brother": ("أخي", "frère", "brother", ["brother"], "people-places"),
    "sister": ("أختي", "sœur", "sister", ["sister"], "people-places"),
    "grandma": ("جدتي", "grand-mère", "grandma", ["grandma", "granny"], "people-places"),
    "grandpa": ("جدي", "grand-père", "grandpa", ["grandpa"], "people-places"),
    "home": ("الدار", "maison", "home", ["home", "house"], "people-places"),
    "outside": ("برّا", "dehors", "outside", ["outside", "out"], "people-places"),
    "shop": ("حانوت", "magasin", "shop", ["shop", "store"], "people-places"),
    "sea": ("البحر", "mer", "sea", ["sea", "ocean", "beach"], "people-places"),
}

GENDERED = re.compile(r"-(boy|girl)$")


def pick_file(files: list[str]) -> str:
    neutral = [f for f in files if not GENDERED.search(f)]
    if neutral:
        return neutral[0]
    boys = [f for f in files if f.endswith("-boy")]
    return boys[0] if boys else files[0]


def main() -> None:
    entries = {e["id"]: e for e in json.loads(INDEX.read_text(encoding="utf-8"))}
    missing = set(META) - set(entries)
    if missing:
        raise SystemExit(f"Unknown ids in META: {sorted(missing)}")

    DEST.mkdir(parents=True, exist_ok=True)
    items = []
    for external_id, (label_ar, label_fr, label_en, keywords, category) in META.items():
        entry = entries[external_id]
        file = pick_file(entry["files"])
        src = SRC / f"{file}.svg"
        if not src.is_file():
            raise SystemExit(f"Missing artwork: {src}")
        shutil.copy2(src, DEST / f"{file}.svg")
        items.append(
            {
                "external_id": external_id,
                "label_derja": entry["derja"],
                "label_ar": label_ar,
                "label_fr": label_fr,
                "label_en": label_en,
                "keywords": [entry["derja"], *keywords],
                "category": category,
                "image_path": f"pictograms/{file}.svg",
                "creator": CREATOR,
                "license": LICENSE,
            }
        )

    OUT.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} symbols -> {OUT}")
    print(f"{len(list(DEST.glob('*.svg')))} images in {DEST}")


if __name__ == "__main__":
    main()
