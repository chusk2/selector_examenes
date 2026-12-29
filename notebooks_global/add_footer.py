"""Añade un pie (año · examen · ejercicio) a las imágenes recortadas.

SOBRESCRIBE las imágenes originales. Haz una copia de seguridad antes
de la primera ejecución. Es seguro volver a ejecutarlo: las imágenes
que ya tienen pie se saltan (marcador guardado dentro del PNG).
Si se vuelven a recortar las imágenes, hay que ejecutarlo de nuevo.

Uso:
    python notebooks_global/add_footer.py
"""
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo

ROOT = Path("~/code/selector_examenes").expanduser()
CSV_PATH = ROOT / "CSV/classified_exercises_reviewed_global.csv"

FOOTER_KEY = "exercise_footer"   # marcador escrito dentro del PNG


def add_footer(img_path, text, pad=12, font_size=22):
    img = Image.open(img_path)
    if img.info.get(FOOTER_KEY):          # ya tiene pie -> saltar
        return False
    img = img.convert("RGB")
    font = ImageFont.load_default(size=font_size)
    h = font_size + 2 * pad
    out = Image.new("RGB", (img.width, img.height + h), "white")
    out.paste(img, (0, 0))
    d = ImageDraw.Draw(out)
    d.line([(0, img.height), (img.width, img.height)], fill="#999", width=1)
    d.text((pad, img.height + pad), text, fill="black", font=font)
    meta = PngInfo()
    meta.add_text(FOOTER_KEY, text)
    out.save(img_path, pnginfo=meta)      # sobrescribe el original
    return True


def main():
    df = pd.read_csv(CSV_PATH)
    unique = df.drop_duplicates(["subject", "year", "exam", "exercise_number"])
    stamped = skipped = missing = 0
    for _, r in unique.iterrows():
        src = ROOT / r.img_path
        if not src.exists():
            missing += 1
            continue
        text = (f"{r.year} · Examen {r.exam.replace('_', ' ')} · "
                f"Ejercicio {r.exercise_number}")
        if add_footer(src, text):
            stamped += 1
        else:
            skipped += 1

    print(f"stamped={stamped}  already_had_footer={skipped}  missing={missing}")


if __name__ == "__main__":
    main()
