# FB Auto Poster

自動從 GitHub Trending 抓取熱門專案，用 Claude 撰寫繁體中文貼文、Gemini 生成 AI 圖片，透過 Playwright CDP 自動發佈到 Facebook 社團。

## 架構

```
Telegram 指令
  └─ Claude Code (telegram plugin)
       └─ fb_auto_trending_v3.py
            ├─ GitHub API       → 找 trending repo
            ├─ Playwright CDP  → 搜 X.com 社群討論
            ├─ Claude CLI      → 產生 200-350 字繁中貼文
            ├─ Nano Banana Pro → Gemini 3 Pro 生成 AI 圖片
            └─ Playwright CDP  → 發佈到 FB 社團
```

**發文方式：Playwright CDP（直連 Chrome `--remote-debugging-port=9225`）**，不依賴 Facebook API。

## 功能

- **Post A**：GitHub Trending → X.com 討論 → Claude 寫文 → Gemini 產圖 → FB 發文
- **Post B**：last30days 熱門文章 → Claude 寫文 → Gemini 產圖 → FB 發文
- 兩種模式隨機交替，間隔 10–180 分鐘
- 發文歷史追蹤，避免重複發相同內容
- 完整 preflight check，啟動前驗證所有依賴

## 檔案說明

```
fb_auto_trending_v3.py     # 主腳本（634 行）
setup/
├── SKILL.md               # Claude Code skill 文件
└── scripts/
    ├── setup.sh           # 新機器一鍵安裝腳本
    └── pack.sh            # 打包腳本（舊機器上執行）
```

## 安裝（遷移到新機器）

### 方法一：雲端打包（推薦）

**舊機器打包：**
```bash
bash setup/scripts/pack.sh
# → 產生 ~/Desktop/fb-auto-poster.tar.gz，上傳雲端
```

**新機器安裝：**
```bash
tar -xzf fb-auto-poster.tar.gz
cd fb-auto-poster
bash setup.sh
```

### 方法二：SSH 直傳

```bash
bash setup/scripts/setup.sh
# 輸入舊 Mac IP，自動 rsync 所有檔案
```

## 依賴

| 軟體 | 用途 |
|------|------|
| Python 3.10+ | 主腳本執行環境 |
| Playwright | 瀏覽器 CDP 自動化 |
| Google Chrome | CDP target（port 9225） |
| Claude Code CLI | AI 文案生成（`claude -p --model sonnet`） |
| uv | Python 快速套件管理 |
| Nano Banana Pro | Gemini 3 Pro 圖片生成 |
| OpenClaw | Agent 框架 |

## 環境變數

```bash
GEMINI_API_KEY=your_key   # Gemini 圖片生成
```

## Chrome CDP 設定

Chrome 需以 CDP 模式啟動，或透過 LaunchAgent 開機自動啟動：

```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --remote-debugging-port=9225 \
  --user-data-dir=~/chrome-fb-profile \
  --no-first-run
```

Facebook 和 X.com 需在該 Chrome profile 中手動登入。

## 手動步驟（無法自動化）

1. Chrome 登入 **Facebook**（繁體中文介面）和 **X.com**
2. `claude auth login`
3. OpenClaw 初始化：`openclaw init`
4. 無螢幕 Mac Mini 需插 **HDMI Dummy Plug**

## 啟動

```bash
# 啟動 Chrome CDP
launchctl load ~/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist

# 啟動自動發文
launchctl load ~/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist

# 查看 log
tail -f ~/scripts/fb_auto_poster_v3.log
```

## Preflight Check

腳本啟動時自動執行 11 項檢查：

```
✓ playwright
✓ uv
✓ claude CLI
✓ claude sonnet model
✓ Nano Banana script
✓ GEMINI_API_KEY
✓ Gemini image model
✓ Chrome CDP port 9225
✓ Facebook session
✓ X (Twitter) session
✓ GitHub API
```

## Telegram 整合

透過 Claude Code Telegram plugin 接收指令，允許名單設定在：
```
~/.claude/channels/telegram/access.json
```

---

Made with 🦞 by [gaskhuang](https://github.com/gaskhuang)
