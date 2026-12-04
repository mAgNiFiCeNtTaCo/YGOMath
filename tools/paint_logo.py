"""Paints logo options for YGOMath with the Z-Image Turbo model that ImageMaker keeps on this PC (Apache 2.0, so the
model itself allows any use). The subject is Konami's Millennium Puzzle, so the pictures are fan art for the
owner's own use: they stay out of the public repo (specs/logo/ is gitignored).

    D:\\ClaudeProjects\\ImageMaker\\.venv-gen\\Scripts\\python.exe tools\\paint_logo.py [--count 8] [--strength 0.62]

Text alone kept giving a point-up pyramid (2026-12-03: "upside-down" was ignored in 16 of 16 pictures), so each
option starts from a rough sketch drawn here (the real shape: point down, flat top, Eye of Wdjat on the front, ring
and cord) and the model paints over it (img2img). --strength: how far it may move from the sketch (0 = keep it,
1 = ignore it).

Uses ImageMaker's Python environment and model folder read-only (its page, gallery and database are not touched) and
the settings its engine uses (guidance 0, float8 storage, model offload). Writes specs/logo/option-<n>.png,
specs/logo/sketch-<bg>.png, options.json (prompt, seed, strength of each) and a contact sheet specs/logo/sheet.png.
tools/make_icons.py --from <picture> then turns the chosen one into the app icons.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "specs" / "logo"   # gitignored: fan art of Konami designs stays on this PC
MODEL = Path(r"D:\ClaudeProjects\ImageMaker\models\Z-Image-Turbo")

STYLE = ("official Yu-Gi-Oh! anime art style, app icon artwork, centered, highly detailed, polished shining gold metal, "
         "dramatic golden light, no text, no letters, no watermark")
PUZZLE = ("the Millennium Puzzle from Yu-Gi-Oh!, an inverted solid gold pyramid pendant pointing down, flat square top, "
          "made of interlocking gold puzzle pieces with fine seams, the Eye of Wdjat (Eye of Horus) hieroglyph engraved into its front face as dark carved lines, with a teardrop line and a curled spiral tail below the eye, an engraved symbol, not a real eye, "
          "a gold ring at the top on a thick black cord")
BACKGROUNDS = {
    "shadow": "deep purple shadow realm background with glowing purple mist and golden sparkles",
    "cardback": "behind it the Yu-Gi-Oh! card back: a brown and orange swirling vortex with a dark oval in the middle",
}


def sketch(bg):
    """The real shape, roughly: a flat-top, point-down gold pyramid seen from the front and a little above."""
    from PIL import Image, ImageDraw, ImageFilter
    W = 1024
    img = Image.new("RGB", (W, W))
    px = img.load()
    for y in range(W):
        for x in range(W):
            dx, dy = (x - 512) / 512, (y - 540) / 512
            r = math.hypot(dx, dy)
            if bg == "cardback":
                a = math.atan2(dy, dx) + r * 6.0
                t = 0.5 + 0.5 * math.sin(a * 3)
                c = (int(70 + 110 * t * (1 - r * .5)), int(35 + 55 * t * (1 - r * .5)), int(12 + 18 * t))
                if r < 0.33:
                    c = tuple(int(v * 0.35) for v in c)
            else:
                g = max(0.0, 1 - r)
                c = (int(20 + 70 * g), int(10 + 30 * g), int(40 + 90 * g))
            px[x, y] = c
    glow = Image.new("L", (W, W))
    ImageDraw.Draw(glow).ellipse((200, 230, 824, 860), fill=150)
    img.paste((255, 200, 90), (0, 0), glow.filter(ImageFilter.GaussianBlur(90)))
    d = ImageDraw.Draw(img)
    # cord and ring
    d.line((330, 0, 498, 210), fill=(20, 16, 14), width=20)
    d.line((694, 0, 526, 210), fill=(20, 16, 14), width=20)
    d.ellipse((480, 180, 544, 250), outline=(212, 165, 60), width=14)
    # top face (thin trapezoid) and front face (big inverted triangle)
    back_l, back_r, front_l, front_r, tip = (318, 262), (706, 262), (222, 330), (802, 330), (512, 900)
    d.polygon([back_l, back_r, front_r, front_l], fill=(245, 214, 120))
    d.polygon([front_l, front_r, tip], fill=(222, 172, 64))
    for y0, xl, xr in ((520, 304, 720), (690, 395, 629)):            # puzzle seams
        d.line((xl, y0, xr, y0), fill=(150, 108, 34), width=5)
    d.line((512, 330, 512, 400), fill=(150, 108, 34), width=5)
    d.line((420, 520, 420, 600), fill=(150, 108, 34), width=5)
    d.line((604, 520, 604, 600), fill=(150, 108, 34), width=5)
    # Eye of Wdjat
    ink = (70, 42, 12)
    d.line((400, 392, 520, 380, 630, 396), fill=ink, width=12, joint="curve")          # brow
    # engraved lines on the gold, no white: with a white eyeball the model painted a realistic human eye
    d.ellipse((410, 400, 620, 490), outline=ink, width=12)
    d.ellipse((482, 412, 548, 478), fill=ink)
    d.line((620, 446, 690, 440), fill=ink, width=12)                                 # outer corner line
    d.line((468, 488, 448, 590), fill=ink, width=13)                                 # tear line straight down
    d.line((560, 488, 600, 545, 600, 590, 570, 610, 545, 590, 560, 570), fill=ink, width=12, joint="curve")  # curled tail
    return img.filter(ImageFilter.GaussianBlur(1.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--seed", type=int, default=9100)
    ap.add_argument("--strength", type=float, default=0.62)
    ap.add_argument("--steps", type=int, default=14)
    args = ap.parse_args()
    import torch
    from diffusers import ZImageImg2ImgPipeline
    from diffusers.hooks import apply_layerwise_casting

    OUT.mkdir(parents=True, exist_ok=True)
    sketches = {}
    for bg in BACKGROUNDS:
        sketches[bg] = sketch(bg)
        sketches[bg].save(OUT / ("sketch-%s.png" % bg))
    t0 = time.time()
    pipe = ZImageImg2ImgPipeline.from_pretrained(str(MODEL), torch_dtype=torch.bfloat16)
    pipe.transformer.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.bfloat16)
    apply_layerwise_casting(pipe.text_encoder, storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.bfloat16,
                            skip_modules_pattern=("embed", "norm", "lm_head"))
    pipe.enable_model_cpu_offload()
    pipe.set_progress_bar_config(disable=True)
    print("model loaded in %.0f s" % (time.time() - t0), flush=True)

    made = []
    bgs = list(BACKGROUNDS)
    for i in range(args.count):
        bg = bgs[i % len(bgs)]
        strength = args.strength + (0.08 if (i // len(bgs)) % 2 else 0.0)
        prompt = PUZZLE + ", " + BACKGROUNDS[bg] + ", " + STYLE
        seed = args.seed + i
        t1 = time.time()
        img = pipe(prompt=prompt, image=sketches[bg], strength=strength, num_inference_steps=args.steps,
                   guidance_scale=0.0, width=1024, height=1024,
                   generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        name = "option-%d.png" % (i + 1)
        img.save(OUT / name)
        made.append({"file": name, "seed": seed, "strength": round(strength, 2), "background": bg, "prompt": prompt})
        print("%s in %.0f s" % (name, time.time() - t1), flush=True)
    (OUT / "options.json").write_text(json.dumps({"model": "Z-Image Turbo img2img (Apache 2.0); subject is fan art",
                                                  "steps": args.steps, "options": made}, indent=1), encoding="utf-8")

    from PIL import Image, ImageDraw
    cols, cell = 4, 300
    rows = (len(made) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 30)), (12, 10, 20))
    d = ImageDraw.Draw(sheet)
    for k, m in enumerate(made):
        x, y = (k % cols) * cell, (k // cols) * (cell + 30)
        sheet.paste(Image.open(OUT / m["file"]).resize((cell - 10, cell - 10)), (x + 5, y + 5))
        d.text((x + 10, y + cell - 2), "Option %d" % (k + 1), fill=(255, 227, 154))
    sheet.save(OUT / "sheet.png")
    print("done in %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    sys.exit(main())
