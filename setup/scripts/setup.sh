#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# FB Auto Poster — 一鍵安裝腳本
# 模式 A：從解壓的 payload/ 資料夾安裝（雲端下載後）
# 模式 B：從舊 Mac 透過 SSH rsync（同區網路）
# ============================================================

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

ok()     { echo -e "  ${GREEN}✓${NC}  $1"; }
fail()   { echo -e "  ${RED}✗${NC}  $1"; ERRORS=$((ERRORS + 1)); }
warn()   { echo -e "  ${YELLOW}⚠${NC}  $1"; }
info()   { echo -e "  ${CYAN}→${NC}  $1"; }
header() {
    echo ""
    echo -e "${CYAN}══════════════════════════════════════════${NC}"
    echo -e "${CYAN}  $1${NC}"
    echo -e "${CYAN}══════════════════════════════════════════${NC}"
}

ERRORS=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ============================================================
# 0. 偵測模式：本地 payload 還是 SSH
# ============================================================
header "FB Auto Poster 一鍵安裝"
echo ""

# payload 可能在 script 旁邊（skill/scripts/），或上一層（解壓根目錄）
if [ -d "$SCRIPT_DIR/../payload" ]; then
    PAYLOAD="$(cd "$SCRIPT_DIR/../payload" && pwd)"
elif [ -d "$SCRIPT_DIR/../../payload" ]; then
    PAYLOAD="$(cd "$SCRIPT_DIR/../../payload" && pwd)"
else
    PAYLOAD=""
fi

if [ -n "$PAYLOAD" ] && [ -d "$PAYLOAD/scripts" ]; then
    MODE="local"
    echo -e "  模式：${GREEN}本地 payload${NC}（從解壓資料夾安裝）"
    echo "  來源：$PAYLOAD"
else
    MODE="ssh"
    echo -e "  模式：${CYAN}SSH${NC}（從舊 Mac rsync）"
    echo ""
    read -rp "  舊 Mac 的 IP 或 hostname: " OLD_MAC
    read -rp "  舊 Mac 的使用者名稱 [user]: " OLD_USER
    OLD_USER="${OLD_USER:-user}"

    if ssh -o ConnectTimeout=5 -o BatchMode=yes "${OLD_USER}@${OLD_MAC}" "echo ok" &>/dev/null; then
        ok "SSH 連線 ${OLD_MAC} 成功"
    else
        fail "無法 SSH 到 ${OLD_USER}@${OLD_MAC}"
        echo ""
        echo "  請確認舊 Mac 已開啟「遠端登入」：系統設定 → 一般 → 共享"
        exit 1
    fi
fi

# ============================================================
# 1. 安裝軟體依賴
# ============================================================
header "Phase 1: 安裝軟體依賴"

# --- Homebrew ---
if command -v brew &>/dev/null; then
    ok "Homebrew 已安裝"
else
    info "安裝 Homebrew..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
    eval "$(/opt/homebrew/bin/brew shellenv)"
    ok "Homebrew 安裝完成"
fi

# --- nvm + Node.js ---
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && source "$NVM_DIR/nvm.sh"

if ! command -v nvm &>/dev/null && ! [ -s "$NVM_DIR/nvm.sh" ]; then
    info "安裝 nvm..."
    curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.0/install.sh | bash
    source "$NVM_DIR/nvm.sh"
    ok "nvm 安裝完成"
else
    ok "nvm 已安裝"
fi

if ! (command -v node &>/dev/null && [[ "$(node --version)" == v2[2-9]* ]]); then
    info "安裝 Node.js 22..."
    nvm install 22 && nvm alias default 22
    ok "Node.js $(node --version) 安裝完成"
else
    ok "Node.js $(node --version) 已安裝"
fi

# --- Python ---
if python3 --version 2>/dev/null | grep -qE "3\.(1[0-9]|[2-9][0-9])"; then
    ok "Python $(python3 --version 2>&1 | awk '{print $2}') 已安裝"
else
    info "安裝 Python 3.12..."
    brew install python@3.12
    ok "Python 3.12 安裝完成"
fi

# --- uv ---
UV_BIN="$HOME/.local/bin/uv"
if [ -x "$UV_BIN" ]; then
    ok "uv 已安裝"
else
    info "安裝 uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    ok "uv 安裝完成"
fi

# --- Google Chrome ---
if [ -d "/Applications/Google Chrome.app" ]; then
    ok "Google Chrome 已安裝"
else
    info "安裝 Google Chrome..."
    brew install --cask google-chrome
    ok "Google Chrome 安裝完成"
fi

