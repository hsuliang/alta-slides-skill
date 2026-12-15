#!/usr/bin/env python3
"""
alta-slides V1.0 — Dual-Mode 16:9 PPTX Builder

Modes:
1. `--mode images`:
   Packages 16:9 slide images (Slide_01.png, Slide_02.png, ...) into a full-bleed
   16:9 PowerPoint (.pptx) deck with optional speaker notes.

2. `--mode editable`:
   Builds an editable-text 16:9 PowerPoint (.pptx) deck from a JSON specification,
   strictly enforcing locked global typography across all slides (never shrinking
   per-slide font sizes to cram overflow text; instead emits overflow warnings).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

SLIDE_W_IN = 13.333
SLIDE_H_IN = 7.5

DEFAULT_THEME: dict[str, str] = {
    "background": "#FFFFFF",
    "surface": "#F5F7FA",
    "primary": "#1E3A8A",
    "accent": "#2563EB",
    "text_primary": "#1F2937",
    "text_secondary": "#4B5563",
    "text_muted": "#6B7280",
    "cover_background": "#0F172A",
    "cover_text": "#FFFFFF",
    "section_background": "#1E3A8A",
    "section_text": "#FFFFFF",
}

DEFAULT_TYPOGRAPHY: dict[str, dict[str, Any]] = {
    "primary_font": "PingFang TC",
    "accent_font": "Menlo",
    "roles": {
        "cover_title": {"size_pt": 44, "bold": True, "line_spacing": 1.15, "color": "#FFFFFF"},
        "section_title": {"size_pt": 38, "bold": True, "line_spacing": 1.2, "color": "#FFFFFF"},
        "page_title": {"size_pt": 28, "bold": True, "line_spacing": 1.2, "color": "#1E3A8A"},
        "subtitle": {"size_pt": 20, "bold": False, "line_spacing": 1.3, "color": "#4B5563"},
        "body": {"size_pt": 18, "bold": False, "line_spacing": 1.35, "color": "#1F2937"},
        "caption": {"size_pt": 13, "bold": False, "line_spacing": 1.2, "color": "#6B7280"},
    },
}


def hex_to_rgb(color_hex: str) -> RGBColor:
    c = color_hex.strip().lstrip("#")
    if len(c) != 6:
        raise ValueError(f"Invalid hex color: {color_hex}")
    return RGBColor(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def natural_sort_key(path: Path) -> list[Any]:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def set_slide_bg(slide: Any, color_hex: str) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = hex_to_rgb(color_hex)


def add_picture_fit(
    slide: Any,
    img_path: Path,
    box_left_in: float,
    box_top_in: float,
    box_w_in: float,
    box_h_in: float,
) -> None:
    """Place an image inside the given box preserving aspect ratio (no cropping/stretching)."""
    with Image.open(img_path) as im:
        img_w, img_h = im.size
    img_ratio = img_w / img_h
    box_ratio = box_w_in / box_h_in

    if abs(img_ratio - box_ratio) < 0.02:
        left, top, width, height = box_left_in, box_top_in, box_w_in, box_h_in
    elif img_ratio > box_ratio:
        width = box_w_in
        height = box_w_in / img_ratio
        left = box_left_in
        top = box_top_in + (box_h_in - height) / 2.0
    else:
        height = box_h_in
        width = box_h_in * img_ratio
        top = box_top_in
        left = box_left_in + (box_w_in - width) / 2.0

    slide.shapes.add_picture(
        str(img_path),
        Inches(left),
        Inches(top),
        width=Inches(width),
        height=Inches(height),
    )


def apply_run_style(
    run: Any,
    font_name: str,
    role_spec: dict[str, Any],
    color_override: str | None = None,
) -> None:
    run.font.name = role_spec.get("font_name") or font_name
    run.font.size = Pt(float(role_spec["size_pt"]))
    run.font.bold = bool(role_spec.get("bold", False))
    color_hex = color_override or role_spec.get("color", "#1F2937")
    run.font.color.rgb = hex_to_rgb(color_hex)


def add_textbox(
    slide: Any,
    text_items: list[str],
    left_in: float,
    top_in: float,
    width_in: float,
    height_in: float,
    font_name: str,
    role_spec: dict[str, Any],
    align: PP_ALIGN = PP_ALIGN.LEFT,
    bullet: bool = False,
    color_override: str | None = None,
    vertical_anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    space_after_pt: float = 8.0,
) -> None:
    tb = slide.shapes.add_textbox(
        Inches(left_in), Inches(top_in), Inches(width_in), Inches(height_in)
    )
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = vertical_anchor
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)

    line_spacing = float(role_spec.get("line_spacing", 1.3))

    for idx, item in enumerate(text_items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after_pt)
        prefix = "• " if bullet else ""
        run = p.add_run()
        run.text = f"{prefix}{item}"
        apply_run_style(run, font_name, role_spec, color_override=color_override)


def add_speaker_notes(slide: Any, notes: str) -> None:
    if not notes.strip():
        return
    notes_slide = slide.notes_slide
    notes_tf = notes_slide.notes_text_frame
    notes_tf.text = notes.strip()


def build_from_images(
    images: list[Path],
    out_path: Path,
    notes_map: dict[str, str] | None = None,
    bg_hex: str = "#000000",
) -> dict[str, Any]:
    if not images:
        raise ValueError("No images found to build PPTX.")

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    blank_layout = prs.slide_layouts[6]

    notes_map = notes_map or {}
    for idx, img_path in enumerate(images, start=1):
        slide = prs.slides.add_slide(blank_layout)
        set_slide_bg(slide, bg_hex)
        add_picture_fit(slide, img_path, 0.0, 0.0, SLIDE_W_IN, SLIDE_H_IN)
        note = notes_map.get(str(idx)) or notes_map.get(img_path.name) or ""
        if note:
            add_speaker_notes(slide, note)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return {
        "mode": "images",
        "slide_count": len(images),
        "output_path": str(out_path.resolve()),
    }


def merge_typography(spec_typo: dict[str, Any] | None) -> dict[str, Any]:
    merged = json.loads(json.dumps(DEFAULT_TYPOGRAPHY))
    if not spec_typo:
        return merged
    if "primary_font" in spec_typo:
        merged["primary_font"] = spec_typo["primary_font"]
    if "accent_font" in spec_typo:
        merged["accent_font"] = spec_typo["accent_font"]
    for role, cfg in (spec_typo.get("roles") or {}).items():
        if role in merged["roles"]:
            merged["roles"][role].update(cfg)
        else:
            merged["roles"][role] = cfg
    return merged


def merge_theme(spec_theme: dict[str, Any] | None) -> dict[str, str]:
    merged = dict(DEFAULT_THEME)
    if spec_theme:
        merged.update(spec_theme)
    return merged


def build_editable(spec_path: Path, out_path: Path) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    theme = merge_theme(spec.get("theme"))
    typo = merge_typography(spec.get("global_typography"))
    primary_font: str = typo["primary_font"]
    roles: dict[str, dict[str, Any]] = typo["roles"]
    slides_data: list[dict[str, Any]] = spec.get("slides") or []

    if not slides_data:
        raise ValueError("Specification JSON has no 'slides' entries.")

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W_IN)
    prs.slide_height = Inches(SLIDE_H_IN)
    blank_layout = prs.slide_layouts[6]

    warnings: list[str] = []
    base_dir = spec_path.parent

    for idx, s in enumerate(slides_data, start=1):
        slide = prs.slides.add_slide(blank_layout)
        stype = (s.get("type") or "content").lower()
        title = (s.get("title") or "").strip()
        subtitle = (s.get("subtitle") or "").strip()
        bullets: list[str] = [str(b).strip() for b in (s.get("bullets") or []) if str(b).strip()]
        paragraphs: list[str] = [str(p).strip() for p in (s.get("paragraphs") or []) if str(p).strip()]
        caption = (s.get("caption") or "").strip()
        footer = (s.get("footer") or spec.get("footer") or "").strip()
        notes = (s.get("notes") or "").strip()

        bg_image = s.get("background_image")
        side_image = s.get("image")

        # Resolve relative image paths against spec directory
        def resolve_img(p_str: str | None) -> Path | None:
            if not p_str:
                return None
            p = Path(p_str)
            if not p.is_absolute():
                p = base_dir / p
            return p if p.exists() else None

        bg_img_path = resolve_img(bg_image)
        side_img_path = resolve_img(side_image)

        # Overflow check (never shrink global font size; warn instead)
        total_body_chars = sum(len(x) for x in bullets) + sum(len(x) for x in paragraphs)
        if stype not in {"cover", "section"} and (len(bullets) > 7 or total_body_chars > 380):
            warnings.append(
                f"Slide {idx} ('{title}') has dense text ({len(bullets)} bullets, {total_body_chars} chars). "
                "Per global typography rules, font size was NOT shrunk—consider splitting into 2 slides."
            )

        if stype == "cover":
            set_slide_bg(slide, theme["cover_background"])
            if bg_img_path:
                add_picture_fit(slide, bg_img_path, 0.0, 0.0, SLIDE_W_IN, SLIDE_H_IN)
            # Accent bar
            bar = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Inches(0.9), Inches(2.1), Inches(1.2), Inches(0.1)
            )
            bar.fill.solid()
            bar.fill.fore_color.rgb = hex_to_rgb(theme["accent"])
            bar.line.fill.background()

            text_w = 7.4 if side_img_path else 11.4
            if title:
                add_textbox(
                    slide,
                    [title],
                    0.9,
                    2.4,
                    text_w,
                    2.2,
                    primary_font,
                    roles["cover_title"],
                    color_override=theme["cover_text"],
                )
            if subtitle:
                add_textbox(
                    slide,
                    [subtitle],
                    0.9,
                    4.7,
                    text_w,
                    1.2,
                    primary_font,
                    roles["subtitle"],
                    color_override="#CBD5E1",
                )
            if side_img_path:
                add_picture_fit(slide, side_img_path, 8.6, 1.0, 4.1, 5.5)

        elif stype == "section":
            set_slide_bg(slide, theme["section_background"])
            if bg_img_path:
                add_picture_fit(slide, bg_img_path, 0.0, 0.0, SLIDE_W_IN, SLIDE_H_IN)
            if title:
                add_textbox(
                    slide,
                    [title],
                    1.0,
                    2.6,
                    11.3,
                    1.8,
                    primary_font,
                    roles["section_title"],
                    align=PP_ALIGN.CENTER,
                    color_override=theme["section_text"],
                    vertical_anchor=MSO_ANCHOR.MIDDLE,
                )
            if subtitle:
                add_textbox(
                    slide,
                    [subtitle],
                    1.5,
                    4.4,
                    10.3,
                    1.0,
                    primary_font,
                    roles["subtitle"],
                    align=PP_ALIGN.CENTER,
                    color_override="#DBEAFE",
                )

        else:
            set_slide_bg(slide, theme["background"])
            if bg_img_path:
                add_picture_fit(slide, bg_img_path, 0.0, 0.0, SLIDE_W_IN, SLIDE_H_IN)

            # Top accent bar
            top_bar = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Inches(0.0), Inches(0.0), Inches(SLIDE_W_IN), Inches(0.09)
            )
            top_bar.fill.solid()
            top_bar.fill.fore_color.rgb = hex_to_rgb(theme["accent"])
            top_bar.line.fill.background()

            # Page title
            if title:
                add_textbox(
                    slide,
                    [title],
                    0.8,
                    0.45,
                    11.7,
                    0.85,
                    primary_font,
                    roles["page_title"],
                )

            body_top = 1.45
            if subtitle:
                add_textbox(
                    slide,
                    [subtitle],
                    0.8,
                    1.28,
                    11.7,
                    0.55,
                    primary_font,
                    roles["subtitle"],
                )
                body_top = 1.95

            if stype == "two_column":
                left_items = [str(x) for x in (s.get("left_bullets") or bullets[: len(bullets) // 2])]
                right_items = [str(x) for x in (s.get("right_bullets") or bullets[len(bullets) // 2 :])]
                if left_items:
                    add_textbox(
                        slide, left_items, 0.8, body_top, 5.6, 4.7, primary_font, roles["body"], bullet=True
                    )
                if right_items:
                    add_textbox(
                        slide, right_items, 6.9, body_top, 5.6, 4.7, primary_font, roles["body"], bullet=True
                    )

            elif stype == "image_left" and side_img_path:
                add_picture_fit(slide, side_img_path, 0.8, body_top, 4.6, 4.8)
                content_items = bullets if bullets else paragraphs
                if content_items:
                    add_textbox(
                        slide,
                        content_items,
                        5.8,
                        body_top,
                        6.7,
                        4.8,
                        primary_font,
                        roles["body"],
                        bullet=bool(bullets),
                    )

            elif (stype == "image_right" or side_img_path) and side_img_path:
                content_items = bullets if bullets else paragraphs
                if content_items:
                    add_textbox(
                        slide,
                        content_items,
                        0.8,
                        body_top,
                        6.7,
                        4.8,
                        primary_font,
                        roles["body"],
                        bullet=bool(bullets),
                    )
                add_picture_fit(slide, side_img_path, 7.9, body_top, 4.6, 4.8)

            elif stype == "quote":
                quote_box = slide.shapes.add_shape(
                    MSO_SHAPE.ROUNDED_RECTANGLE,
                    Inches(1.1),
                    Inches(body_top + 0.3),
                    Inches(11.1),
                    Inches(3.6),
                )
                quote_box.fill.solid()
                quote_box.fill.fore_color.rgb = hex_to_rgb(theme["surface"])
                quote_box.line.color.rgb = hex_to_rgb(theme["accent"])
                quote_items = paragraphs if paragraphs else bullets
                if quote_items:
                    add_textbox(
                        slide,
                        quote_items,
                        1.5,
                        body_top + 0.6,
                        10.3,
                        3.0,
                        primary_font,
                        roles["subtitle"],
                        align=PP_ALIGN.CENTER,
                        vertical_anchor=MSO_ANCHOR.MIDDLE,
                        color_override=theme["text_primary"],
                    )
            else:
                content_items = bullets if bullets else paragraphs
                if content_items:
                    add_textbox(
                        slide,
                        content_items,
                        0.8,
                        body_top,
                        11.7,
                        4.8,
                        primary_font,
                        roles["body"],
                        bullet=bool(bullets),
                    )

            if caption:
                add_textbox(
                    slide,
                    [caption],
                    0.8,
                    6.55,
                    9.5,
                    0.4,
                    primary_font,
                    roles["caption"],
                )

            footer_text = f"{footer}  |  {idx} / {len(slides_data)}" if footer else f"{idx} / {len(slides_data)}"
            add_textbox(
                slide,
                [footer_text],
                9.5,
                6.95,
                3.1,
                0.35,
                primary_font,
                roles["caption"],
                align=PP_ALIGN.RIGHT,
            )

        if notes:
            add_speaker_notes(slide, notes)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    return {
        "mode": "editable",
        "slide_count": len(slides_data),
        "primary_font": primary_font,
        "output_path": str(out_path.resolve()),
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 16:9 PPTX presentation.")
    parser.add_argument(
        "--mode",
        choices=["images", "editable"],
        required=True,
        help="'images' for full-bleed 16:9 image deck; 'editable' for locked-typography editable text deck.",
    )
    parser.add_argument("--images-dir", help="Directory containing Slide_*.png/jpg images (images mode)")
    parser.add_argument("--notes-json", help="Optional JSON mapping slide index or filename -> speaker notes")
    parser.add_argument("--spec", help="Path to slides_spec.json (editable mode)")
    parser.add_argument("--out", required=True, help="Output .pptx file path")
    parser.add_argument("--bg", default="#000000", help="Background hex color for images mode (default #000000)")
    args = parser.parse_args()

    out_path = Path(args.out)

    if args.mode == "images":
        if not args.images_dir:
            parser.error("--images-dir is required when --mode images")
        img_dir = Path(args.images_dir)
        exts = {".png", ".jpg", ".jpeg", ".webp"}
        images = sorted(
            (p for p in img_dir.iterdir() if p.is_file() and p.suffix.lower() in exts),
            key=natural_sort_key,
        )
        notes_map: dict[str, str] = {}
        if args.notes_json:
            notes_map = json.loads(Path(args.notes_json).read_text(encoding="utf-8"))
        summary = build_from_images(images, out_path, notes_map=notes_map, bg_hex=args.bg)
    else:
        if not args.spec:
            parser.error("--spec is required when --mode editable")
        summary = build_editable(Path(args.spec), out_path)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
