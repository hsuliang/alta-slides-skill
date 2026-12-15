---
name: alta-slides
description: AI 簡報生成助理（V1.3）。將 Markdown、純文字、逐字稿、課程筆記、Word（.docx）、PDF、網頁文章、既有投影片文字，或 /alta-transcribe 產出的集數順稿與戰情室，轉成 16:9 自由繪圖簡報圖片（Scene-First 視覺海報，支援內建生圖／Gemini API／ChatGPT 網頁版／Gemini 網頁版四軌）、PPTX 簡報檔（滿版圖片或可編輯文字）或 Google Slides 線上簡報。當使用者要求製作、重製、規劃簡報，或於 /alta-transcribe 結案後選擇「簡報製作」時觸發。
---

# ALTA AI 簡報生成助理（`alta-slides` V1.3）

將任意來源內容或 `/alta-transcribe` 集數逐字稿，轉成清楚、跨頁一致且高可讀性的 **16:9 簡報成品**。
**核心原則**：先完成必要設定確認，接著**強制展示「簡報規劃與頁數預覽」並等待使用者確認**，核可後才開始生成；絕不在設定或規劃未確認前偷跑產出成品。

---

## 0. 環境定位與共用資源（支援跨工作區全域呼叫）

1. **簡報工具庫根目錄（`SLIDES_REPO_DIR`）**：
   - 循本 `SKILL.md` 實體路徑向上解析兩層取得 `SLIDES_REPO_DIR`（即本專案根目錄）。
   - 使用該目錄下的獨立虛擬環境與腳本：
     - Python：`{SLIDES_REPO_DIR}/.venv/bin/python`
     - 來源解析：`{SLIDES_REPO_DIR}/scripts/extract_source.py`
     - PPTX 建置：`{SLIDES_REPO_DIR}/scripts/build_pptx.py`
     - Gemini API 簡報生圖：`{SLIDES_REPO_DIR}/scripts/generate_slides_api.py`
2. **ALTA 生態系共用圖庫與設定（選用）**：
   - 查找人物 IP（角色母版）與風格參考圖時，依兩層規則自動尋找：
     1. 優先搜尋目前工作區底下的 `00_角色母版/` 與 `00_風格參考/`；
     2. 若找不到，再嘗試讀取同層生態系設定檔（如 `../ALTA notebooks/alta_agent/local_config.json` 或 `creator-transcribe/config.json`，若存在）中的 `character_refs_dir`、`style_refs_dir`、`google_drive` 與 `chatgpt_projects`。

---

## 1. 智慧雙軌流程（依觸發情境自動分流）

### 情境 A：從 `/alta-transcribe` 結案接棒（1 輪快速確認）
當由 `/alta-transcribe` 交棒，或使用者指定某集 `{out_dir}` 資料夾時：
1. **自動載入來源**：執行 `{SLIDES_REPO_DIR}/.venv/bin/python {SLIDES_REPO_DIR}/scripts/extract_source.py "<out_dir>"` 讀取 `{作品名稱}.txt`（已校對自然分段順稿）與 `_meta/agy_creative.json`（`best_title`、`series_key`、章節、`tldr_summary`、`faq_items`）。
2. **自動繼承設定**：自動偵測本集已用的主角參考圖（`speaker_ref` / `00_角色母版/`）與視覺風格。
3. **1 輪 `ask_question` 確認**（僅問尚未確定的必要項目）：
   - **文字處理方式**：預設推薦 `C（摘要重組，轉成適合投影片的精煉重點）`，亦提供 `B（潤飾）`、`A（完整保留）`。
   - **輸出格式（單選或複選）**：
     - `A：16:9 簡報圖片（一頁一張 PNG）`
     - `B：PPTX 簡報檔`（若選 B，確認要「滿版 16:9 圖片封裝」或「可編輯文字排版」）
     - `C：Google Slides 線上簡報`（透過 `gslides` 插件直出）
   - **生圖引擎選擇（凡選擇 A 或 B-1 滿版圖片 PPTX 時必問，四軌單選）**：
     1. **Antigravity 內建生圖（推薦！免 API Key、免開瀏覽器、0 彈窗、無上限可平行加速）**
     2. **Gemini API Key（`gemini-3.1-flash-image-preview` / `1K` 或 `2K`，批次腳本自動跑）**
     3. **ChatGPT 網頁版（`chatgpt.com`，節目相關走專案固定 `slides` 對話）**
     4. **Gemini 網頁版（`gemini.google.com`，首張上傳參考圖、後續沿用）**
   - **大份簡報定調防呆（當預估頁數 > 10 頁且含生圖時）**：於第 2 步規劃確認關卡提供「先出第 1 頁封面＋第 2 頁代表內頁定調，確認後一口氣生完」或「確認大綱後直接一次生完」。

