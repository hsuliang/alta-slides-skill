# ALTA AI 簡報生成助理 (`alta-slides`)

> **目前版本**：`V1.4`（版控規則：小修正遞增 `+0.1`）

一個專為 Antigravity 打造的跨工作區 AI 簡報生成 Skill，同時支援**獨立處理任意文件**與**接棒 `/alta-transcribe` 集數逐字稿**，產出 16:9 簡報圖片、PPTX 簡報檔或 Google Slides 線上簡報。

## 核心特色

- **智慧雙軌互動＋製作前規劃確認關卡**：獨立呼叫 1～2 輪互動表單確認設定；從 `/alta-transcribe` 結案接棒自動繼承順稿、標題、人物 IP 與風格，1 輪確認；兩種模式在實際生成前皆**必經「簡報規劃與頁數預覽」確認關卡**，核可後才動工。
- **三大成品輸出**：
  - **A. 16:9 簡報圖片（Scene-First 自由繪圖）**：採「三鎖兩放」視覺海報／漫畫故事場景思維，擺脫死板 PPTX 條列框框；預設使用 Antigravity 內建 `image-generator`（免 API Key、**無單批 10 張上限**、支援首頁定調制與平行加速），保留與 `alta-visual` 一致的四軌備選。
  - **B. PPTX 簡報檔**：`scripts/build_pptx.py` 同時支援「滿版 16:9 圖片封裝（`--mode images`）」與「可編輯文字排版（`--mode editable`，程式強制鎖定全域字體規格）」。
  - **C. Google Slides 線上簡報**：透過 `gslides` 插件直出可編輯簡報。
- **嚴格全域字體與視覺一致性**：從第 1 頁到最後一頁鎖定主字型與文字層級，絕不因內容較多而縮字；正確剝離「投影片 XX」「Slide XX」分頁註記；啟用人物 IP 時自動變換位置、大小、姿勢與服飾。

## 專案結構

```text
alta-slides-skill/
├── VERSION
├── README.md
├── requirements.txt
├── .gitignore
├── scripts/
│   ├── extract_source.py        # 來源抽取（md/txt/docx/srt/alta-transcribe 目錄）與分頁註記解析
│   ├── build_pptx.py            # 雙模式 16:9 PPTX 產出器（images / editable）
│   └── generate_slides_api.py   # Gemini Image API 16:9 簡報批次生圖與單頁重畫腳本
└── skills/
    └── alta-slides/
        ├── SKILL.md
        └── references/
            └── design-and-output-rules.md
```

## 安裝與啟用

```bash
# 0. 下載專案
git clone https://github.com/hsuliang/alta-slides-skill.git
cd alta-slides-skill

# 1. 建立獨立虛擬環境並安裝依賴
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. 建立全域 Skill symlink（所有工作區皆可呼叫）
ln -sfn "$(pwd)/skills/alta-slides" ~/.gemini/config/skills/alta-slides
```

## 腳本命令列用法

```bash
# 解析來源或 /alta-transcribe 集數資料夾
.venv/bin/python scripts/extract_source.py "<source_path_or_episode_dir>"

# 模式 1：將 16:9 簡報圖片滿版封裝成 PPTX
.venv/bin/python scripts/build_pptx.py --mode images --images-dir ./output/demo/Slides --out ./output/demo/demo_Slides.pptx

# 模式 2：依鎖定全域字體規格 JSON 產出可編輯 PPTX
.venv/bin/python scripts/build_pptx.py --mode editable --spec ./slides_spec.json --out ./output/demo/demo_Slides.pptx
# 模式 3：透過 Gemini Image API 批次生成 16:9 簡報圖片（單頁重畫可加 --only 3）
.venv/bin/python scripts/generate_slides_api.py --prompts ./slides_prompts.json --out-dir ./output/demo/Slides --size 1K
```

## 版本紀錄

- **V1.4**：去個人化路徑整理，正式上架公開版 GitHub（`hsuliang/alta-slides-skill`），支援搭配 `creator-transcribe-skill` 與 `alta-transcribe` 結案一鍵接棒。
- **V1.3**：補齊圖片式簡報「四軌生圖引擎必選」（獨立與 `/alta-transcribe` 接棒皆適用），新增 `scripts/generate_slides_api.py`（Gemini API 16:9 批次生圖與 `--only` 單頁重畫），並建立 ChatGPT 網頁版分流路由（節目相關走專案固定 `slides` 對話；任意獨立簡報開新對話）。
- **V1.2**：全面升級圖片模式為「Scene-First 自由繪圖（三鎖兩放原則）」，明確區隔「自由視覺海報／故事場景」與「可編輯 PPTX 排版」，禁止在純圖片模式套用死板 PPTX 條列框。
- **V1.1**：新增製作前必經「簡報規劃與頁數確認關卡」（獨立呼叫與 `/alta-transcribe` 接棒皆適用），展示總覽摘要與逐頁規劃表，待使用者確認或調整頁數／內容後才開始生成。
- **V1.0**：初版發布，完成 Antigravity `alta-slides` Skill 轉換、雙模式 `build_pptx.py`、`extract_source.py`、首頁定調制無 10 張上限生圖流程，以及 `/alta-transcribe` 結案接棒整合。
