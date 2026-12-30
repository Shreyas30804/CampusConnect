#!/usr/bin/env python3
"""Generate the CampusConnect workflow presentation (10 slides, 16:9)."""

from pathlib import Path

from lxml import etree
from PIL import Image, ImageDraw, ImageFilter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / ".build"
OUT = ROOT / "CampusConnect_Workflow.pptx"
BUILD.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Palette & typography
# ---------------------------------------------------------------------------

BG = "F6F7FB"
INK = "0F172A"
INK_SOFT = "334155"
MUTED = "64748B"
MUTED_2 = "94A3B8"
LINE = "E2E8F0"
WHITE = "FFFFFF"
INDIGO = "4F46E5"
VIOLET = "7C3AED"
INDIGO_SOFT = "EEF2FF"
VIOLET_SOFT = "F3E8FF"
EMERALD = "059669"
EMERALD_SOFT = "ECFDF5"
SKY = "0284C7"
SKY_SOFT = "E0F2FE"
AMBER = "B45309"
AMBER_SOFT = "FFFBEB"
ROSE = "E11D48"
ROSE_SOFT = "FFE4E6"
DARK = "0F172A"

FONT = "Segoe UI"
MONO = "Consolas"

SW, SH = 13.333, 7.5
MX = 0.6
CW = SW - 2 * MX  # 12.133


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


# ---------------------------------------------------------------------------
# Low-level shape helpers
# ---------------------------------------------------------------------------


def _set_alpha(shape, pct: float):
    """Set fill transparency (pct = opacity percentage 0..100)."""
    spPr = shape._element.spPr
    solid = spPr.find(qn("a:solidFill"))
    if solid is None:
        return
    clr = solid.find(qn("a:srgbClr"))
    if clr is None:
        return
    for old in clr.findall(qn("a:alpha")):
        clr.remove(old)
    alpha = etree.SubElement(clr, qn("a:alpha"))
    alpha.set("val", str(int(pct * 1000)))


def _add_shadow(shape, blur=0.12, dist=0.05, alpha=16):
    spPr = shape._element.spPr
    old = spPr.find(qn("a:effectLst"))
    if old is not None:
        spPr.remove(old)
    effect_lst = etree.SubElement(spPr, qn("a:effectLst"))
    shdw = etree.SubElement(effect_lst, qn("a:outerShdw"))
    shdw.set("blurRad", str(int(Inches(blur))))
    shdw.set("dist", str(int(Inches(dist))))
    shdw.set("dir", "5400000")
    shdw.set("algn", "ctr")
    shdw.set("rotWithShape", "0")
    clr = etree.SubElement(shdw, qn("a:srgbClr"))
    clr.set("val", "0F172A")
    a = etree.SubElement(clr, qn("a:alpha"))
    a.set("val", str(int(alpha * 1000)))


def add_shape(
    slide,
    x,
    y,
    w,
    h,
    fill=WHITE,
    line=None,
    rounded=True,
    radius=0.1,
    shadow=False,
    alpha=None,
    shape_type=None,
    line_w=0.75,
):
    if shape_type is None:
        shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
        if alpha is not None:
            _set_alpha(shp, alpha)
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(line_w)
    if shadow:
        _add_shadow(shp)
    shp.text_frame.word_wrap = True
    return shp


def add_line(slide, x1, y1, x2, y2, color=LINE, width=1.25, dash=None):
    conn = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    conn.line.color.rgb = rgb(color)
    conn.line.width = Pt(width)
    if dash is not None:
        conn.line.dash_style = dash
    return conn


