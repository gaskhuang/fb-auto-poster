#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# FB Auto Poster — 打包腳本（在舊 Mac 上執行）
# 把所有必要檔案打包成 tar.gz，上傳雲端後在新 Mac 解壓縮
# ============================================================

CYAN='\033[0;36m'
GREEN='\033[0;32m'
NC='\033[0m'

info() { echo -e "  ${CYAN}→${NC}  $1"; }
ok()   { echo -e "  ${GREEN}✓${NC}  $1"; }

PACK_DIR="$(mktemp -d)/fb-auto-poster"
OUTPUT="$HOME/Desktop/fb-auto-poster.tar.gz"

echo ""
echo -e "${CYAN}══════════════════════════════════════════${NC}"
echo -e "${CYAN}  FB Auto Poster 打包${NC}"
echo -e "${CYAN}══════════════════════════════════════════${NC}"
echo ""

mkdir -p "$PACK_DIR/payload/scripts"
mkdir -p "$PACK_DIR/payload/skills"
mkdir -p "$PACK_DIR/payload/claude"
mkdir -p "$PACK_DIR/payload/openclaw"
mkdir -p "$PACK_DIR/payload/chrome-fb-profile"
mkdir -p "$PACK_DIR/payload/LaunchAgents"
mkdir -p "$PACK_DIR/skill/scripts"

# --- Skill 本身 ---
info "打包 skill..."
cp ~/.claude/skills/fb-auto-poster-setup/SKILL.md "$PACK_DIR/skill/"
cp ~/.claude/skills/fb-auto-poster-setup/scripts/setup.sh "$PACK_DIR/skill/scripts/"
cp ~/.claude/skills/fb-auto-poster-setup/scripts/pack.sh  "$PACK_DIR/skill/scripts/"
ok "skill"

# --- 主腳本 + 歷史 ---
info "打包主腳本..."
cp ~/scripts/fb_auto_trending_v3.py "$PACK_DIR/payload/scripts/"
[ -f ~/scripts/fb_auto_post_history_v3.json ] && \
  cp ~/scripts/fb_auto_post_history_v3.json "$PACK_DIR/payload/scripts/"
ok "fb_auto_trending_v3.py"

# --- last30days ---
info "打包 last30days..."
cp -r ~/skills/last30days "$PACK_DIR/payload/skills/"
ok "last30days"

# --- Claude Code 設定 ---
info "打包 Claude Code 設定..."
[ -f ~/.claude/settings.json ]       && cp ~/.claude/settings.json       "$PACK_DIR/payload/claude/"
[ -f ~/.claude/settings.local.json ] && cp ~/.claude/settings.local.json "$PACK_DIR/payload/claude/"
[ -d ~/.claude/channels ]  && rsync -a --safe-links ~/.claude/channels/  "$PACK_DIR/payload/claude/channels/"
[ -d ~/.claude/plugins ]   && rsync -a --safe-links ~/.claude/plugins/   "$PACK_DIR/payload/claude/plugins/"
[ -d ~/.claude/skills ]    && rsync -a --safe-links --exclude='*/.*' ~/.claude/skills/ "$PACK_DIR/payload/claude/skills/"
ok "Claude Code 設定"

# --- OpenClaw hooks + credentials ---
info "打包 OpenClaw hooks..."
[ -d ~/.openclaw/hooks ]       && cp -r ~/.openclaw/hooks       "$PACK_DIR/payload/openclaw/"
[ -d ~/.openclaw/credentials ] && cp -r ~/.openclaw/credentials "$PACK_DIR/payload/openclaw/"
ok "OpenClaw hooks"

# --- Chrome FB profile ---
info "打包 Chrome profile（較大，請稍候）..."
cp -r ~/chrome-fb-profile/ "$PACK_DIR/payload/chrome-fb-profile/"
ok "Chrome profile"

# --- LaunchAgent plists ---
info "打包 LaunchAgent..."
cp ~/Library/LaunchAgents/com.agaikid.chrome-cdp-fb.plist "$PACK_DIR/payload/LaunchAgents/"
cp ~/Library/LaunchAgents/com.agaikid.fb-auto-poster.plist "$PACK_DIR/payload/LaunchAgents/"
ok "LaunchAgent"

# --- Nano Banana Pro ---
info "尋找 Nano Banana Pro..."
NANO_BANANA=$(find ~/.npm ~/.nvm ~/skills -path "*/nano-banana-pro/scripts/generate_image.py" 2>/dev/null | head -1)
if [ -n "$NANO_BANANA" ]; then
    NANO_DIR=$(dirname "$(dirname "$NANO_BANANA")")
    mkdir -p "$PACK_DIR/payload/nano-banana-pro"
    cp -r "$NANO_DIR" "$PACK_DIR/payload/nano-banana-pro/"
    ok "Nano Banana Pro"
else
    echo -e "  ⚠  找不到 Nano Banana Pro，跳過"
fi

# --- setup.sh 放到根目錄，讓解壓後直接跑 ---
cp ~/.claude/skills/fb-auto-poster-setup/scripts/setup.sh "$PACK_DIR/setup.sh"
chmod +x "$PACK_DIR/setup.sh"

# --- 打包 ---
echo ""
info "壓縮中..."
tar -czf "$OUTPUT" -C "$(dirname "$PACK_DIR")" "$(basename "$PACK_DIR")"

SIZE=$(du -sh "$OUTPUT" | cut -f1)
echo ""
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo -e "${GREEN}  打包完成！${NC}"
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo ""
echo "  檔案：$OUTPUT"
echo "  大小：$SIZE"
echo ""
echo "  上傳雲端後，在新 Mac 執行："
echo ""
echo "    tar -xzf fb-auto-poster.tar.gz"
echo "    cd fb-auto-poster"
echo "    bash setup.sh"
echo ""

# 清理暫存
rm -rf "$(dirname "$PACK_DIR")"
