#!/usr/bin/env python3
"""
alta-slides V1.3 — Batch 16:9 Slide Image Generator via Gemini Image API

Reads a prompts JSON file, automatically attaches character IP reference,
art style reference, and (for slides >= 2) Slide_01.png as style/font lock,
calls Gemini Image API (default: gemini-3.1-flash-image-preview, 16:9, 1K),
and saves PNGs to <out_dir>/Slide_01.png .. Slide_XX.png.

API key lookup order:
  1. Env var GEMINI_IMAGE_API_KEY
  2. Repo .env GEMINI_IMAGE_API_KEY
  3. ALTA alta_agent/.env GEMINI_IMAGE_API_KEY
  4. Env var GEMINI_API_KEY
  5. Repo .env GEMINI_API_KEY
  6. ALTA alta_agent/.env GEMINI_API_KEY
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_MODEL = "gemini-3.1-flash-image-preview"
DEFAULT_SIZE = "1K"
REPO_ROOT = Path(__file__).resolve().parent.parent
ALTA_ENV_FALLBACK = Path(
    os.environ.get("ALTA_ENV_PATH", str(REPO_ROOT.parent / "ALTA notebooks" / "alta_agent" / ".env"))
)


def load_env_file(env_path: Path) -> dict[str, str]:
    vals: dict[str, str] = {}
    if not env_path.is_file():
        return vals
    for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def resolve_api_key(require: bool = True) -> str:
    local_env = load_env_file(REPO_ROOT / ".env")
    alta_env = load_env_file(ALTA_ENV_FALLBACK)
    for key_name in ("GEMINI_IMAGE_API_KEY", "GEMINI_API_KEY"):
        for source in (os.environ, local_env, alta_env):
            val = (source.get(key_name) or "").strip()
            if val:
                return val
    if require:
        raise SystemExit(
            "❌ 找不到可用的 Gemini API Key！請於環境變數、本專案 .env 或 alta_agent/.env 設定 GEMINI_IMAGE_API_KEY 或 GEMINI_API_KEY。"
        )
    return ""


def call_gemini_image_api(
    api_key: str,
    model: str,
    prompt: str,
    image_size: str,
    refs: list[tuple[str, Path]],
    max_retries: int = 3,
) -> bytes:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    parts: list[dict[str, Any]] = []
    ref_notes: list[str] = []

    for idx, (desc, path) in enumerate(refs, start=1):
        mime = mimetypes.guess_type(str(path))[0] or "image/png"
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})
        ref_notes.append(f"附圖 {idx}：{desc}")

    final_prompt = prompt
    if ref_notes:
        final_prompt = "【參考圖說明】\n" + "\n".join(ref_notes) + "\n\n" + prompt
    parts.append({"text": final_prompt})

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {
                "aspectRatio": "16:9",
                "imageSize": image_size,
            },
        },
    }
    body = json.dumps(payload).encode("utf-8")

    last_err = ""
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for cand in data.get("candidates") or []:
                    for part in (cand.get("content") or {}).get("parts") or []:
                        inline = part.get("inlineData") or part.get("inline_data")
                        if inline and inline.get("data"):
                            return base64.b64decode(inline["data"])
                last_err = f"API 回應成功但未包含圖片資料：{json.dumps(data, ensure_ascii=False)[:300]}"
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")[:300]
            if exc.code in (429, 500, 502, 503, 504):
                last_err = f"HTTP {exc.code}: {err_body}"
                wait_s = min(30, 4 * attempt)
                print(f"   ⏳ 暫時性錯誤 ({exc.code})，{wait_s}s 後重試（{attempt}/{max_retries}）...", flush=True)
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"HTTP {exc.code}: {err_body}") from exc
        except Exception as exc:
            last_err = str(exc)
            if attempt < max_retries:
                time.sleep(4 * attempt)
                continue
            raise

    raise RuntimeError(f"生圖失敗（已重試 {max_retries} 次）：{last_err}")


def parse_only_indices(only_str: str | None) -> set[int] | None:
    if not only_str:
        return None
    indices: set[int] = set()
    for part in only_str.split(","):
        p = part.strip()
        if not p:
            continue
        if "-" in p:
            a, b = p.split("-", 1)
            indices.update(range(int(a), int(b) + 1))
        else:
            indices.add(int(p))
    return indices


def main() -> int:
    parser = argparse.ArgumentParser(description="Batch generate 16:9 slide images via Gemini Image API.")
    parser.add_argument("--prompts", required=True, help="Path to slides_prompts.json")
    parser.add_argument("--out-dir", required=True, help="Output Slides directory")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Gemini image model (default: {DEFAULT_MODEL})")
    parser.add_argument("--size", default=DEFAULT_SIZE, help=f"Image size: 1K or 2K (default: {DEFAULT_SIZE})")
    parser.add_argument("--only", help="Optional slide indices to generate/regenerate, e.g. '1,2' or '3-6'")
    parser.add_argument("--no-lock-slide1", action="store_true", help="Disable attaching Slide_01.png as style lock")
    parser.add_argument("--interval", type=float, default=1.5, help="Seconds between requests (default: 1.5)")
    parser.add_argument("--dry-run", action="store_true", help="Validate prompts, refs, and API key without calling API")
    args = parser.parse_args()

    spec = json.loads(Path(args.prompts).read_text(encoding="utf-8"))
    slides: list[dict[str, Any]] = spec.get("slides") or []
    if not slides:
        raise SystemExit("❌ slides_prompts.json 中沒有任何 slides 項目。")

    char_ref = Path(spec["character_ref"]) if spec.get("character_ref") else None
    style_ref = Path(spec["style_ref"]) if spec.get("style_ref") else None
    only_indices = parse_only_indices(args.only)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    api_key = resolve_api_key(require=not args.dry_run)

    generated: list[str] = []
    for item in slides:
        idx = int(item["index"])
        if only_indices and idx not in only_indices:
            continue
        prompt = str(item["prompt"]).strip()
        dest = out_dir / f"Slide_{idx:02d}.png"

        refs: list[tuple[str, Path]] = []
        if char_ref and char_ref.is_file():
            refs.append(("固定人物 IP 角色母版，請嚴格保留五官、髮型與辨識度。", char_ref))
        if style_ref and style_ref.is_file():
            refs.append(("全份簡報畫風與色票參考圖，請延續相同筆觸與質感。", style_ref))
        slide1_path = out_dir / "Slide_01.png"
        if not args.no_lock_slide1 and idx >= 2 and slide1_path.is_file():
            refs.append(("第 1 頁成圖，僅用於鎖定同一套畫風、色票與全域字體家族（切勿複製其版面構圖）。", slide1_path))

        if args.dry_run:
            generated.append(f"[DRY-RUN] {dest.name} (refs={len(refs)}, chars={len(prompt)})")
            continue

        print(f"🎨 生成第 {idx:02d} 頁 ({args.model}, 16:9, {args.size})...", flush=True)
        img_bytes = call_gemini_image_api(
            api_key=api_key,
            model=args.model,
            prompt=prompt,
            image_size=args.size,
            refs=refs,
        )
        dest.write_bytes(img_bytes)
        generated.append(str(dest.resolve()))
        print(f"   ✅ 已存檔：{dest}", flush=True)
        if args.interval > 0:
            time.sleep(args.interval)

    print(
        json.dumps(
            {
                "mode": "gemini_api_dry_run" if args.dry_run else "gemini_api",
                "model": args.model,
                "size": args.size,
                "api_key_detected": bool(api_key),
                "count": len(generated),
                "files": generated,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