### 情境 B：獨立呼叫（任意文件／文章／既有投影片）
1. **取得並解析來源**：
   - 支援 Markdown、純文字、逐字稿、課程筆記、Word（`.docx`）、PDF、網頁文章或既有投影片文字。
   - 若尚未提供來源，請先請使用者提供來源內容或檔案路徑。
   - `.md`/`.txt`/`.docx`/`.srt` 可用 `extract_source.py` 抽取並自動解析分頁註記；PDF 直接以 `read_file` 讀取；網頁文章以 `search_web` 或 `browser` 讀取。
2. **1～2 輪 `ask_question` 快速確認**（已明確提供的項目自動採用，不重複問）：
   - **第 1 輪（內容與視覺）**：
     1. **文字處理方式**：
        - `A`：完整保留所有文字，不可改寫、不可潤飾、不可摘要（仍移除「投影片 XX」等頁面註記）。
        - `B`：協助潤飾文字，讓簡報更清楚易讀。
        - `C`：摘要重組，轉成適合投影片的標題與重點。
     2. **是否加入固定人物 IP**（若要使用，優先配對本機角色母版，或請使用者提供照片／參考圖；不使用則改用主題插圖與圖示）。
     3. **視覺風格**（可自行指定、套用本機風格參考圖，或從 10 種預設風格擇一：日式 Q 版漫畫風／吉卜力溫暖插畫風／教育科技清新風／扁平向量插畫風／手繪粉彩風／商務簡潔風／未來科技感／可愛教學圖卡風／黑板教室風／Canva 繽紛簡報風）。
   - **第 2 輪（輸出格式與引擎）**：
     1. **輸出格式**：`A（16:9 簡報圖片）`、`B（PPTX：滿版圖片封裝 / 可編輯文字排版）`、`C（Google Slides 線上簡報）`。
     2. **生圖引擎**（僅需生圖時，預設 Antigravity 內建 `image-generator`，可改選 Gemini API / Gemini 網頁版 / ChatGPT 網頁版）。

---

## 2. 生成前準備與「簡報規劃及頁數確認關卡」（必經關卡）

完成設定確認後、開始生成任何圖片／PPTX／Google Slides 之前，**無論獨立呼叫或 `/alta-transcribe` 接棒，都必須執行本關卡**：

1. **完整讀取規則**：先讀取 [design-and-output-rules.md](references/design-and-output-rules.md)。
2. **剝離分頁註記**：將「投影片封面」「投影片 0」「投影片 XX」「Slide 封面」「Slide XX」「第 XX 頁」視為分頁資訊，絕不顯示於成品中；冒號（`：` / `:`）後的文字轉為該頁標題。
3. **切分頁面與鎖定規格**：
   - 為每頁標記類型（封面、目錄、章節、概念、條列、操作、工具、案例、總結）。
   - 建立並鎖定**全域字體規格（Global Typography）**：主字型、輔助字型，以及 6 種文字角色（封面標題、章節標題、一般頁面標題、副標題、內文與條列、圖說／頁尾）的字級、字重、行高、字距與顏色；**嚴禁為了塞入單頁內容而縮小該頁字級**（文字過多時改以重新排版或拆成兩頁處理）。
   - 若啟用人物 IP，逐頁安排不同的位置、大小（大 20%／中 50%／小 30%）、姿勢、服飾與互動方式。
