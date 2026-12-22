"""Try the built-in photo reader on a made-up printed page (no real business papers).

Needs: pip install rapidocr onnxruntime pillow, and three Noto fonts in the folder given
as the first argument (NotoSans-Regular.ttf, NotoSansSC-Regular.otf, NotoSansTamil-Regular.ttf).
Prints what was read per language and exits 1 if a language's key words are missing.
Run by .github/workflows/checks.yml (job "reader").
"""

import importlib.util
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "apps" / "sme_core" / "sme_core"
spec = importlib.util.spec_from_file_location("ocr_builtin", ROOT / "ocr_builtin.py")
ocr_builtin = importlib.util.module_from_spec(spec)
sys.modules["ocr_builtin"] = ocr_builtin
spec.loader.exec_module(ocr_builtin)

PAGE = [
    (
        "en",
        "NotoSans-Regular.ttf",
        "Delivery Order DO-1738   Qty 17 kg",
        ["Delivery", "1738", "17"],
    ),
    (
        "ms",
        "NotoSans-Regular.ttf",
        "Tarikh: 22 Disember 2026   Ayam 25 kotak",
        ["Tarikh", "Ayam", "25"],
    ),
    ("zh", "NotoSansSC-Regular.otf", "鸡肉 20 公斤   猪肉 35 箱", ["鸡肉", "20", "35"]),
    (
        "ta",
        "NotoSansTamil-Regular.ttf",
        "நன்றி வணக்கம்   அளவு 25",
        ["நன்றி", "வணக்கம்", "25"],
    ),
]


def main(fonts: Path) -> int:
    image = Image.new("RGB", (900, 520), "white")
    draw = ImageDraw.Draw(image)
    for i, (_, font, text, _) in enumerate(PAGE):
        draw.text(
            (30, 30 + 110 * i),
            text,
            font=ImageFont.truetype(str(fonts / font), 44),
            fill="black",
        )
    buf = io.BytesIO()
    image.save(buf, "PNG")
    pieces, notes = ocr_builtin.read(buf.getvalue(), ["en", "ms", "zh", "ta"])
    rows = ocr_builtin.group_rows(pieces)
    print("NOTES:", notes)
    for row in rows:
        print(f"  {min(p['score'] for p in row):.2f}  {ocr_builtin.row_text(row)}")
    text = "\n".join(ocr_builtin.row_text(r) for r in rows).replace(" ", "")
    bad = 0
    for lang, _, _, words in PAGE:
        missing = [w for w in words if w.replace(" ", "") not in text]
        print(f"{lang}: {'OK' if not missing else 'MISSING ' + ', '.join(missing)}")
        bad += bool(missing)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