# --- Claude Code CLI ---
if command -v claude &>/dev/null; then
    ok "Claude Code CLI 已安裝"
else
    info "安裝 Claude Code CLI..."
    npm install -g @anthropic-ai/claude-code
    ok "Claude Code CLI 安裝完成"
fi

# --- OpenClaw ---
if command -v openclaw &>/dev/null; then
    ok "OpenClaw 已安裝"
else
    info "安裝 OpenClaw..."
    npm install -g openclaw
    ok "OpenClaw 安裝完成"
fi

# --- Playwright ---
if python3 -c "import playwright" &>/dev/null; then
    ok "Playwright 已安裝"
else
    info "安裝 Playwright + Chromium..."
    pip3 install playwright rebrowser-playwright
    playwright install chromium
    ok "Playwright 安裝完成"
fi

# --- google-genai + pillow ---
if python3 -c "from google import genai" &>/dev/null; then
    ok "google-genai 已安裝"
else
    info "安裝 google-genai + pillow..."
    pip3 install google-genai pillow
    ok "google-genai + pillow 安裝完成"
fi

# ============================================================
# 2. 建立目錄
# ============================================================
header "Phase 2: 建立目錄"
mkdir -p ~/logs ~/scripts ~/skills ~/chrome-fb-profile \
         ~/.openclaw/hooks ~/.openclaw/credentials \
         ~/.claude/channels ~/.claude/plugins ~/.claude/skills \
         ~/Library/LaunchAgents
ok "目錄建立完成"

# ============================================================
# 3. 複製檔案
# ============================================================
header "Phase 3: 複製檔案"

copy_files() {
    local SRC="$1"  # 格式: "user@host:/path" 或 "/local/path"

    info "主腳本..."
    rsync -avz "${SRC}/scripts/fb_auto_trending_v3.py" ~/scripts/
    rsync -avz "${SRC}/scripts/fb_auto_post_history_v3.json" ~/scripts/ 2>/dev/null || true
    ok "主腳本"

    info "last30days..."
    rsync -avz "${SRC}/skills/last30days/" ~/skills/last30days/
    ok "last30days"

    info "Claude Code 設定..."
    rsync -avz "${SRC}/claude/" ~/.claude/ 2>/dev/null || true
    ok "Claude Code 設定"

    info "OpenClaw hooks..."
    rsync -avz "${SRC}/openclaw/" ~/.openclaw/ 2>/dev/null || true
    ok "OpenClaw hooks"

    info "Chrome profile..."
    rsync -avz "${SRC}/chrome-fb-profile/" ~/chrome-fb-profile/
    ok "Chrome profile（cookie 需重新登入）"

    info "LaunchAgent..."
    rsync -avz "${SRC}/LaunchAgents/" ~/Library/LaunchAgents/
    chmod 644 ~/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist 2>/dev/null || true
    chmod 644 ~/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist 2>/dev/null || true
    ok "LaunchAgent"

    # Nano Banana Pro
    if [ -d "${SRC}/nano-banana-pro" ] || rsync -avzn "${SRC}/nano-banana-pro/" ~/skills/nano-banana-pro/ &>/dev/null; then
        info "Nano Banana Pro..."
        rsync -avz "${SRC}/nano-banana-pro/" ~/skills/nano-banana-pro/ 2>/dev/null || true
        ok "Nano Banana Pro"
    fi
}

if [ "$MODE" = "local" ]; then
    # 本地模式：直接從 payload/ 複製
    copy_files "$PAYLOAD"
else
    # SSH 模式：rsync 從舊 Mac
    # 先把目錄結構對齊成和 payload 一樣，用臨時目錄
    TMP_PAYLOAD="$(mktemp -d)/payload"
    mkdir -p "$TMP_PAYLOAD"

    info "從 ${OLD_MAC} rsync..."
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/scripts/fb_auto_trending_v3.py" "$TMP_PAYLOAD/scripts/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/scripts/fb_auto_post_history_v3.json" "$TMP_PAYLOAD/scripts/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/skills/last30days/" "$TMP_PAYLOAD/skills/last30days/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/.claude/" "$TMP_PAYLOAD/claude/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/.openclaw/hooks/" "$TMP_PAYLOAD/openclaw/hooks/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/.openclaw/credentials/" "$TMP_PAYLOAD/openclaw/credentials/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/chrome-fb-profile/" "$TMP_PAYLOAD/chrome-fb-profile/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist" "$TMP_PAYLOAD/LaunchAgents/" 2>/dev/null || true
    rsync -avz "${OLD_USER}@${OLD_MAC}:/Users/${OLD_USER}/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist" "$TMP_PAYLOAD/LaunchAgents/" 2>/dev/null || true

    copy_files "$TMP_PAYLOAD"
    rm -rf "$(dirname "$TMP_PAYLOAD")"