4. **輸出「簡報規劃與頁數預覽」並強制等待確認**：
   - 於對話中列出：
     - **總覽摘要**：預計總頁數、文字處理模式（A/B/C）、視覺風格、是否使用人物 IP、輸出格式、全域字體規格摘要。
     - **逐頁簡報規劃表**（僅作為製作前確認預覽，不作為最終交付檔）：
       `| 頁次 | 頁面類型 | 頁面標題 | 核心重點摘要 | 場景隱喻／視覺與人物構圖 |`
   - 接著透過 `ask_question`（或等待使用者回覆）請使用者確認：
     - ✅ **確認規劃，開始製作**（若總頁數 > 10 頁且含生圖，依設定先出第 1 頁封面＋第 2 頁代表內頁定調，或直接一次生完）
     - ✏️ **調整頁數或內容**（增刪頁、拆頁／合併、改標題或重點；修改後重新輸出更新版規劃表再確認）
     - 🔄 **更改風格／人物 IP／輸出格式**
   - **未獲得使用者明確確認前，絕對不可呼叫生圖工具、`build_pptx.py` 或 `gslides`。**

---

## 3. 三大輸出格式執行規格

### 格式 A：16:9 簡報圖片（Scene-First 自由繪圖・無 10 張上限）
- **核心原則（三鎖兩放，徹底擺脫 PPTX 死板方框）**：
  - **三鎖（維持整份系列感）**：鎖定同一套畫風筆觸與色票、同一套全域字體家族與清晰度、同一人物 IP 辨識度。
  - **兩放（解放視覺張力）**：**禁止用生圖工具去畫「左上標籤＋上方標題＋白底條列方框」的 PPTX 模板**！改依每頁主題自由設計**故事場景、斜切對比、漫畫分鏡、冒險路徑地圖、教室黑板、工作台俯視圖、手繪資訊圖表**等構圖；文字精煉成海報級金句並自然融入場景載體（黑板、對話氣泡、路標、便利貼、卡片），讓人物 IP **活在場景裡**而非站在一旁指字。
- **四軌生圖引擎實作規格（對齊 `alta-visual`）**：
  1. **軌道 1：Antigravity 內建生圖（`image-generator`，預設推薦）**
     - 免 API Key、免開瀏覽器、0 彈窗，原生支援本機人物 IP 與風格參考圖，無 10 張硬上限。
     - **首頁定調制（>10 頁時預設推薦）**：先生成第 1 頁封面與第 2 頁代表內頁供確認，核可後帶入第 1／2 頁成圖僅鎖定畫風與字體家族，以每批 3～4 張平行派發一口氣生完。
     - **直出模式**：生成第 1 頁後，直接以 3～4 張平行批次生完所有頁面。
  2. **軌道 2：Gemini API Key（`scripts/generate_slides_api.py`）**
     - 將逐頁 Scene-First 提示詞與參考圖路徑寫入 `slides_prompts.json`，呼叫：
       ```bash
       "{SLIDES_REPO_DIR}/.venv/bin/python" "{SLIDES_REPO_DIR}/scripts/generate_slides_api.py" \
         --prompts "<slides_prompts.json>" --out-dir "<slides_dir>" --model gemini-3.1-flash-image-preview --size 1K
       ```
     - 自動讀取環境變數／本專案 `.env`／`alta_agent/.env` 的 `GEMINI_IMAGE_API_KEY`（回退 `GEMINI_API_KEY`），自動夾帶角色母版、風格參考圖與第 1 頁畫風鎖定圖；單頁重畫可加 `--only 3` 或 `--only 3,5`。
  3. **軌道 3：ChatGPT 網頁版（`chatgpt.com`，透過 `browser` 子代理 `Model: "flash"`）**
     - **智慧分流路由規則**：
       - **與節目有關**（從 `/alta-transcribe` 接棒或指定節目系列如 `噗噗聊聊`／`居久屋`／`T++`）：查詢 `alta_agent/local_config.json` 的 `chatgpt_projects[series_key].threads.slides`；若已有 `url` 直接開啟該固定簡報對話；若無 `url`，進入該節目 `project_url` 開啟或新建簡報專用對話（完成後可詢問是否寫入 `local_config.json`）。已有 `@代號` 時全程 0 次檔案上傳。
       - **單純生成任意簡報圖片**（無節目系列）：直接在 `https://chatgpt.com/` 開啟**新對話**生圖，不進入任何節目專案。
     - 遵循 `alta-visual` 的「永不截斷提示詞」機制（先將完整提示詞寫入 `<Artifact Directory Path>/browser_sandbox/references/<stem>_slides_prompts.txt` 供瀏覽器子代理讀取）。
  4. **軌道 4：Gemini 網頁版（`gemini.google.com`，透過 `browser` 子代理 `Model: "flash"`）**
     - 採「首張上傳角色／風格參考圖、第 2 張起文字沿用」鐵律，並同樣使用 `browser_sandbox/references/` 完整提示詞檔防截斷，逐張下載歸檔至 `Slides/Slide_01.png` ～ `Slide_XX.png`。
  - 無論走哪一條軌道，所有生成圖片均統一歸檔為 `Slides/Slide_01.png` ～ `Slide_XX.png`（兩位數補零）。

