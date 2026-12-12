"""Deterministic synthetic provider responses for the five-word vertical slice."""

import io

from PIL import Image, ImageDraw

from app.core.config import settings
from app.services import speech_service

WORDS = ["دائرة", "مربّع", "مثلّث", "نجمة", "قلب"]
GLOSSES = ["circle", "square", "triangle", "star", "heart"]


class Shapes:
    def __init__(self):
        self.calls = []
        self.draws = []

    async def select(self, tools, data):
        return [{"name": "search_pictograms", "args": {"query": "shapes"}}]

    async def generate(self, schema, instruction, data):
        name = schema.__name__
        self.calls.append(name)
        if name == "Plan":
            return schema(
                objective="نتعلّم الأشكال",
                words=WORDS,
                tasks=["vocabulary", "story", "exercise"],
                decision_summary="Choose a shape",
            )
        if name == "Words":
            return schema(
                items=[
                    {
                        "label": w,
                        "spoken": w,
                        "arabic": w,
                        "french": f,
                        "english": g,
                        "category": "other",
                        "symbol": g,
                        "reason": "shape",
                    }
                    for w, g, f in zip(
                        WORDS,
                        GLOSSES,
                        ["cercle", "carré", "triangle", "étoile", "coeur"],
                        strict=True,
                    )
                ]
            )
        if name == "Visuals":
            return schema(
                items=[{"label": w["label"], "description": w["english"]} for w in data["words"]]
            )
        if name == "Story":
            return schema(
                title="نرسم",
                pages=[
                    {"text": t, "narration": t, "word": w}
                    for w, t in zip(WORDS[-2:], ["نرسم نجمة", "نرسم قلب"], strict=True)
                ],
            )
        assert name == "Match"
        return schema(
            instruction="وين القلب؟", target=WORDS[-1], choices=WORDS[-2:], correct_choice_index=1
        )

    async def draw(self, prompt):
        self.draws.append(prompt)
        im = Image.new("RGB", (256, 256), "white")
        pen = ImageDraw.Draw(im)
        if prompt.endswith("circle"):
            pen.ellipse((28, 28, 228, 228), fill="blue")
        elif prompt.endswith("square"):
            pen.rectangle((28, 28, 228, 228), fill="green")
        elif prompt.endswith("triangle"):
            pen.polygon([(128, 20), (230, 220), (26, 220)], fill="purple")
        elif prompt.endswith("star"):
            pen.polygon(
                [
                    (128, 10),
                    (160, 94),
                    (245, 94),
                    (178, 150),
                    (205, 239),
                    (128, 180),
                    (51, 239),
                    (78, 150),
                    (11, 94),
                    (96, 94),
                ],
                fill="orange",
            )
        else:
            pen.polygon([(28, 102), (228, 102), (128, 230)], fill="red")
            for x in (28, 128):
                pen.ellipse((x, 40, x + 100, 155), fill="red")
        out = io.BytesIO()
        im.save(out, "PNG")
        return out.getvalue(), "cloudflare", settings.IMAGE_MODEL


async def speech(text, voice=None, **kwargs):
    key = speech_service.cache_key(text, voice)
    speech_service.write(speech_service.path_for(key), b"ID3synthetic")
    return key