fi

# ============================================================
# 4. 安裝 skill 到 ~/.claude/skills/
# ============================================================
header "Phase 4: 安裝 skill"
SKILL_DEST="$HOME/.claude/skills/fb-auto-poster-setup"
mkdir -p "$SKILL_DEST/scripts"
cp "$SCRIPT_DIR/../SKILL.md" "$SKILL_DEST/" 2>/dev/null || \
  cp "$SCRIPT_DIR/../../skill/SKILL.md" "$SKILL_DEST/" 2>/dev/null || true
cp "$SCRIPT_DIR/setup.sh" "$SKILL_DEST/scripts/"
cp "$SCRIPT_DIR/pack.sh"  "$SKILL_DEST/scripts/" 2>/dev/null || true
chmod +x "$SKILL_DEST/scripts/"*.sh
ok "skill 安裝到 ~/.claude/skills/fb-auto-poster-setup/"

# ============================================================
# 5. 修正 Nano Banana Pro 路徑
# ============================================================
header "Phase 5: 修正 Nano Banana Pro 路徑"

NANO_BANANA=$(find "$HOME/.npm" "$HOME/.nvm" "$HOME/skills" \
    -path "*/nano-banana-pro/scripts/generate_image.py" 2>/dev/null | head -1)

if [ -n "$NANO_BANANA" ] && [ -f "$NANO_BANANA" ]; then
    sed -i '' "s|NANO_BANANA = .*|NANO_BANANA = \"${NANO_BANANA}\"|" \
        ~/scripts/fb_auto_trending_v3.py 2>/dev/null || true
    ok "Nano Banana Pro: $NANO_BANANA"
else
    warn "找不到 Nano Banana Pro，圖片生成功能暫不可用"
fi

# ============================================================
# 6. 驗證
# ============================================================
header "Phase 6: 驗證"

CHECKS=0; PASSED=0
check() {
    CHECKS=$((CHECKS + 1))
    if eval "$2" &>/dev/null 2>&1; then
        ok "$1"; PASSED=$((PASSED + 1))
    else
        fail "$1"
    fi
}

check "Homebrew"                     "command -v brew"
check "Node.js v22+"                 "node --version | grep -qE 'v2[2-9]'"
check "Python 3.10+"                 "python3 --version 2>&1 | grep -qE '3\.(1[0-9]|[2-9][0-9])'"
check "uv"                           "[ -x '$HOME/.local/bin/uv' ]"
check "Google Chrome"                "[ -d '/Applications/Google Chrome.app' ]"
check "Claude Code CLI"              "command -v claude"
check "Playwright"                   "python3 -c 'import playwright'"
check "google-genai"                 "python3 -c 'from google import genai'"
check "主腳本 fb_auto_trending_v3.py" "[ -f '$HOME/scripts/fb_auto_trending_v3.py' ]"
check "LaunchAgent chrome-cdp"       "[ -f '$HOME/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist' ]"
check "LaunchAgent fb-auto-poster"   "[ -f '$HOME/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist' ]"
check "Telegram access.json"         "[ -f '$HOME/.claude/channels/telegram/access.json' ]"
check "Nano Banana Pro"              "[ -f '${NANO_BANANA:-/dev/null}' ]"

echo ""
echo -e "  ${CYAN}驗證結果: ${PASSED}/${CHECKS} 通過${NC}"

# ============================================================
# 7. 完成
# ============================================================
header "安裝完成 🦞"

[ "$ERRORS" -gt 0 ] && echo -e "\n  ${YELLOW}有 ${ERRORS} 個問題，請檢查上方的 ✗ 項目${NC}"

echo ""
echo -e "  ${CYAN}接下來手動完成：${NC}"
echo ""
echo "  1. 插 HDMI Dummy Plug（Mac Mini 無螢幕必須）"
echo ""
echo "  2. 啟動 Chrome 並登入 Facebook + X："
echo "     launchctl load ~/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist"
echo "     # VNC 進來 → 登入 facebook.com（繁體中文）+ x.com"
echo "     # 確認能看到 FB 阿蓋龍蝦社團的「留個言吧」"
echo ""
echo "  3. Claude Code 認證："
echo "     claude auth login"
echo ""
echo "  4. OpenClaw 初始化："
echo "     openclaw init"
echo ""
echo "  5. 啟動自動發文："
echo "     launchctl load ~/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist"
echo "     tail -f ~/scripts/fb_auto_poster_v3.log"
echo ""
