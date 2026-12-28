"""
Generate a tailored Black-Gold atmospheric gradient wallpaper for either
Portrait (e.g. 1080x1920) or Landscape (e.g. 1920x1080 / 2560x1440) Windows monitors,
with frosted obsidian desktop-icon bays aligned to the Windows SysListView32 grid.
"""
import argparse
import json
import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent


def lerp_rgb(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def load_font(paths, size):
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_config(path=None):
    for p in ([Path(path)] if path else [BASE_DIR / "config.json", BASE_DIR / "config.example.json"]):
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


ACCENTS = {
    "blue": (58, 162, 255),
    "gold": (218, 184, 114),
    "cool": (130, 162, 198),
}


def generate_wallpaper(width=1080, height=1920, orientation="auto", out_path=None, config_path=None):
    cfg = load_config(config_path)
    is_portrait = (height > width) if orientation == "auto" else (orientation == "portrait")
    if is_portrait and width > height:
        width, height = height, width
    if not is_portrait and height > width:
        width, height = height, width

    font_sb = load_font([r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\msyhbd.ttc"], 16)
    font_sm = load_font([r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\msyhbd.ttc"], 13)
    font_sub = load_font([r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\msyh.ttc"], 12)

    img = Image.new("RGBA", (width, height), (11, 12, 15, 255))
    px = img.load()

    c_top = (39, 30, 16)
    c_mid = (18, 16, 15)
    c_bot = (11, 12, 15)

    cx, cy = width * 0.5, height * 0.08
    h_t1 = int(height * 0.26)
    h_t2 = int(height * 0.62)

    for y in range(height):
        if y < h_t1:
            t = y / max(1.0, float(h_t1))
            t = t * t * (3 - 2 * t)
            base_col = lerp_rgb(c_top, c_mid, t)
        elif y < h_t2:
            t = (y - h_t1) / max(1.0, float(h_t2 - h_t1))
            t = t * t * (3 - 2 * t)
            base_col = lerp_rgb(c_mid, c_bot, t)
        else:
            base_col = c_bot

        dy = (y - cy) / (height * 0.34)
        dy2 = dy * dy
        if dy2 < 1.8:
            for x in range(width):
                dx = (x - cx) / (width * 0.68)
                d2 = dx * dx + dy2
                if d2 < 1.5:
                    boost = math.exp(-d2 * 2.2) * 12.0
                    px[x, y] = (
                        min(255, int(base_col[0] + boost * 1.25)),
                        min(255, int(base_col[1] + boost * 0.90)),
                        min(255, int(base_col[2] + boost * 0.38)),
                        255,
                    )
                else:
                    px[x, y] = (*base_col, 255)
        else:
            for x in range(width):
                px[x, y] = (*base_col, 255)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    bays = cfg.get("desktop_icon_bays") or []
    margin_x = int((cfg.get("display") or {}).get("margin_x", 22))
    x_l, x_r = margin_x, width - margin_x

    def draw_bay(x1, y1, x2, y2, title, sub, acc_rgb, split_x=None, split_title=None, split_sub=None):
        bay_h = y2 - y1
        bay_w = x2 - x1
        bay_img = Image.new("RGBA", (bay_w + 1, bay_h + 1), (0, 0, 0, 0))
        bpx = bay_img.load()
        for yy in range(bay_h + 1):
            t = yy / max(1, bay_h)
            col = lerp_rgb((26, 24, 22), (18, 18, 21), t)
            for xx in range(bay_w + 1):
                bpx[xx, yy] = (*col, 218)
        mask = Image.new("L", (bay_w + 1, bay_h + 1), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, bay_w, bay_h], radius=10, fill=255)
        overlay.paste(bay_img, (x1, y1), mask)

        draw.rounded_rectangle([x1, y1, x2, y2], radius=10, outline=(243, 208, 120, 30), width=1)
        span = max(1, (x2 - 14) - (x1 + 14))
        for xx in range(x1 + 14, x2 - 14):
            u = (xx - (x1 + 14)) / span
            a = int(68 * math.sin(u * math.pi))
            draw.point((xx, y1 + 1), fill=(248, 226, 168, a))

        draw.rounded_rectangle([x1 + 12, y1 + 26, x1 + 15, y2 - 26], radius=2, fill=(*acc_rgb, 215))
        draw.line([(x1 + 126, y1 + 20), (x1 + 126, y2 - 20)], fill=(255, 255, 255, 16), width=1)
        draw.text((x1 + 24, y1 + 24), title, font=font_sb, fill=(240, 236, 228, 242))
        draw.text((x1 + 24, y1 + 49), sub, font=font_sub, fill=(186, 174, 152, 145))

        if split_x and split_title and split_x < x2 - 80:
            draw.line([(split_x, y1 + 18), (split_x, y2 - 18)], fill=(243, 208, 120, 30), width=1)
            draw.text((split_x + 11, y1 + 26), split_title, font=font_sm, fill=(236, 232, 224, 224))
            draw.text((split_x + 11, y1 + 47), split_sub or "", font=font_sub, fill=(176, 166, 148, 138))

    if is_portrait:
        # Top horizontal bays aligned to portrait Rows 0..N-1 (DY=98, DX=74)
        for bay in bays:
            r = int(bay.get("row", 0))
            y1 = 4 + r * 98
            y2 = y1 + 88
            acc = ACCENTS.get(bay.get("accent", "blue"), ACCENTS["blue"])
            sp = bay.get("split")
            sp_x = (13 + (int(sp["start_col"]) - 1) * 74 + 6) if sp else None
            draw_bay(
                x_l, y1, x_r, y2,
                bay.get("title", ""), bay.get("sub", ""), acc,
                split_x=sp_x,
                split_title=sp.get("title") if sp else None,
                split_sub=sp.get("sub") if sp else None,
            )
    else:
        # Landscape: sleek left-edge vertical dock strip (x = 18..250) leaving right ~82% clean for widescreen Studio!
        dock_w = min(240, int(width * 0.16))
        draw.rounded_rectangle(
            [18, 18, 18 + dock_w, height - 66],
            radius=12, fill=(22, 21, 22, 185), outline=(243, 208, 120, 26), width=1
        )
        draw.text((34, 30), "QUICK DOCK", font=font_sub, fill=(186, 174, 152, 135))

    final_img = Image.alpha_composite(img, overlay).convert("RGB")
    if not out_path:
        suffix = "portrait" if is_portrait else "landscape"
        out_path = str(BASE_DIR / f"generated_wallpaper_{suffix}.png")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    final_img.save(out_path, "PNG", optimize=True)
    print(f"Generated {width}x{height} ({'portrait' if is_portrait else 'landscape'}) wallpaper: {out_path}")
    return out_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Black-Gold gradient desktop wallpaper")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--orientation", choices=["auto", "portrait", "landscape"], default="auto")
    parser.add_argument("--out", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args()
    generate_wallpaper(args.width, args.height, args.orientation, args.out, args.config)
