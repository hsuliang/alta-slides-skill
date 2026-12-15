#!/usr/bin/env python3
"""
alta-slides V1.0 — Source Extractor & Slide Marker Parser

Supports:
- Markdown / Plain text (.md, .txt, .srt)
- Word documents (.docx)
- /alta-transcribe episode directories (auto-reads {stem}.txt + _meta/agy_creative.json)

Automatically detects and strips slide markers such as:
  「投影片封面」「投影片 0」「投影片 XX」「Slide 封面」「Slide 0」「Slide XX」「第 XX 頁」
while extracting any title following full-width `：` or half-width `:`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SLIDE_MARKER_RE = re.compile(
    r"^\s*(?:[#>*\-\s`*]*)"
    r"(?:"
    r"投影片\s*(?:封面|\d+)"
    r"|Slide\s*(?:封面|\d+)"
    r"|第\s*\d+\s*頁"
    r")"
    r"\s*(?:[：:]\s*(?P<title>.+?))?\s*[*`]*\s*$",
    re.IGNORECASE,
)


def strip_markdown_decorations(text: str) -> str:
    """Remove structural markdown symbols without altering core text."""
    t = text.strip()
    t = re.sub(r"^#{1,6}\s+", "", t)
    t = re.sub(r"^\*{1,2}(.+?)\*{1,2}$", r"\1", t)
    return t.strip()


def parse_slide_markers(raw_text: str) -> list[dict[str, Any]]:
    """Split text by explicit slide markers if present."""
    lines = raw_text.splitlines()
    slides: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for line in lines:
        m = SLIDE_MARKER_RE.match(line)
        if m:
            if current is not None:
                current["body"] = "\n".join(current["body_lines"]).strip()
                del current["body_lines"]
                slides.append(current)
            raw_title = (m.group("title") or "").strip()
            clean_title = strip_markdown_decorations(raw_title) if raw_title else ""
            current = {
                "index": len(slides) + 1,
                "title": clean_title,
                "body_lines": [],
            }
        else:
            if current is not None:
                current["body_lines"].append(line)

    if current is not None:
        current["body"] = "\n".join(current["body_lines"]).strip()
        del current["body_lines"]
        slides.append(current)

    return slides


def read_docx(path: Path) -> str:
    try:
        from docx import Document  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "python-docx is not installed. Run with the project's .venv/bin/python (see README.md)."
        ) from exc

    doc = Document(str(path))
    parts: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def read_alta_episode_dir(ep_dir: Path) -> dict[str, Any]:
    """Read /alta-transcribe episode output directory."""
    meta_json_path = ep_dir / "_meta" / "agy_creative.json"
    creative: dict[str, Any] = {}
    if meta_json_path.exists():
        creative = json.loads(meta_json_path.read_text(encoding="utf-8"))

    # Find the main transcript .txt file (non-meta)
    txt_candidates = sorted(
        p for p in ep_dir.glob("*.txt") if not p.name.startswith(".")
    )
    transcript_path = txt_candidates[0] if txt_candidates else None
    transcript_text = (
        transcript_path.read_text(encoding="utf-8") if transcript_path else ""
    )

    seo_data = creative.get("seo_data") or {}
    return {
        "source_type": "alta_episode_dir",
        "episode_dir": str(ep_dir.resolve()),
        "episode_name": transcript_path.stem if transcript_path else ep_dir.name,
        "transcript_path": str(transcript_path.resolve()) if transcript_path else None,
        "has_agy_creative": bool(creative),
        "best_title": creative.get("best_title") or creative.get("blog_title") or ep_dir.name,
        "series_key": creative.get("series_key", ""),
        "yt_desc_plain": creative.get("yt_desc_plain", ""),
        "yt_chapters_plain": creative.get("yt_chapters_plain", ""),
        "tldr_summary": seo_data.get("tldr_summary", ""),
        "faq_items": seo_data.get("faq_items", []),
        "transcript_text": transcript_text,
        "char_count": len(transcript_text),
    }


def extract_source(target: Path) -> dict[str, Any]:
    if not target.exists():
        raise FileNotFoundError(f"Source not found: {target}")

    if target.is_dir():
        return read_alta_episode_dir(target)

    suffix = target.suffix.lower()
    if suffix == ".docx":
        raw_text = read_docx(target)
        source_type = "docx"
    elif suffix in {".md", ".markdown", ".txt", ".srt", ".vtt"}:
        raw_text = target.read_text(encoding="utf-8")
        source_type = suffix.lstrip(".")
    else:
        raise ValueError(
            f"Unsupported file extension '{suffix}'. "
            "Supported: .md, .txt, .docx, .srt, .vtt, or an alta-transcribe episode directory. "
            "(For PDF files, use the Agent's native read_file tool.)"
        )

    detected_slides = parse_slide_markers(raw_text)
    return {
        "source_type": source_type,
        "source_path": str(target.resolve()),
        "title_hint": target.stem,
        "has_explicit_slide_markers": len(detected_slides) > 0,
        "detected_slide_count": len(detected_slides),
        "detected_slides": detected_slides,
        "raw_text": raw_text,
        "char_count": len(raw_text),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Extract presentation source content and parse slide markers."
    )
    parser.add_argument("source", help="Path to .md/.txt/.docx/.srt file or alta-transcribe episode dir")
    parser.add_argument(
        "--out",
        help="Optional path to write JSON output instead of stdout",
    )
    args = parser.parse_args()

    result = extract_source(Path(args.source))
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")
        print(f"Wrote extracted source to {out_path}")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
