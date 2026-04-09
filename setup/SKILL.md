---
name: fb-auto-poster-setup
description: |
  FB 自動發文系統一鍵安裝 skill。在新 Mac Mini 上執行即自動安裝所有依賴、
  從舊 Mac 複製設定、啟動 Chrome CDP + 自動發文服務。
  觸發詞：「安裝 FB 自動發文」「setup fb poster」「遷移 FB 發文」「fb auto poster setup」
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - AskUserQuestion
---

# FB 自動發文系統安裝

## 系統架構

```
Telegram 訊息
  → Claude Code (telegram plugin)
    → fb_auto_trending_v3.py
      ├─ GitHub API → 找 trending repo
      ├─ Playwright CDP → 搜 X.com 推文
      ├─ Claude CLI (sonnet) → 產生繁中 FB 貼文
      ├─ Nano Banana Pro (Gemini 3) → 產生 AI 圖片
      └─ Playwright CDP port 9225 → 發到 FB 阿蓋龍蝦社團
```

**發文方式：CDP (Playwright)**，直連 Chrome `--remote-debugging-port=9225`，不依賴 opencli。

## 使用方式

在新 Mac Mini 上執行：

```bash
bash ~/.claude/skills/fb-auto-poster-setup/scripts/setup.sh
```

腳本會詢問舊 Mac 的 IP，然後自動完成：
1. 安裝所有軟體依賴
2. 從舊 Mac rsync 必要檔案
3. 修正 Nano Banana Pro 路徑
4. 安裝 LaunchAgent（Chrome CDP + 自動發文）
5. 跑 preflight 驗證

## 安裝的軟體

| 軟體 | 用途 |
|------|------|
| Homebrew | macOS 套件管理 |
| nvm + Node.js 22 | OpenClaw / Claude Code 運行環境 |
| Python 3.12 | 主腳本 + 圖片生成 |
| uv | Python 快速套件管理 |
| Google Chrome | CDP 瀏覽器自動化 |
| Claude Code CLI | AI 文案生成 |
| OpenClaw | Agent 框架（新機器上全新 init） |
| Playwright + Chromium | 瀏覽器自動化引擎 |
| google-genai + pillow | Gemini 圖片生成 |

## 從舊 Mac 複製的檔案

| 路徑 | 用途 |
|------|------|
| `~/scripts/fb_auto_trending_v3.py` | 主自動化腳本 (634行) |
| `~/scripts/fb_auto_post_history_v3.json` | 已發文紀錄（防重複） |
| `~/skills/last30days/` | 熱門文章搜尋器 |
| `~/.claude/` | Claude Code 設定 + Telegram + plugins + skills |
| `~/.openclaw/hooks/` + `credentials/` | OpenClaw hooks 和憑證 |
| `~/chrome-fb-profile/` | Chrome 使用者資料（需重新登入） |
| `~/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist` | Chrome CDP 開機啟動 |
| `~/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist` | 自動發文開機啟動 |

**不複製** `.openclaw-lobster3/` — OpenClaw 在新機器上全新設定。

## 手動步驟（腳本做不了）

### 1. HDMI Dummy Plug
Mac Mini 無螢幕需插 HDMI 假負載器，Chrome 才能正常渲染。

### 2. VNC 登入 Facebook + X
Chrome cookie 綁 macOS Keychain，換機器必須重新登入：
```bash
# 開啟螢幕共享：系統設定 → 一般 → 共享 → 螢幕共享
# 從另一台 Mac：Finder → 連接伺服器 → vnc://MAC_MINI_IP
```
1. 打開 Chrome → `https://www.facebook.com` → 登入
2. 打開 `https://x.com` → 登入
3. 確認 `https://www.facebook.com/groups/905159068832307/` 能看到「留個言吧」
4. 確認 Facebook 語言 = 繁體中文

### 3. Claude Code 認證
```bash
claude auth login
```

### 4. OpenClaw 初始化
新機器上全新設定 OpenClaw profile。

### 5. Telegram 測試
在 Telegram 發訊息給 bot，確認收得到。

## Troubleshooting

| 問題 | 原因 | 解法 |
|------|------|------|
| Chrome CDP 連不上 | Chrome 沒啟動 | `launchctl load ~/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist` |
| `composer button not found` | FB 語言不是繁中/英文 | 改 FB 語言設定 |
| `publish button disabled` | 內容為空或被 FB 阻擋 | 檢查 Claude CLI 是否正常 |
| Nano Banana 圖片失敗 | GEMINI_API_KEY 未設 | 確認 plist 中有設 GEMINI_API_KEY |
| X.com 搜尋沒結果 | X 未登入 | VNC 進去手動登入 X |
| Preflight 11 項沒全過 | 缺依賴 | 重跑 `setup.sh` 或手動裝缺的 |

## 關鍵設定值

- **FB 社團 URL**: `https://www.facebook.com/groups/905159068832307/`
- **CDP Port**: 9225
- **Chrome User Data**: `~/chrome-fb-profile/`
- **GEMINI_API_KEY**: 寫在 `com.agaikid.fb-auto-poster.plist` 的 EnvironmentVariables
- **Telegram 允許名單**: `~/.claude/channels/telegram/access.json` (user ID: 7132792298)
