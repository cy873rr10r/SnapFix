"""
Generates simple text-on-background mockup images for OCR testing: a
printer error-screen look with product code + error code text. Some match
seeded Contentstack articles, some are deliberate gaps (see seed_data.GAP_CODES).

    python make_sample_images.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

from seed_data import GAP_CODES, SEED_ARTICLES

OUT_DIR = "sample_images"


def _font(size, mono=False):
    candidates = (
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        )
        if mono
        else (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        )
    )
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_image(path, product_code, error_code, message):
    # Plain black-on-white, monospace codes at 2x scale then downsampled —
    # much more reliable for OCR than a stylized "screen" mockup.
    scale = 2
    img = Image.new("RGB", (640 * scale, 360 * scale), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    title_font = _font(28 * scale)
    code_font = _font(48 * scale, mono=True)
    msg_font = _font(22 * scale)

    draw.text((30 * scale, 30 * scale), "PRINTER STATUS", font=title_font, fill=(0, 0, 0))
    draw.text((30 * scale, 100 * scale), f"MODEL {product_code}", font=code_font, fill=(0, 0, 0))
    draw.text((30 * scale, 170 * scale), f"ERROR {error_code}", font=code_font, fill=(0, 0, 0))
    draw.text((30 * scale, 250 * scale), message, font=msg_font, fill=(60, 60, 60))

    img = img.resize((640, 360), Image.LANCZOS)
    img.save(path)
    print(f"  wrote {path}")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    # Matching cases — pull straight from seeded articles.
    matching = SEED_ARTICLES[:3] + SEED_ARTICLES[6:8]
    for i, article in enumerate(matching, 1):
        make_image(
            os.path.join(OUT_DIR, f"match_{i}_{article['product_code']}_{article['error_code']}.png"),
            article["product_code"],
            article["error_code"],
            "Please contact support",
        )

    # Gap cases — no seeded article, should trigger auto-draft.
    for i, (pc, ec) in enumerate(GAP_CODES, 1):
        make_image(
            os.path.join(OUT_DIR, f"gap_{i}_{pc}_{ec}.png"),
            pc,
            ec,
            "Please contact support",
        )

    print(f"\nDone. Images written to {OUT_DIR}/")


if __name__ == "__main__":
    main()
