"""Build style D (motorsport carbon) layouts and artwork from the ID6 Apps v0.7.6 packages.

This pack uses it for BoostDeck only: v0.7.6 is the last BoostDeck with its own Gauge color menu, and this
script draws the bars in every Gauge color. (HybridDeck, WarmDeck and SportDeck come from v0.7.20 and are
built with make_style_d.py.) It reads the original v0.7.6 package files, keeps every model ID the plugins write to, replaces only
the gauge screen (hmiState 100) components and the artwork those components show.

usage: python tools/make_style_d_v076.py <pkgs-root> <out-dir> [<v0.7.20 BoostDeck_ALL_Images.zip>]
  pkgs-root holds dashboard/BoostDeck from the v0.7.6 dashboard package.
  The optional third argument adds the iDrive menu preview picture: v0.7.6 has none, so the menu showed
  the gauge screen itself. The preview (state 64800, image 64802) is copied from iDriveDeck v0.7.20.
"""
import io, math, sys, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONTS = Path("C:/Windows/Fonts")
RED, RED2, AMBER, WHITE = "#e10600", "#ff4b3a", "#f0a659", "#c6d1d9"
CARD, CARD2 = "#1a1d21", "#101214"


def font(size, italic=True):
    return ImageFont.truetype(str(FONTS / ("arialbi.ttf" if italic else "arialbd.ttf")), size)


def carbon(w, h):
    tile = Image.new("RGB", (12, 12), "#0c0d0f")
    d = ImageDraw.Draw(tile)
    d.polygon([(0, 0), (6, 0), (0, 6)], fill="#16181b")
    d.polygon([(12, 6), (12, 12), (6, 12)], fill="#16181b")
    d.polygon([(6, 0), (12, 0), (12, 6), (6, 12), (0, 12), (0, 6)], fill="#111316")
    img = Image.new("RGBA", (w, h))
    for x in range(0, w, 12):
        for y in range(0, h, 12):
            img.paste(tile, (x, y))
    return img


def vgrad(w, h, top, bottom):
    a, b = Image.new("RGBA", (w, h), top), Image.new("RGBA", (w, h), bottom)
    mask = Image.linear_gradient("L").resize((w, h))
    return Image.composite(b, a, mask)


def diag(w, h, c1, c2):
    """Smooth top-left to bottom-right blend from c1 to c2."""
    a, b = Image.new("RGBA", (w, h), c1), Image.new("RGBA", (w, h), c2)
    gx = Image.linear_gradient("L").rotate(90).resize((w, h))   # 0 at left, 255 at right
    gy = Image.linear_gradient("L").resize((w, h))              # 0 at top, 255 at bottom
    g = Image.blend(gx, gy, 0.5)
    return Image.composite(b, a, g)


def card(base, box, cut=0.12, cutv=0.18, fill=None):
    """Paste a card with the bottom-right corner cut on the diagonal."""
    x, y, w, h = box
    face = fill if fill is not None else diag(w, h, CARD, CARD2)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon([(0, 0), (w, 0), (w, h - h * cutv), (w - w * cut, h), (0, h)], fill=255)
    base.paste(face, (x, y), mask)


def text(d, xy, s, size, fill, spacing=2.5, italic=True):
    f = font(size, italic)
    x, y = xy
    for ch in s:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + spacing


def skew_bars(d, x, y, widths, h, colors, slant=8):
    for w, c in zip(widths, colors):
        d.polygon([(x + slant, y), (x + w + slant, y), (x + w, y + h), (x, y + h)], fill=c)
        x += w + 5


def png(img):
    b = io.BytesIO()
    img.save(b, format="PNG", optimize=True)
    return b.getvalue()


def props(el, x, y, w, h, image=False):
    p = ET.SubElement(el, "properties")
    for k, v in [(20, x), (21, y), (9, w), (10, h)] + ([(2, "false"), (3, "true")] if image else []):
        ET.SubElement(p, "property", id=str(k), value=str(v))


def replace_components(state, comps):
    old = state.find("components")
    idx = list(state).index(old)
    state.remove(old)
    new = ET.Element("components")
    for tag, cid, model, box in comps:
        el = ET.SubElement(new, tag, id=str(cid))
        if model is not None:
            el.set("model", str(model))
        props(el, *box, image=tag == "image")
    state.insert(idx, new)