def text_box(
    slide,
    x,
    y,
    w,
    h,
    lines,
    anchor=MSO_ANCHOR.TOP,
    margins=(0, 0, 0, 0),
    wrap=True,
):
    """lines: list of dicts with keys: runs (str or list of (text, opts)), size, color,
    bold, align, space_before, space_after, line_spacing, font, italic."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])

    for idx, spec in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = spec.get("align", PP_ALIGN.LEFT)
        if "line_spacing" in spec:
            p.line_spacing = spec["line_spacing"]
        if "space_before" in spec:
            p.space_before = Pt(spec["space_before"])
        if "space_after" in spec:
            p.space_after = Pt(spec["space_after"])
        runs = spec.get("runs", spec.get("text", ""))
        if isinstance(runs, str):
            runs = [(runs, {})]
        for text, opts in runs:
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = opts.get("font", spec.get("font", FONT))
            f.size = Pt(opts.get("size", spec.get("size", 12)))
            f.bold = opts.get("bold", spec.get("bold", False))
            f.italic = opts.get("italic", spec.get("italic", False))
            f.color.rgb = rgb(opts.get("color", spec.get("color", INK)))
    return box


def shape_text(shp, text, size=12, color=INK, bold=False, align=PP_ALIGN.CENTER, font=FONT,
               margins=(0.05, 0.05, 0.02, 0.02), anchor=MSO_ANCHOR.MIDDLE, line_spacing=None):
    tf = shp.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    p = tf.paragraphs[0]
    p.alignment = align
    if line_spacing:
        p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = rgb(color)
    return shp


def pill(slide, x, y, w, h, text, fill, color, size=10.5, bold=True, line=None):
    shp = add_shape(slide, x, y, w, h, fill=fill, line=line, rounded=True, radius=0.5)
    shape_text(shp, text, size=size, color=color, bold=bold, margins=(0.06, 0.06, 0.01, 0.01))
    return shp


def badge(slide, x, y, size, text, fill, color, font_size=11, round_shape=True, radius=0.3):
    shp = add_shape(
        slide, x, y, size, size, fill=fill, rounded=round_shape, radius=radius
    )
    shape_text(shp, text, size=font_size, color=color, bold=True, margins=(0, 0, 0, 0))
    return shp


# ---------------------------------------------------------------------------
# Slide chrome
# ---------------------------------------------------------------------------

SLIDE_TOTAL = 10


def new_slide(prs, bg_color=BG):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    if bg_color:
        add_shape(slide, 0, 0, SW, SH, fill=bg_color, rounded=False)
    return slide


def add_header(slide, eyebrow, title, subtitle=None):
    # faint decorative circles
    add_shape(slide, SW - 1.55, -1.35, 3.4, 3.4, fill="E9EBF8", rounded=False,
              shape_type=MSO_SHAPE.OVAL, alpha=55)
    add_shape(slide, SW - 0.55, -0.55, 1.6, 1.6, fill="EDE9FE", rounded=False,
              shape_type=MSO_SHAPE.OVAL, alpha=70)

    text_box(
        slide, MX, 0.42, 8.0, 0.28,
        [{"text": eyebrow, "size": 10.5, "bold": True, "color": INDIGO}],
    )
    text_box(
        slide, MX, 0.7, CW, 0.55,
        [{"text": title, "size": 26, "bold": True, "color": INK}],
    )
    if subtitle:
        text_box(
            slide, MX, 1.22, 10.8, 0.34,
            [{"text": subtitle, "size": 12.5, "color": MUTED}],
        )


def add_footer(slide, index, section=""):
    add_line(slide, MX, 7.02, SW - MX, 7.02, color=LINE, width=0.75)
    footer_runs = [("CampusConnect", {"bold": True, "color": INK_SOFT})]
    if section:
        footer_runs.append((f"  ·  {section}", {"color": MUTED}))
    text_box(slide, MX, 7.1, 8.0, 0.25, [{"runs": footer_runs, "size": 9.5}])
    text_box(
        slide, SW - MX - 1.4, 7.1, 1.4, 0.25,
        [{"text": f"{index:02d} / {SLIDE_TOTAL:02d}", "size": 9.5, "color": MUTED_2,
          "align": PP_ALIGN.RIGHT}],
    )


def code_chip(slide, x, y, w, h, text, fill=INDIGO_SOFT, color=INDIGO, size=8.5):
    shp = add_shape(slide, x, y, w, h, fill=fill, rounded=True, radius=0.25)
    shape_text(shp, text, size=size, color=color, bold=True, font=MONO,
               margins=(0.04, 0.04, 0.01, 0.01))
    return shp


def arrow_right(slide, x, y, w=0.42, h=0.32, color=INDIGO):
    shp = add_shape(slide, x, y, w, h, fill=color, rounded=False,
                    shape_type=MSO_SHAPE.RIGHT_ARROW)
    return shp


# ---------------------------------------------------------------------------
# Title background artwork
# ---------------------------------------------------------------------------


def make_title_bg(path: Path):
    w, h = 1600, 900
    small = Image.new("RGB", (64, 36))
    pix = small.load()
    c1 = (79, 70, 229)
    c2 = (124, 58, 237)
    c3 = (23, 37, 120)
    for yy in range(36):
        for xx in range(64):
            t = min(1.0, max(0.0, (xx / 63) * 0.68 + (yy / 35) * 0.32))
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            # darken lower-left / bottom corner for depth
            d = max(0.0, (yy / 35) - 0.55) * 0.45
            r = int(r * (1 - d) + c3[0] * d)
            g = int(g * (1 - d) + c3[1] * d)
            b = int(b * (1 - d) + c3[2] * d)
            pix[xx, yy] = (r, g, b)
    img = small.resize((w, h), Image.BICUBIC).convert("RGBA")

    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.ellipse((980, -260, 1760, 520), fill=(255, 255, 255, 26))
    d.ellipse((1180, 480, 1860, 1160), fill=(255, 255, 255, 18))
    d.ellipse((-260, 520, 460, 1240), fill=(14, 165, 233, 42))
    d.ellipse((520, -320, 1040, 200), fill=(168, 85, 247, 55))
    # subtle dot grid
    for gy in range(80, 880, 44):
        for gx in range(900, 1580, 44):
            d.ellipse((gx, gy, gx + 3, gy + 3), fill=(255, 255, 255, 26))
    overlay = overlay.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img, overlay)

    # soft vignette at left for text contrast
    grad = Image.new("L", (1, h), 0)
    for yy in range(h):
        grad.putpixel((0, yy), int(48 * (1 - yy / h)))
    shade = Image.new("RGBA", (w, h), (15, 23, 42, 0))
    shade.putalpha(grad.resize((w, h)))
    img = Image.alpha_composite(img, shade)
    img.convert("RGB").save(path, quality=92)


# ---------------------------------------------------------------------------
# Mini event card (title slide mock UI)
# ---------------------------------------------------------------------------


def mini_event_card(slide, x, y, w, h, title, host, count, capacity, status, status_fill,
                    status_color, accent, tilt=0):
    card = add_shape(slide, x, y, w, h, fill=WHITE, line=None, rounded=True, radius=0.09,
                     shadow=True, alpha=97)
    if tilt:
        card.rotation = tilt
    # colored icon tile
    tile = add_shape(slide, x + 0.22, y + 0.22, 0.46, 0.46, fill=accent, rounded=True, radius=0.28)
    shape_text(tile, title[:1].upper(), size=14, color=WHITE, bold=True, margins=(0, 0, 0, 0))
    # status pill
    sp = pill(slide, x + w - 0.92, y + 0.25, 0.7, 0.25, status, status_fill, status_color, size=7.5)
    # title + host
    text_box(slide, x + 0.82, y + 0.2, w - 1.85, 0.3,
             [{"text": title, "size": 10.5, "bold": True, "color": INK}])
    text_box(slide, x + 0.82, y + 0.45, w - 1.05, 0.24,
             [{"text": host, "size": 8.5, "color": MUTED}])
    # progress
    pct = min(100, round(count / capacity * 100))
    bar_w = w - 0.44
    by = y + h - 0.44
    bar_bg = add_shape(slide, x + 0.22, by, bar_w, 0.1, fill="E2E8F0", rounded=True, radius=0.5)
    fill_bar = add_shape(slide, x + 0.22, by, max(0.12, bar_w * pct / 100), 0.1,
                         fill=accent, rounded=True, radius=0.5)
    text_box(slide, x + 0.22, y + h - 0.32, w - 0.44, 0.22,
             [{"runs": [(f"{count} of {capacity} registered", {"bold": True, "color": INK_SOFT}),
                        (f"   ·   {pct}% full", {"color": MUTED})], "size": 8}])


# ---------------------------------------------------------------------------
# Build deck
# ---------------------------------------------------------------------------


def build():
    title_bg = BUILD / "title-bg.png"
    make_title_bg(title_bg)

    prs = Presentation()
    prs.slide_width = Inches(SW)
    prs.slide_height = Inches(SH)

    # =====================================================================
    # Slide 1 — Title
    # =====================================================================
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.shapes.add_picture(str(title_bg), 0, 0, width=Inches(SW), height=Inches(SH))

    # subtle decorative rings
    ring = add_shape(s, 8.05, 1.2, 4.7, 4.7, fill=None, line=WHITE, rounded=False,
                     shape_type=MSO_SHAPE.OVAL, line_w=1.0, alpha=20)
    ring.line.color.brightness = 0.2
    _set_alpha(ring, 14)

    # brand mark
    mark = add_shape(s, 0.85, 0.62, 0.42, 0.42, fill=WHITE, rounded=True, radius=0.28, alpha=95)
    shape_text(mark, "C", size=15, color=INDIGO, bold=True, margins=(0, 0, 0, 0))
    text_box(s, 1.38, 0.64, 4.0, 0.36,
             [{"text": "CampusConnect", "size": 15, "bold": True, "color": WHITE}])

    pill_box = add_shape(s, 0.85, 1.62, 3.35, 0.36, fill=WHITE, rounded=True, radius=0.5, alpha=16)
    pill_box.line.color.rgb = rgb(WHITE)
    pill_box.line.width = Pt(0.75)
    shape_text(pill_box, "WORKFLOW GUIDE  ·  10 SLIDES", size=9.5, color=WHITE, bold=True,
               margins=(0.08, 0.08, 0.01, 0.01))

    text_box(
        s, 0.85, 2.15, 7.0, 1.85,
        [
            {"text": "How CampusConnect", "size": 43, "bold": True, "color": WHITE,
             "line_spacing": 1.0},
            {"text": "works end to end", "size": 43, "bold": True, "color": "E0E7FF",
             "line_spacing": 1.0},
        ],
    )
    text_box(
        s, 0.87, 4.12, 6.15, 0.8,
        [{"text": "From discovering an event to managing attendees — the complete "
                  "workflow behind the Flask + Supabase campus events app.",
          "size": 15, "color": "E0E7FF", "line_spacing": 1.25}],
    )

    # tech chips
    chips = [("Flask REST API", 1.55), ("Supabase Postgres", 1.85), ("Vanilla JS UI", 1.55)]
    cx = 0.85
    for label, width in chips:
        ch = add_shape(s, cx, 5.28, width, 0.44, fill=WHITE, rounded=True, radius=0.4, alpha=13)
        ch.line.color.rgb = rgb(WHITE)
        ch.line.width = Pt(0.75)
        _set_alpha(ch, 22)
        shape_text(ch, label, size=10.5, color=WHITE, bold=True, margins=(0.05, 0.05, 0, 0))
        cx += width + 0.18

    text_box(s, 0.87, 6.68, 6.0, 0.3,
             [{"text": "Attendee journey  ·  Organizer workflow  ·  Architecture  ·  Data model  ·  Security",
               "size": 9.5, "color": "C7D2FE"}])

    # mock event cards
    mini_event_card(s, 8.42, 1.55, 4.12, 1.62, "Python Backend Workshop",
                    "demo.organizer@example.com", 18, 20, "OPEN", "D1FAE5", "065F46", INDIGO)
    mini_event_card(s, 8.82, 3.15, 4.12, 1.62, "API Design Masterclass",
                    "demo.organizer@example.com", 2, 2, "FULL", "FEF3C7", "92400E", VIOLET)
    mini_event_card(s, 8.25, 4.86, 4.12, 1.62, "Cloud Computing Meetup",
                    "demo.host@example.com", 10, 30, "OPEN", "D1FAE5", "065F46", SKY)
    text_box(s, 8.25, 6.55, 4.5, 0.26,
             [{"text": "Live seat tracking · status pills · one-click registration",
               "size": 8.5, "color": "C7D2FE", "align": PP_ALIGN.CENTER}])

    # =====================================================================
    # Slide 2 — Overview / personas
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "01  ·  OVERVIEW", "One hub for campus events",
               "CampusConnect connects organizers who host events with attendees who want to join them.")
    add_footer(s, 2, "Overview")

    # left card
    add_shape(s, MX, 1.85, 6.05, 4.85, fill=WHITE, line=LINE, rounded=True, radius=0.06, shadow=True)
    text_box(s, MX + 0.32, 2.1, 5.4, 0.35,
             [{"text": "What the app solves", "size": 15.5, "bold": True, "color": INK}])

    bullets = [
        ("01", INDIGO_SOFT, INDIGO, "One searchable feed",
         "Events live in a single catalog instead of scattered chats, posters and spreadsheets."),
        ("02", EMERALD_SOFT, EMERALD, "Live capacity visibility",
         "Every card shows registered vs. capacity with a progress bar, seats left and status."),
        ("03", SKY_SOFT, SKY, "Role-aware workflows",
         "Organizers publish and steer events; attendees discover, register and cancel."),
    ]
    by = 2.66
    for num, chip_bg, chip_color, heading, desc in bullets:
        badge(s, MX + 0.32, by + 0.03, 0.46, num, chip_bg, chip_color, font_size=11)
        text_box(s, MX + 0.94, by, 4.8, 0.3,
                 [{"text": heading, "size": 13.5, "bold": True, "color": INK}])
        text_box(s, MX + 0.94, by + 0.3, 4.75, 0.62,
                 [{"text": desc, "size": 11, "color": MUTED, "line_spacing": 1.2}])
        by += 1.28

    # right persona cards
    def persona_card(x, y, w, h, letter, title, tag, accent, accent_soft, bullets_list):
        add_shape(s, x, y, w, h, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
        badge(s, x + 0.3, y + 0.28, 0.5, letter, accent, WHITE, font_size=16, radius=0.28)
        text_box(s, x + 0.95, y + 0.24, w - 1.2, 0.32,
                 [{"runs": [(title, {"size": 15, "bold": True, "color": INK}),
                            (f"   {tag}", {"size": 9, "bold": True, "color": accent})], "size": 15}])
        text_box(s, x + 0.95, y + 0.55, w - 1.2, 0.26,
                 [{"text": "Users whose role is set to " + title.lower() + " in the users table.",
                   "size": 9.5, "color": MUTED}])
        ly = y + 0.98
        for b in bullets_list:
            dot = add_shape(s, x + 0.36, ly + 0.075, 0.09, 0.09, fill=accent, rounded=False,
                            shape_type=MSO_SHAPE.OVAL)
            text_box(s, x + 0.58, ly - 0.02, w - 0.86, 0.3,
                     [{"text": b, "size": 11, "color": INK_SOFT}])
            ly += 0.37

    persona_card(
        6.9, 1.85, 5.83, 2.33, "O", "Organizer", "HOST", VIOLET, VIOLET_SOFT,
        ["Create events with a title and capacity",
         "Monitor attendees and seats filled",
         "Close, reopen or delete events"],
    )
    persona_card(
        6.9, 4.37, 5.83, 2.33, "A", "Attendee", "GUEST", SKY, SKY_SOFT,
        ["Search and filter the event catalog",
         "Register in one click when seats remain",
         "Cancel a registration anytime"],
    )

    # =====================================================================
    # Slide 3 — Architecture
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "02  ·  ARCHITECTURE", "How the pieces fit together",
               "A lightweight Flask API serves the UI and talks to Supabase over its REST layer.")
    add_footer(s, 3, "Architecture")

    boxes = [
        ("Browser UI", "HTML · CSS · vanilla JS", "Event feed, modals, search and persona switcher.", INDIGO),
        ("Flask API", "app.py · JSON endpoints", "Request validation, business rules and error handling.", VIOLET),
        ("Supabase", "PostgREST + RLS", "Data API over Postgres with row-level security.", EMERALD),
        ("PostgreSQL", "3 relational tables", "users, events and registrations with constraints and indexes.", SKY),
    ]
    bw, bh = 2.7, 1.72
    gap = 0.44
    bx = MX
    for i, (title, tag, desc, accent) in enumerate(boxes):
        w = bw
        add_shape(s, bx, 1.9, w, bh, fill=WHITE, line=LINE, rounded=True, radius=0.09, shadow=True)
        # top accent bar
        add_shape(s, bx + 0.26, 2.12, 0.5, 0.08, fill=accent, rounded=True, radius=0.5)
        text_box(s, bx + 0.26, 2.3, w - 0.45, 0.3,
                 [{"text": title, "size": 14, "bold": True, "color": INK}])
        text_box(s, bx + 0.26, 2.62, w - 0.45, 0.25,
                 [{"text": tag, "size": 10.5, "bold": True, "color": accent}])
        text_box(s, bx + 0.26, 2.92, w - 0.45, 0.6,
                 [{"text": desc, "size": 10, "color": MUTED, "line_spacing": 1.15}])
        if i < 3:
            arrow_right(s, bx + w + 0.07, 2.6, w=0.3, h=0.3, color="A5B4FC")
        bx += w + gap

    # Read path card
    rx, ry, rw, rh = MX, 4.0, 5.95, 2.68
    add_shape(s, rx, ry, rw, rh, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    pill(s, rx + 0.3, ry + 0.26, 2.25, 0.32, "READ PATH  ·  PUBLISHABLE KEY", SKY_SOFT, SKY, size=9)
    read_steps = [
        "Browser calls GET /api/events on Flask.",
        "Flask selects users, events and registrations via Supabase.",
        "Rows are joined in Python into one feed with organizer + attendee data.",
        "UI renders cards, capacity bars and status pills from the JSON.",
    ]
    ly = ry + 0.82
    for i, step in enumerate(read_steps, 1):
        badge(s, rx + 0.32, ly - 0.02, 0.24, str(i), SKY_SOFT, SKY, font_size=9, radius=0.5)
        text_box(s, rx + 0.68, ly - 0.04, rw - 0.95, 0.4,
                 [{"text": step, "size": 10.5, "color": INK_SOFT, "line_spacing": 1.12}])
        ly += 0.44
    text_box(s, rx + 0.32, ry + rh - 0.36, rw - 0.6, 0.25,
             [{"text": "Reads are governed by Supabase RLS — this key cannot modify rows.",
               "size": 9, "italic": True, "color": MUTED}])

    # Write path card
    wx = 6.78
    add_shape(s, wx, ry, rw, rh, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    pill(s, wx + 0.3, ry + 0.26, 2.65, 0.32, "WRITE PATH  ·  SECRET KEY (SERVER ONLY)", EMERALD_SOFT, EMERALD, size=9)
    write_steps = [
        "Organizer or attendee triggers create / register / close / delete.",
        "Flask validates input and checks status, duplicates and capacity.",
        "Write client uses SUPABASE_SERVICE_ROLE_KEY to bypass RLS safely.",
        "Postgres inserts or updates the row; the feed is reloaded.",
    ]
    ly = ry + 0.82
    for i, step in enumerate(write_steps, 1):
        badge(s, wx + 0.32, ly - 0.02, 0.24, str(i), EMERALD_SOFT, EMERALD, font_size=9, radius=0.5)
        text_box(s, wx + 0.68, ly - 0.04, rw - 0.95, 0.4,
                 [{"text": step, "size": 10.5, "color": INK_SOFT, "line_spacing": 1.12}])
        ly += 0.44
    text_box(s, wx + 0.32, ry + rh - 0.36, rw - 0.6, 0.25,
             [{"text": "No secret key? Writes return 403 and the UI runs in read-only mode.",
               "size": 9, "italic": True, "color": AMBER}])

    # =====================================================================
    # Slide 4 — Main workflow
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "03  ·  MAIN WORKFLOW", "The attendee & organizer journey",
               "Every action maps to a small REST call and a database change — all visible in the same feed.")
    add_footer(s, 4, "Main workflow")

    steps = [
        ("1", "Browse", "Attendee opens the feed, searches and filters Open / Full / Closed.", "GET /api/events", INDIGO, INDIGO_SOFT),
        ("2", "Register", "Clicks Register; Flask checks event status, duplicates and remaining seats.", "POST /api/events/:id/register", VIOLET, VIOLET_SOFT),
        ("3", "Confirmed", "A registration row is created; counts, bars and avatars update everywhere.", "201 Created", EMERALD, EMERALD_SOFT),
        ("4", "Manage", "Organizer reviews the attendee list, closes or reopens registration.", "PATCH /api/events/:id", SKY, SKY_SOFT),
        ("5", "Wrap-up", "Attendee cancels, or organizer deletes the event with its registrations.", "DELETE /api/events/:id", AMBER, AMBER_SOFT),
    ]
    cw = 2.15
    cgap = 0.34
    cx = MX
    cy, ch = 1.95, 3.95
    for i, (num, title, desc, endpoint, accent, soft) in enumerate(steps):
        add_shape(s, cx, cy, cw, ch, fill=WHITE, line=LINE, rounded=True, radius=0.08, shadow=True)
        add_shape(s, cx, cy, cw, 0.1, fill=accent, rounded=True, radius=0.4)
        badge(s, cx + 0.24, cy + 0.34, 0.52, num, accent, WHITE, font_size=16, radius=0.5)
        text_box(s, cx + 0.24, cy + 1.06, cw - 0.48, 0.32,
                 [{"text": title, "size": 15, "bold": True, "color": INK}])
        text_box(s, cx + 0.24, cy + 1.45, cw - 0.46, 1.35,
                 [{"text": desc, "size": 10.5, "color": MUTED, "line_spacing": 1.25}])
        code_chip(s, cx + 0.2, cy + ch - 0.72, cw - 0.4, 0.46, endpoint, fill=soft, color=accent, size=7.8)
        if i < 4:
            arrow_right(s, cx + cw + 0.02, cy + 1.4, w=0.3, h=0.26, color="C7D2FE")
        cx += cw + cgap

    note = add_shape(s, MX, 6.12, CW, 0.58, fill=INDIGO_SOFT, line=None, rounded=True, radius=0.22)
    shape_text(
        note,
        "Single source of truth  ·  after every action the UI re-fetches GET /api/events, so capacity and status always stay in sync.",
        size=10.5, color="3730A3", bold=True, margins=(0.2, 0.2, 0, 0),
    )

    # =====================================================================
    # Slide 5 — Organizer workflow
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "04  ·  ORGANIZER WORKFLOW", "Hosting an event, start to finish",
               "Organizers create events from the Manage tab, then steer them through their lifecycle.")
    add_footer(s, 5, "Organizer workflow")

    org_steps = [
        ("01", "Pick organizer persona", "Switch account in the top bar. The organizer role unlocks the Manage events tab.", VIOLET, VIOLET_SOFT),
        ("02", "Create the event", "Enter a title and capacity. Flask validates and inserts with status open.", VIOLET, VIOLET_SOFT),
        ("03", "It goes live", "The event appears instantly in Discover for every attendee, sorted with open events first.", VIOLET, VIOLET_SOFT),
        ("04", "Track attendees", "The details modal lists every registration with email, role and signup time.", VIOLET, VIOLET_SOFT),
        ("05", "Close or reopen", "PATCH status between open and closed. Closed events reject new registrations.", VIOLET, VIOLET_SOFT),
        ("06", "Delete the event", "Confirm once: registrations are removed first, then the event row itself.", VIOLET, VIOLET_SOFT),
    ]
    w, h = 3.86, 2.18
    gx, gy = 0.27, 0.27
    for idx, (num, title, desc, accent, soft) in enumerate(org_steps):
        col, row = idx % 3, idx // 3
        x = MX + col * (w + gx)
        y = 1.92 + row * (h + gy)
        add_shape(s, x, y, w, h, fill=WHITE, line=LINE, rounded=True, radius=0.08, shadow=True)
        badge(s, x + 0.26, y + 0.26, 0.42, num, soft, accent, font_size=11, radius=0.3)
        text_box(s, x + 0.82, y + 0.28, w - 1.05, 0.34,
                 [{"text": title, "size": 13.5, "bold": True, "color": INK}])
        text_box(s, x + 0.26, y + 0.85, w - 0.52, 1.1,
                 [{"text": desc, "size": 10.5, "color": MUTED, "line_spacing": 1.22}])
    # guardrail footer strip on slide content? cards fill to 6.53; fine.

    # =====================================================================
    # Slide 6 — Attendee workflow
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "05  ·  ATTENDEE WORKFLOW", "Finding and joining an event",
               "Attendees browse the catalog and reserve a seat in one click.")
    add_footer(s, 6, "Attendee workflow")

    attendee_steps = [
        ("01", "Discover", "Search by title, organizer or attendee, and filter by Open, Full or Closed."),
        ("02", "Inspect", "Open Details for host, capacity, seats left, progress bar and attendee list."),
        ("03", "Register", "One click calls POST /api/events/:id/register with the current user id."),
        ("04", "Track", "The event shows up under My registrations with a Cancel option."),
        ("05", "Cancel", "DELETE /api/events/:id/register/:user_id removes the row and frees the seat."),
    ]
    lx, lw = MX, 7.15
    row_h, row_gap = 0.78, 0.14
    ly = 1.92
    for num, title, desc in attendee_steps:
        add_shape(s, lx, ly, lw, row_h, fill=WHITE, line=LINE, rounded=True, radius=0.12, shadow=True)
        badge(s, lx + 0.2, ly + 0.17, 0.42, num, SKY_SOFT, SKY, font_size=11, radius=0.5)
        text_box(s, lx + 0.8, ly + 0.13, 1.45, 0.3,
                 [{"text": title, "size": 12.5, "bold": True, "color": INK}])
        text_box(s, lx + 2.18, ly + 0.12, lw - 2.38, 0.52,
                 [{"text": desc, "size": 10.3, "color": MUTED, "line_spacing": 1.1}], anchor=MSO_ANCHOR.MIDDLE)
        ly += row_h + row_gap

    # server-side checks card
    rx, rw = 8.05, 4.68
    add_shape(s, rx, 1.92, rw, 4.62, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    pill(s, rx + 0.28, 2.16, 1.75, 0.3, "SERVER-SIDE CHECKS", EMERALD_SOFT, EMERALD, size=8.5)
    text_box(s, rx + 0.28, 2.58, rw - 0.56, 0.32,
             [{"text": "Every registration is validated", "size": 13.5, "bold": True, "color": INK}])
    checks = [
        ("Event exists", "404 if the id is unknown"),
        ("Status is open", "409 if closed or cancelled"),
        ("Not already registered", "409 duplicate guard + DB constraint"),
        ("Seats remaining", "409 when registered = capacity"),
    ]
    cy = 3.08
    for head, sub in checks:
        badge(s, rx + 0.3, cy + 0.02, 0.26, "✓", EMERALD_SOFT, EMERALD, font_size=10, radius=0.5)
        text_box(s, rx + 0.68, cy - 0.03, rw - 0.95, 0.26,
                 [{"text": head, "size": 10.8, "bold": True, "color": INK}])
        text_box(s, rx + 0.68, cy + 0.21, rw - 0.95, 0.24,
                 [{"text": sub, "size": 9.2, "color": MUTED}])
        cy += 0.68
    warn = add_shape(s, rx + 0.28, 5.95, rw - 0.56, 0.42, fill=AMBER_SOFT, line=None,
                     rounded=True, radius=0.25)
    shape_text(warn, "Errors surface as a toast + inline message", size=9.5, color=AMBER, bold=True)

    # =====================================================================
    # Slide 7 — Data model
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "06  ·  DATA MODEL", "Three tables power everything",
               "A compact Supabase Postgres schema with foreign keys and a unique registration constraint.")
    add_footer(s, 7, "Data model")

    def table_card(x, y, w, h, name, color, soft, rows):
        add_shape(s, x, y, w, h, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
        head = add_shape(s, x, y, w, 0.52, fill=color, rounded=True, radius=0.07)
        # square off bottom corners by overlaying strip
        add_shape(s, x + 0.02, y + 0.3, w - 0.04, 0.24, fill=color, rounded=False)
        text_box(s, x + 0.24, y + 0.13, w - 0.48, 0.3,
                 [{"text": name, "size": 13, "bold": True, "color": WHITE, "font": MONO}])
        ry = y + 0.72
        for col, detail in rows:
            text_box(s, x + 0.22, ry, 1.38, 0.28,
                     [{"text": col, "size": 10.2, "bold": True, "color": INK, "font": MONO}])
            text_box(s, x + 1.58, ry + 0.015, w - 1.8, 0.28,
                     [{"text": detail, "size": 8.4, "color": MUTED, "font": MONO}])
            add_line(s, x + 0.24, ry + 0.37, x + w - 0.24, ry + 0.37, color="F1F5F9", width=0.75)
            ry += 0.49

    table_card(MX, 1.95, 3.55, 3.55, "users", INDIGO, INDIGO_SOFT, [
        ("id", "uuid · PK"),
        ("email", "text · unique"),
        ("role", "text · attendee/organizer"),
    ])
    table_card(4.89, 1.95, 3.55, 3.55, "events", VIOLET, VIOLET_SOFT, [
        ("id", "uuid · PK"),
        ("organizer_id", "uuid → users.id"),
        ("title", "text · event name"),
        ("capacity", "int · max seats"),
        ("status", "text · open/closed"),
    ])
    table_card(9.18, 1.95, 3.55, 3.55, "registrations", EMERALD, EMERALD_SOFT, [
        ("id", "uuid · PK"),
        ("user_id", "uuid → users.id"),
        ("event_id", "uuid → events.id"),
        ("created_at", "timestamptz · now()"),
    ])

    # relationship labels between cards
    arrow_right(s, 4.23, 3.25, w=0.52, h=0.3, color="C7D2FE")
    text_box(s, 4.08, 2.88, 0.85, 0.25,
             [{"text": "hosts 1:N", "size": 8.5, "color": INDIGO, "bold": True, "align": PP_ALIGN.CENTER}])
    arrow_right(s, 8.52, 3.25, w=0.52, h=0.3, color="C7D2FE")
    text_box(s, 8.36, 2.88, 0.85, 0.25,
             [{"text": "has 1:N", "size": 8.5, "color": VIOLET, "bold": True, "align": PP_ALIGN.CENTER}])

    note = add_shape(s, MX, 5.72, CW, 1.0, fill=WHITE, line=LINE, rounded=True, radius=0.14, shadow=True)
    text_box(s, MX + 0.3, 5.87, CW - 0.6, 0.28,
             [{"runs": [("Guardrails baked into the schema", {"size": 12, "bold": True, "color": INK})]}])
    text_box(s, MX + 0.3, 6.16, CW - 0.6, 0.42,
             [{"runs": [
                 ("UNIQUE(event_id, user_id)", {"bold": True, "color": EMERALD, "font": MONO, "size": 10}),
                 (" prevents double registration   ·   ", {"color": MUTED, "size": 10}),
                 ("user_id / event_id", {"bold": True, "color": EMERALD, "font": MONO, "size": 10}),
                 (" resolve to users and events   ·   deletes cascade to registrations   ·   indexed foreign keys keep joins fast",
                  {"color": MUTED, "size": 10}),
             ], "size": 10}])

    # =====================================================================
    # Slide 8 — Status & business rules
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "07  ·  BUSINESS RULES", "Status, capacity and guardrails",
               "Effective status is computed on every read so the UI never shows stale seats.")
    add_footer(s, 8, "Business rules")

    # left card: status derivation
    lx, lw = MX, 6.0
    add_shape(s, lx, 1.92, lw, 4.8, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    text_box(s, lx + 0.3, 2.15, lw - 0.6, 0.32,
             [{"text": "How an event's status is derived", "size": 14.5, "bold": True, "color": INK}])

    stat_defs = [
        ("OPEN", EMERALD_SOFT, EMERALD, "accepting sign-ups"),
        ("FULL", AMBER_SOFT, AMBER, "derived: seats = capacity"),
        ("CLOSED", "E2E8F0", "334155", "blocked; can reopen"),
    ]
    sx = lx + 0.3
    for i, (label, bg, fg, sub) in enumerate(stat_defs):
        card = add_shape(s, sx, 2.65, 1.62, 1.02, fill=bg, line=None, rounded=True, radius=0.16)
        text_box(s, sx, 2.78, 1.62, 0.28,
                 [{"text": label, "size": 11, "bold": True, "color": fg, "align": PP_ALIGN.CENTER}])
        text_box(s, sx + 0.08, 3.08, 1.46, 0.46,
                 [{"text": sub, "size": 8.5, "color": fg, "align": PP_ALIGN.CENTER, "line_spacing": 1.05}])
        if i < 2:
            arrow_right(s, sx + 1.66, 3.02, w=0.26, h=0.24, color="CBD5E1")
        sx += 1.92

    rules = [
        ("Stored status", "open, closed or cancelled lives on the events row."),
        ("Full is derived, not saved", "status = open and registrations ≥ capacity shows as Full."),
        ("Closed / cancelled", "New registrations are rejected with 409; the organizer can reopen."),
        ("Cancel frees a seat", "Deleting a registration recomputes the bar and flips Full back to Open."),
    ]
    ry = 3.95
    for head, desc in rules:
        badge(s, lx + 0.3, ry + 0.03, 0.16, "", INDIGO, WHITE, radius=0.5)
        text_box(s, lx + 0.58, ry - 0.03, lw - 0.9, 0.26,
                 [{"runs": [(head + "  —  ", {"size": 10.8, "bold": True, "color": INK}),
                            (desc, {"size": 10.3, "color": MUTED})]}])
        ry += 0.62

    # right card: guardrails
    rx, rw = 6.72, 6.01
    add_shape(s, rx, 1.92, rw, 4.8, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    text_box(s, rx + 0.3, 2.15, rw - 0.6, 0.32,
             [{"text": "Guardrails on every write", "size": 14.5, "bold": True, "color": INK}])
    guards = [
        ("Only organizers create events", "Role is checked server-side; attendees get 403."),
        ("Input validation", "Title at least 3 characters; capacity between 1 and 10,000."),
        ("No duplicate registrations", "Checked in Flask and enforced by the unique constraint (409)."),
        ("No overbooking", "Seats are counted before insert; full events return 409."),
        ("Missing secret key is explicit", "RLS blocks the write and the API returns a clear 403 message."),
    ]
    gy = 2.68
    for head, desc in guards:
        badge(s, rx + 0.3, gy + 0.04, 0.28, "✓", EMERALD_SOFT, EMERALD, font_size=10, radius=0.5)
        text_box(s, rx + 0.7, gy - 0.02, rw - 1.0, 0.26,
                 [{"text": head, "size": 11, "bold": True, "color": INK}])
        text_box(s, rx + 0.7, gy + 0.22, rw - 1.0, 0.24,
                 [{"text": desc, "size": 9.5, "color": MUTED}])
        gy += 0.73

    # =====================================================================
    # Slide 9 — Security & scaling
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "08  ·  SECURITY & SCALING", "Safe by default, ready to grow",
               "Keys stay on the server, RLS guards the data, and the app tier stays stateless.")
    add_footer(s, 9, "Security & scaling")

    lx, lw = MX, 5.9
    add_shape(s, lx, 1.92, lw, 4.05, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    pill(s, lx + 0.3, 2.15, 1.55, 0.3, "CURRENT SETUP", INDIGO_SOFT, INDIGO, size=8.5)
    current = [
        ("Publishable key on Flask", "Reads only; Supabase RLS decides what rows are visible."),
        ("Secret key stays server-side", "Used only for writes via write_supabase; never sent to the browser."),
        ("Explicit read-only fallback", "Without the secret key, UI shows a banner and /health reports writes_enabled=false."),
        ("Demo persona switcher", "Stand-in for real auth today — not a security boundary."),
    ]
    cy = 2.64
    for head, desc in current:
        badge(s, lx + 0.3, cy + 0.03, 0.18, "", INDIGO, WHITE, radius=0.5)
        text_box(s, lx + 0.6, cy - 0.03, lw - 0.85, 0.64,
                 [{"runs": [(head, {"size": 11, "bold": True, "color": INK})], "size": 11},
                  {"runs": [(desc, {"size": 9.8, "color": MUTED})], "size": 9.8, "line_spacing": 1.1}])
        cy += 0.82

    rx, rw = 6.78, 5.95
    add_shape(s, rx, 1.92, rw, 4.05, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    pill(s, rx + 0.3, 2.15, 1.85, 0.3, "PRODUCTION ROADMAP", EMERALD_SOFT, EMERALD, size=8.5)
    roadmap = [
        ("01", "Supabase Auth + RLS", "Verify JWTs in Flask; policies keyed on auth.uid() and app_metadata roles."),
        ("02", "Gunicorn + Docker", "Run behind Nginx or a load balancer; turn debug off; add health checks."),
        ("03", "Redis + background jobs", "Cache hot feeds, rate-limit writes, queue reminders and emails."),
        ("04", "Observability", "Structured logs, error tracking, latency and database metrics."),
    ]
    ry = 2.64
    for num, head, desc in roadmap:
        badge(s, rx + 0.3, ry + 0.02, 0.36, num, EMERALD_SOFT, EMERALD, font_size=9.5, radius=0.35)
        text_box(s, rx + 0.82, ry - 0.03, rw - 1.1, 0.26,
                 [{"text": head, "size": 11, "bold": True, "color": INK}])
        text_box(s, rx + 0.82, ry + 0.21, rw - 1.1, 0.42,
                 [{"text": desc, "size": 9.5, "color": MUTED, "line_spacing": 1.08}])
        ry += 0.82

    strip = add_shape(s, MX, 6.2, CW, 0.56, fill=INDIGO_SOFT, line=None, rounded=True, radius=0.24)
    shape_text(
        strip,
        "Horizontal scaling path  ·  stateless Flask workers + managed Supabase Postgres  ·  add instances behind a load balancer as traffic grows",
        size=10.3, color="3730A3", bold=True, margins=(0.2, 0.2, 0, 0),
    )

    # =====================================================================
    # Slide 10 — Run & verify
    # =====================================================================
    s = new_slide(prs)
    add_header(s, "09  ·  RUN IT", "Run, verify and explore",
               "The whole stack runs locally with a single command.")
    add_footer(s, 10, "Run & verify")

    # code terminal card
    tx, ty, tw, th = MX, 1.9, 6.55, 2.35
    add_shape(s, tx, ty, tw, th, fill=DARK, line=None, rounded=True, radius=0.07, shadow=True)
    for i, col in enumerate(["F87171", "FBBF24", "34D399"]):
        add_shape(s, tx + 0.26 + i * 0.22, ty + 0.22, 0.1, 0.1, fill=col, rounded=False,
                  shape_type=MSO_SHAPE.OVAL)
    text_box(s, tx + 1.05, ty + 0.17, tw - 1.3, 0.22,
             [{"text": "bash — CampusConnect", "size": 9, "color": "94A3B8", "font": MONO}])
    code_lines = [
        [("$ ", {"color": "64748B"}), ("cd /home/lenovo/CampusConnect/Backend", {"color": "F8FAFC"})],
        [("$ ", {"color": "64748B"}), ("/home/lenovo/CampusConnect/Backend/.venv/bin/python app.py", {"color": "F8FAFC"})],
        [("  ", {}), ("→ Running on http://127.0.0.1:5001", {"color": "5EEAD4"})],
        [("$ ", {"color": "64748B"}), ("curl http://127.0.0.1:5001/health", {"color": "F8FAFC"})],
        [("  ", {}), ('{"status":"ok","database":true,"writes_enabled":false}', {"color": "A5B4FC"})],
    ]
    text_box(s, tx + 0.3, ty + 0.56, tw - 0.55, th - 0.7,
             [{"runs": line, "size": 9.6, "font": MONO, "space_after": 5, "line_spacing": 1.05}
              for line in code_lines])

    # env card
    ex, ey, ew, eh = MX, 4.5, 6.55, 1.85
    add_shape(s, ex, ey, ew, eh, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    text_box(s, ex + 0.3, ey + 0.2, ew - 0.6, 0.28,
             [{"text": "Backend/.env", "size": 11.5, "bold": True, "color": INK, "font": MONO}])
    env_lines = [
        ("NEXT_PUBLIC_SUPABASE_URL", "your project URL", SKY),
        ("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY", "reads (RLS enforced)", SKY),
        ("SUPABASE_SERVICE_ROLE_KEY", "optional · unlocks writes", EMERALD),
    ]
    ly = ey + 0.58
    for key, note, col in env_lines:
        text_box(s, ex + 0.3, ly, 3.8, 0.26,
                 [{"text": key, "size": 9.6, "bold": True, "color": col, "font": MONO}])
        text_box(s, ex + 4.1, ly, ew - 4.4, 0.26,
                 [{"text": note, "size": 9.5, "color": MUTED, "align": PP_ALIGN.RIGHT}])
        ly += 0.36

    # try-the-flow card
    rx, ry, rw, rh = 7.45, 1.9, 5.28, 4.45
    add_shape(s, rx, ry, rw, rh, fill=WHITE, line=LINE, rounded=True, radius=0.07, shadow=True)
    text_box(s, rx + 0.3, ry + 0.22, rw - 0.6, 0.32,
             [{"text": "Try the flow", "size": 15, "bold": True, "color": INK}])
    flow = [
        "Open the feed as demo.asha@example.com (attendee).",
        "Search “Python” and open Details to see seats and attendees.",
        "Switch to demo.organizer@example.com and open Manage events.",
        "Create an event, then close or reopen it.",
        "Add SUPABASE_SERVICE_ROLE_KEY to .env, restart, and watch writes go live.",
    ]
    fy = ry + 0.72
    for i, step in enumerate(flow, 1):
        badge(s, rx + 0.3, fy, 0.36, str(i), INDIGO_SOFT, INDIGO, font_size=10, radius=0.5)
        text_box(s, rx + 0.82, fy - 0.03, rw - 1.12, 0.62,
                 [{"text": step, "size": 10.4, "color": INK_SOFT, "line_spacing": 1.15}])
        fy += 0.72

    # closing gradient bar
    band = add_shape(s, MX, 6.5, CW, 0.45, fill=INDIGO, line=None, rounded=True, radius=0.35)
    band.fill.gradient()
    band.fill.gradient_angle = 0
    stops = band.fill.gradient_stops
    stops[0].color.rgb = rgb(INDIGO)
    stops[1].color.rgb = rgb(VIOLET)
    shape_text(band, "CampusConnect  —  campus events, simplified.", size=11.5, color=WHITE,
               bold=True, margins=(0.2, 0.2, 0, 0))

    prs.save(OUT)
    print(f"Saved {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build()