### 格式 B：PPTX 簡報檔（`build_pptx.py` 雙子模式）
1. **滿版 16:9 圖片封裝（`--mode images`）**：
   - 先依「格式 A」生成所有 16:9 簡報圖片至 `Slides/`，可選配撰寫 `notes.json`（每頁講者備忘錄）。
   - 執行：
     ```bash
     "{SLIDES_REPO_DIR}/.venv/bin/python" "{SLIDES_REPO_DIR}/scripts/build_pptx.py" \
       --mode images --images-dir "<slides_dir>" --out "<output.pptx>" [--notes-json "<notes.json>"]
     ```
2. **可編輯文字排版（`--mode editable`）**：
   - 依鎖定的全域字體規格、配色主題與每頁文案撰寫 `slides_spec.json`（支援 `cover`、`section`、`content`、`two_column`、`image_right`、`image_left`、`quote` 版型；若有指定人物 IP 或插圖，可先用 `image-generator` 生成配圖並填入各頁 `image` 欄位）。
   - 執行：
     ```bash
     "{SLIDES_REPO_DIR}/.venv/bin/python" "{SLIDES_REPO_DIR}/scripts/build_pptx.py" \
       --mode editable --spec "<slides_spec.json>" --out "<output.pptx>"
     ```
   - 若腳本輸出 `warnings`（單頁字數過密警告），**絕不縮小全域字級**，應拆頁重跑（模式 A 完整保留時尤須嚴守）。

### 格式 C：Google Slides 線上簡報
1. 執行前先呼叫 `list_plugin_accounts` 檢查 `gslides` 是否已連線：
   - 若尚未登入，提示使用者在 Plugins Manager 完成 `gslides` Google 帳號授權後再繼續。
2. 讀取並遵循 `gslides` Skill 規範，依已鎖定的全域字體規格與配色建立 16:9 Google Slides 簡報，完成後回傳簡報連結。

---

## 4. 歸檔結構、Google Drive 同步與交付檢查

1. **標準歸檔位置**：
   - **從 `/alta-transcribe` 接棒**：
     - 單頁簡報圖片：`{out_dir}/Slides/Slide_01.png` ～ `Slide_XX.png`
     - PPTX 成檔：`{out_dir}/{作品名稱}_Slides.pptx`（直接放該集根目錄，與 `_Reels.mp4` 同層）
     - 中介規格檔（若有）：`{out_dir}/_meta/slides_spec.json`
   - **獨立呼叫**：
     - 預設輸出至 `./output/{簡報名稱}/Slides/` 與 `./output/{簡報名稱}/{簡報名稱}_Slides.pptx`（或使用者指定路徑）。
2. **Google Drive 同步（僅 `/alta-transcribe` 接棒且 `google_drive.enabled` 為 `true` 時）**：
   - 依 `alta-transcribe` 的冪等防重複建夾鐵律，將 `{作品名稱}_Slides.pptx` 與 `Slides/` 同步至該集 Google Drive 資料夾。
3. **交付前逐頁健檢**：
   - 依 [design-and-output-rules.md](references/design-and-output-rules.md) 的逐頁檢查清單核對後再交付，並於結案回報：總頁數、輸出格式、文字處理模式、是否使用人物 IP，以及所有產出檔案的點擊連結（或 Google Slides 連結）。
   - 若使用者回饋「第 N 頁有錯字或構圖不佳」，只需重畫第 N 頁覆蓋 `Slides/Slide_0N.png` 並重跑 `build_pptx.py` 即可極速更新整份 PPTX。