def write_app(src_dir, out_dir, name, state_comps, images, model_images=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    tree = ET.parse(src_dir / f"{name}.xml")
    root = tree.getroot()
    state = next(s for s in root.iter("hmiState") if s.get("id") == "100")
    replace_components(state, state_comps)
    for m in root.iter("imageIdModel"):
        if model_images and m.get("id") in model_images:
            m.set("imageId", str(model_images[m.get("id")]))
    ET.indent(tree, space="  ")
    tree.write(out_dir / f"{name}.xml", encoding="utf-8", xml_declaration=True)
    src = zipfile.ZipFile(src_dir / f"{name}_ALL_Images.zip")
    with zipfile.ZipFile(out_dir / f"{name}_ALL_Images.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for info in src.infolist():
            key = int(info.filename[:-4])
            data = images.pop(key) if key in images else src.read(info.filename)
            z.writestr(zipfile.ZipInfo(info.filename), data, zipfile.ZIP_DEFLATED)
        for key, data in sorted(images.items()):
            z.writestr(zipfile.ZipInfo(f"{key}.png"), data, zipfile.ZIP_DEFLATED)


# ---------------------------------------------------------------- WarmDeck
def warm(src, out):
    W, H, X0, Y0 = 1168, 424, 24, 13
    bg = carbon(W, H)
    d = ImageDraw.Draw(bg)
    tw, th, gap = 380, 290, 14
    arc = dict(w=330, h=170, cx=165, cy=158, r=140, sw=22)
    comps = [("image", 200, 65, (X0, Y0, W, H))]
    names = (("ENGINE OIL", "85"), ("COOLANT", "75"), ("GEARBOX", "40"))
    for i, (nm, tgt) in enumerate(names):
        tx = i * (tw + gap)
        card(bg, (tx, 0, tw, th), cut=0.10, cutv=0.14)
        d.rectangle((tx, 0, tx + 62, 4), fill=RED)
        text(d, (tx + 24, 20), nm, 19, RED2, 3)
        # dashed track, same geometry as the live arc frames
        ax, ay = tx + 25, 56
        for k in range(0, 180, 6):
            a0, a1 = 180 + k, 180 + k + 4
            d.arc((ax + arc["cx"] - arc["r"], ay + arc["cy"] - arc["r"], ax + arc["cx"] + arc["r"], ay + arc["cy"] + arc["r"]),
                  a0, a1, fill="#24282d", width=arc["sw"])
        d.line((ax + arc["cx"] + arc["r"] - 14, ay + arc["cy"] - 70, ax + arc["cx"] + arc["r"] + 12, ay + arc["cy"] - 84), fill=WHITE, width=3)
        text(d, (tx + 24, th - 36), f"TARGET {tgt} °C", 15, "#6c7a84", 2)
        comps.append(("image", 240 + i, 60 + i, (X0 + ax, Y0 + ay, arc["w"], arc["h"])))
        comps.append(("label", 230 + i, 50 + i, (X0 + tx + tw // 2 - 62, Y0 + 168, 220, 46)))
    sy, sh = th + 14, 96
    strip = diag(W, sh, "#2a0a0a", "#121417")
    mask = Image.new("L", (W, sh), 0)
    ImageDraw.Draw(mask).polygon([(0, 0), (W, 0), (W - 22, sh), (0, sh)], fill=255)
    bg.paste(strip, (0, sy), mask)
    skew_bars(d, 28, sy + 36, (34, 16), 24, (RED, "#8f1a14"), slant=10)
    comps.append(("label", 260, 53, (X0 + 104, Y0 + sy + 24, 560, 46)))
    comps.append(("label", 261, 54, (X0 + 690, Y0 + sy + 24, 450, 46)))
    images = {58150: png(bg)}
    # 21 live arc frames: cold blue, warming orange, ready green
    for step in range(21):
        f = Image.new("RGBA", (arc["w"], arc["h"]))
        fd = ImageDraw.Draw(f)
        if step:
            col = "#3aa8ff" if step < 10 else "#ff7a1a" if step < 20 else "#6cdb93"
            end = 180 + 180 * step / 20
            for k in range(0, int(end - 180), 6):
                a0 = 180 + k
                fd.arc((arc["cx"] - arc["r"], arc["cy"] - arc["r"], arc["cx"] + arc["r"], arc["cy"] + arc["r"]),
                       a0, min(a0 + 4, end), fill=col, width=arc["sw"])
        images[58100 + step] = png(f)
    write_app(src, out, "WarmDeck", comps, images)
    return bg, comps


# ---------------------------------------------------------------- HybridDeck
def hybrid(src, out):
    W, H, X0, Y0 = 1168, 404, 24, 13
    bg = carbon(W, H)
    d = ImageDraw.Draw(bg)
    hw = 420
    card(bg, (0, 0, hw, H), cut=0.12, cutv=0.14, fill=diag(hw, H, "#2a0a0a", "#121417"))
    skew_bars(d, 32, 26, (40, 20, 11), 7, (RED, "#9a1510", "#5a100c"), slant=4)
    text(d, (34, 62), "HV CHARGE", 20, RED2, 3)
    text(d, (34, 170), "POWER", 20, RED2, 3)
    text(d, (34, 258), "+ DEPLOY  ·  − HARVEST", 14, "#6c7a84", 1.5)
    d.line((34, H - 40, 270, H - 40), fill=RED, width=3)
    d.line((270, H - 40, 305, H - 78), fill=RED, width=3)
    d.line((305, H - 78, 372, H - 78), fill=RED, width=3)
    comps = [("image", 200, 60, (X0, Y0, W, H)),
             ("label", 240, 50, (X0 + 34, Y0 + 92, 370, 46)),
             ("label", 247, 57, (X0 + 34, Y0 + 200, 370, 46))]
    gx, gw, gh, gap = hw + 22, (W - hw - 22 - 12) // 2, 126, 13
    rows = [("PACK VOLTAGE", 241, 51, RED), ("PACK CURRENT", 242, 52, RED),
            ("BATTERY HEALTH", 246, 56, WHITE), ("12 V SYSTEM", 245, 55, WHITE),
            ("BATTERY COOLANT", 243, 53, AMBER), ("ENGINE COOLANT", 244, 54, AMBER)]
    for k, (lab, cid, model, col) in enumerate(rows):
        x, y = gx + (k % 2) * (gw + 12), (k // 2) * (gh + gap)
        card(bg, (x, y, gw, gh), cut=0.07, cutv=0.22)
        d.rectangle((x, y, x + 5, y + gh - 1), fill=col)
        text(d, (x + 26, y + 20), lab, 16, "#7d8a94", 2.5)
        comps.append(("label", cid, model, (X0 + x + 26, Y0 + y + 52, gw - 40, 46)))
    comps.append(("label", 250, 58, (40, 417, 1110, 46)))
    write_app(src, out, "HybridDeck", comps, {59000: png(bg)})
    return bg, comps


# ---------------------------------------------------------------- BoostDeck
PALETTE = ("#ff4f1a", "#58ceff", "#6cdb93", "#e2eaf0", "#ad72ff", "#ff6cba", "#20f1e6", "#ff4545",
           "#58ceff", "#5de0bf", "#cbacff", "#ffbe70", "#6cdb93", "#60c5ff", "#ffb76a", "#6fd9ba")
VERTICAL = ("#ff4f1a", "#58ceff", "#6cdb93", "#e2eaf0", "#ad72ff", "#ff6cba", "#20f1e6", "#ff4545", "#80d6ff")


def boost(src, out):
    W, H, X0, Y0 = 1172, 400, 24, 13
    bg = carbon(W, H)
    d = ImageDraw.Draw(bg)
    tw, th, gx, gy = 244, 193, 13, 14
    bw, bh, segs = 206, 24, 12
    comps = [("image", 209, 69, (X0, Y0, W, H))]
    for i in range(8):
        r, c = divmod(i, 4)
        tx, ty = c * (tw + gx), r * (th + gy)
        card(bg, (tx, ty, tw, th), cut=0.12, cutv=0.18)
        d.rectangle((tx, ty, tx + 50, ty + 4), fill=RED)
        comps += [("image", 280 + i, 320 + i, (X0 + tx + 16, Y0 + ty + 136, bw, bh)),
                  ("image", 290 + i, 330 + i, (X0 + tx + (tw - 96) // 2, Y0 + ty + 92, 96, 96)),
                  ("label", 260 + i, 370 + i, (X0 + tx + 16, Y0 + ty + 12, 216, 40)),
                  ("label", 310 + i, 300 + i, (X0 + tx + 16, Y0 + ty + 52, 216, 48))]
    vx, vw = 4 * (tw + gx), W - 4 * (tw + gx)
    card(bg, (vx, 0, vw, H), cut=0.2, cutv=0.08, fill=diag(vw, H, "#2a0a0a", "#101214"))
    comps += [("image", 288, 328, (X0 + vx + (vw - 64) // 2, Y0 + 62, 64, 256)),
              ("image", 298, 338, (X0 + vx + (vw - 96) // 2, Y0 + 140, 96, 96)),
              ("label", 268, 378, (X0 + vx + 12, Y0 + 12, vw - 16, 46)),
              ("label", 318, 308, (X0 + vx + 16, Y0 + 328, vw - 20, 63)),
              ("image", 208, 68, (24, 434, 1172, 43)),
              ("label", 218, 119, (38, 434, 1144, 43))]
    images = {56300: png(bg)}
    sw = (bw - 8 - (segs - 1) * 5) // segs

    def bar(fill_col, step):
        f = Image.new("RGBA", (bw, bh))
        fd = ImageDraw.Draw(f)
        lit = round(step * segs / 32)
        if step and not lit:
            lit = 1
        cols = [("#ff2d2d" if k >= segs - 2 else fill_col) if k < lit else "#24282d" for k in range(segs)]
        skew_bars(fd, 0, 0, [sw] * segs, bh, cols, slant=8)
        return png(f)

    for p, col in enumerate(PALETTE):
        for step in range(33):
            if p and not step:
                continue
            images[55000 + p * 32 + step] = bar(col, step)

    def vbar(col, step):
        f = Image.new("RGBA", (64, 256))
        fd = ImageDraw.Draw(f)
        n, hh = 16, 11
        lit = round(step * n / 20)
        for k in range(n):
            y = 256 - (k + 1) * 16 + 2
            c = (("#ff2d2d" if k >= n - 2 else col) if k < lit else "#24282d")
            fd.polygon([(2, y + 6), (62, y), (62, y + hh), (2, y + hh + 6)], fill=c)
        return png(f)

    for c, col in enumerate(VERTICAL):
        for step in range(21):
            if c and not step:
                continue
            images[56100 + c * 20 + step] = vbar(col, step)
    write_app(src, out, "BoostDeck", comps, images)
    return bg, comps


def add_preview(out_dir, name, preview_zip):
    """Add the iDrive menu preview that iDriveDeck v0.7.20 apps have (picture 64802 in state 64800)."""
    xml = out_dir / f"{name}.xml"
    tree = ET.parse(xml)
    root = tree.getroot()
    next(root.iter("entryButton")).set("previewModel", "64803")
    models = next(root.iter("models"))
    ET.SubElement(models, "imageIdModel", id="64801", imageId="64802")
    ET.SubElement(models, "raPreviewModel", id="64803", modelType="StatePreview", previewState="64800")
    state = ET.SubElement(next(root.iter("hmiStates")), "hmiState", id="64800")
    image = ET.SubElement(ET.SubElement(state, "components"), "image", id="64804", model="64801")
    properties = ET.SubElement(image, "properties")
    for pid, value in (("3", "true"), ("9", "400"), ("10", "300"), ("20", "6"), ("21", "54")):
        ET.SubElement(properties, "property", id=pid, value=value)
    ET.indent(tree, space="  ")
    tree.write(xml, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(out_dir / f"{name}_ALL_Images.zip", "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("64802.png"), zipfile.ZipFile(preview_zip).read("64802.png"), zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    pk, out = Path(sys.argv[1]), Path(sys.argv[2])
    boost(pk / "dashboard/BoostDeck", out / "BoostDeck")
    if len(sys.argv) > 3:
        add_preview(out / "BoostDeck", "BoostDeck", Path(sys.argv[3]))
    print("built", out)
