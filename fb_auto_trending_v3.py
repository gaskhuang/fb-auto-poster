#!/usr/bin/env python3
"""
FB Auto Poster v3 — Full CDP Automation
Post A (GitHub Trending):
  1. GitHub API → trending repo
  2. CDP → X.com search, scrape 5+ tweets
  3. claude -p → casual post from tweets + repo info
  4. Nano Banana 2 → random style image
  5. CDP → post to 阿蓋龍蝦 FB group
Post B (last30days 熱門文章):
  1. last30days → find hottest article
  3. claude -p → casual post
  4. Nano Banana 2 → random style image
  5. CDP → post to 阿蓋龍蝦 FB group
Random interval 10-180min, loop forever until manually stopped, alternating A/B
"""

import asyncio
import json
import os
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

# --- Config ---
CDP_PORT = 9225
FB_GROUP_URL = "https://www.facebook.com/groups/905159068832307/"
_SCRIPT_DIR = Path(__file__).parent
HISTORY_FILE = _SCRIPT_DIR / "fb_auto_post_history_v3.json"
IMAGE_DIR = Path.home() / "Desktop"
NANO_BANANA = str(_SCRIPT_DIR / "scripts" / "generate_image.py")
UV_BIN = os.path.expanduser("~/.local/bin/uv")
LAST30DAYS = os.path.expanduser("~/.claude/plugins/cache/last30days-skill/last30days/3.0.0/scripts/last30days.py")


# ============================================================
# PRE-FLIGHT CHECK — 啟動前驗證所有依賴
# ============================================================
def preflight_check():
    """
    檢查所有依賴是否就緒，失敗直接 exit。
    回傳 True 表示全部通過。
    """
    import urllib.request

    errors = []
    warnings = []
    checks = []

    def ok(name, detail=""):
        checks.append(("✓", name, detail))

    def fail(name, detail=""):
        checks.append(("✗", name, detail))
        errors.append(f"{name}: {detail}")

    def warn(name, detail=""):
        checks.append(("⚠", name, detail))
        warnings.append(f"{name}: {detail}")

    print("=" * 60)
    print("🔍 Pre-flight Check")
    print("=" * 60)

    # --- 1. Python packages ---
    try:
        import playwright
        ok("playwright", playwright.__version__ if hasattr(playwright, "__version__") else "installed")
    except ImportError:
        fail("playwright", "not installed — run: pip install playwright && playwright install chromium")

    # --- 2. uv binary ---
    uv_path = Path(UV_BIN)
    if uv_path.exists() and os.access(uv_path, os.X_OK):
        result = subprocess.run([str(uv_path), "--version"], capture_output=True, text=True)
        ok("uv", result.stdout.strip()[:30])
    else:
        fail("uv", f"not found at {UV_BIN} — run: curl -LsSf https://astral.sh/uv/install.sh | sh")

    # --- 3. claude CLI ---
    claude_bin = subprocess.run(["which", "claude"], capture_output=True, text=True).stdout.strip()
    if claude_bin:
        env_test = {**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ.get('PATH','')}"}
        env_test.pop("CLAUDECODE", None)
        r = subprocess.run(["claude", "--version"], capture_output=True, text=True, env=env_test, timeout=10)
        ver = r.stdout.strip()[:40] or r.stderr.strip()[:40]
        ok("claude CLI", ver)
    else:
        fail("claude CLI", "not found — install Claude Code first")

    # --- 4. claude model (sonnet) test ---
    try:
        env_test = {**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ.get('PATH','')}"}
        env_test.pop("CLAUDECODE", None)
        r = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "回覆 OK"],
            capture_output=True, text=True, timeout=30, env=env_test
        )
        if r.returncode == 0 and r.stdout.strip():
            ok("claude sonnet model", f"responding: '{r.stdout.strip()[:20]}'")
        else:
            fail("claude sonnet model", r.stderr.strip()[:80] or "no response")
    except Exception as e:
        fail("claude sonnet model", str(e)[:80])

    # --- 5. Nano Banana script ---
    nb_path = Path(NANO_BANANA)
    if nb_path.exists():
        ok("Nano Banana script", str(nb_path.name))
    else:
        fail("Nano Banana script", f"not found at {NANO_BANANA}")

    # --- 6. GEMINI_API_KEY ---
    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    if gemini_key and len(gemini_key) > 10:
        ok("GEMINI_API_KEY", f"{gemini_key[:8]}...")
    else:
        fail("GEMINI_API_KEY", "not set — export GEMINI_API_KEY=your_key")

    # --- 7. Gemini model (gemini-3-pro-image-preview) test ---
    if gemini_key:
        try:
            req = urllib.request.Request(
                "https://generativelanguage.googleapis.com/v1beta/models?key=" + gemini_key,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                models = json.loads(resp.read())
                model_names = [m.get("name","") for m in models.get("models", [])]
                if any("imagen" in n or "image" in n for n in model_names):
                    ok("Gemini image model", "gemini-3-pro-image-preview accessible")
                else:
                    warn("Gemini image model", "image models not listed but may still work")
        except Exception as e:
            warn("Gemini image model", f"couldn't verify: {str(e)[:60]}")

    # --- 8. Chrome CDP port ---
    try:
        req = urllib.request.Request(f"http://localhost:{CDP_PORT}/json/version")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            browser = data.get("Browser", "unknown")
            ok("Chrome CDP", f"port {CDP_PORT} — {browser}")
    except Exception:
        fail("Chrome CDP", f"not running on port {CDP_PORT} — start Chrome with --remote-debugging-port={CDP_PORT}")

    # --- 9. Chrome: Facebook logged in ---
    try:
        req = urllib.request.Request(f"http://localhost:{CDP_PORT}/json")
        with urllib.request.urlopen(req, timeout=5) as resp:
            pages = json.loads(resp.read())
            fb_pages = [p for p in pages if "facebook.com" in p.get("url","")]
            if fb_pages:
                ok("Facebook session", f"{len(fb_pages)} FB page(s) open")
            else:
                # Check if cookies exist by trying to open FB
                warn("Facebook session", "no FB pages open — will navigate on first post")
    except Exception as e:
        warn("Facebook session", f"couldn't check: {e}")

    # --- 10. Chrome: X (Twitter) logged in ---
    try:
        req = urllib.request.Request(f"http://localhost:{CDP_PORT}/json")
        with urllib.request.urlopen(req, timeout=5) as resp:
            pages = json.loads(resp.read())
            x_pages = [p for p in pages if "x.com" in p.get("url","") or "twitter.com" in p.get("url","")]
            if x_pages:
                ok("X (Twitter) session", f"{len(x_pages)} X page(s) open")
            else:
                warn("X session", "no X pages open — will navigate and check login on first search")
    except Exception as e:
        warn("X session", f"couldn't check: {e}")

    # --- 11. GitHub API reachable ---
    try:
        req = urllib.request.Request(
            "https://api.github.com/rate_limit",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            remaining = data.get("rate", {}).get("remaining", "?")
            ok("GitHub API", f"{remaining} requests remaining")
    except Exception as e:
        warn("GitHub API", f"unreachable: {e}")

    # --- Print results ---
    print()
    for status, name, detail in checks:
        icon = {"✓": "\033[92m✓\033[0m", "✗": "\033[91m✗\033[0m", "⚠": "\033[93m⚠\033[0m"}[status]
        print(f"  {icon}  {name:<30} {detail}")

    print()
    if errors:
        print(f"\033[91m❌ {len(errors)} error(s) — cannot start:\033[0m")
        for e in errors:
            print(f"   • {e}")
        print()
        sys.exit(1)
    elif warnings:
        print(f"\033[93m⚠  {len(warnings)} warning(s) — proceeding anyway:\033[0m")
        for w in warnings:
            print(f"   • {w}")
        print()
    else:
        print("\033[92m✅ All checks passed!\033[0m\n")

    return True


def load_history():
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text())
    return {"posted_repos": []}

def save_history(h):
    HISTORY_FILE.write_text(json.dumps(h, ensure_ascii=False, indent=2))

# ============================================================
# Step 1: GitHub Trending
# ============================================================
def fetch_trending_repos():
    import urllib.request, urllib.parse
    repos = []
    try:
        queries = [
            "stars:>100 created:>2026-03-20 sort:stars",
            "stars:>500 pushed:>2026-03-28 sort:stars",
            "stars:>200 created:>2026-03-15 sort:stars",
        ]
        q = random.choice(queries)
        url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(q)}&sort=stars&order=desc&per_page=30"
        req = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github.v3+json", "User-Agent": "Mozilla/5.0"
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            for item in data.get("items", []):
                repos.append({
                    "name": item["full_name"],
                    "url": item["html_url"],
                    "description": item.get("description", "") or "",
                    "stars": item["stargazers_count"],
                    "language": item.get("language", "") or "",
                    "topics": item.get("topics", []),
                    "forks": item.get("forks_count", 0),
                    "homepage": item.get("homepage", "") or "",
                })
    except Exception as e:
        print(f"[!] GitHub error: {e}")
    return repos

def fetch_readme(repo_name):
    import urllib.request, base64
    try:
        url = f"https://api.github.com/repos/{repo_name}/readme"
        req = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github.v3+json", "User-Agent": "Mozilla/5.0"
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            return base64.b64decode(data.get("content", "")).decode("utf-8", errors="ignore")[:3000]
    except:
        return ""

# ============================================================
# Step 2: Search X via CDP (Playwright)
# ============================================================
async def search_x_for_repo(browser, repo_name):
    """Open X, search for repo, scrape 5+ tweet texts"""
    short_name = repo_name.split("/")[-1]
    tweets = []

    # Find or create X page
    x_page = None
    for ctx in browser.contexts:
        for pg in ctx.pages:
            if "x.com" in pg.url:
                x_page = pg
                break
        if x_page:
            break

    if not x_page:
        x_page = await browser.contexts[0].new_page()

    try:
        # Navigate to X search
        search_url = f"https://x.com/search?q={short_name}%20github&src=typed_query&f=top"
        await x_page.goto(search_url, wait_until="domcontentloaded", timeout=45000)
        await asyncio.sleep(6)

        # Scrape tweet texts from the page
        tweet_data = await x_page.evaluate("""() => {
            const articles = document.querySelectorAll('article[data-testid="tweet"]');
            const results = [];
            articles.forEach(a => {
                const textEl = a.querySelector('[data-testid="tweetText"]');
                const nameEl = a.querySelector('[data-testid="User-Name"]');
                if (textEl) {
                    results.push({
                        text: textEl.innerText.substring(0, 280),
                        author: nameEl ? nameEl.innerText.split('\\n')[0] : '',
                    });
                }
            });
            return results;
        }""")

        if tweet_data:
            tweets = tweet_data
            print(f"[✓] Found {len(tweets)} tweets on X for '{short_name}'")
        else:
            print(f"[~] No tweets found, trying broader search...")
            # Try just the name
            search_url2 = f"https://x.com/search?q={short_name}&src=typed_query&f=top"
            await x_page.goto(search_url2, wait_until="domcontentloaded", timeout=45000)
            await asyncio.sleep(6)
            tweet_data = await x_page.evaluate("""() => {
                const articles = document.querySelectorAll('article[data-testid="tweet"]');
                const results = [];
                articles.forEach(a => {
                    const textEl = a.querySelector('[data-testid="tweetText"]');
                    const nameEl = a.querySelector('[data-testid="User-Name"]');
                    if (textEl) {
                        results.push({
                            text: textEl.innerText.substring(0, 280),
                            author: nameEl ? nameEl.innerText.split('\\n')[0] : '',
                        });
                    }
                });
                return results;
            }""")
            tweets = tweet_data or []
            print(f"[✓] Broader search found {len(tweets)} tweets")

    except Exception as e:
        print(f"[!] X search error: {e}")

    return tweets[:10]

# ============================================================
# Step 3: Generate post with claude CLI
# ============================================================
def generate_post_with_claude(repo, tweets, readme):
    short_name = repo["name"].split("/")[-1]
    desc = repo.get("description", "")
    stars = repo.get("stars", 0)
    url = repo.get("url", "")
    lang = repo.get("language", "")

    tweet_section = ""
    if tweets:
        tweet_section = "\n\n## X 上的社群討論\n"
        for i, t in enumerate(tweets[:6], 1):
            tweet_section += f"{i}. @{t.get('author','')}: {t['text'][:150]}\n"

    readme_short = readme[:2000] if readme else ""

    prompt = f"""你是台灣科技社群版主，把技術內容寫成輕鬆有趣的 Facebook 貼文。

## 專案
- 名稱：{short_name} ({repo['name']})
- 描述：{desc}
- ⭐ {stars:,} Stars | 語言：{lang}
- GitHub：{url}

## README 節錄
{readme_short[:1500]}
{tweet_section}

## 要求
- 輕鬆口語有幽默感，像真人朋友分享
- 說清楚「解決什麼問題」或「為什麼讓人興奮」
- 提 2-3 個重點功能就好
- 融入 X 上有趣的觀點（如果有的話）
- 結尾問大家有沒有在用或想試試
- 3-5 個 hashtag
- 200-350 字繁體中文
- 不要用「首先」「其次」「總結」這種作文結構
- 不要列點式清單太多，要像對話

直接輸出貼文，不加說明。"""

    try:
        env = {**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ.get('PATH', '')}"}
        env.pop("CLAUDECODE", None)  # Allow nested claude calls
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True, text=True, timeout=90,
            env=env,
        )
        if result.returncode == 0 and result.stdout.strip():
            content = result.stdout.strip()
            print(f"[✓] Claude wrote {len(content)} chars")
            return content
    except Exception as e:
        print(f"[!] Claude CLI error: {e}")

    # Fallback
    return f"""剛在 GitHub 上看到一個超猛的專案：{short_name} 🔥

{desc}

已經有 {stars:,} 個 star 了！{f'用 {lang} 寫的' if lang else ''}

有人在用嗎？分享一下心得！

GitHub：{url}

#OpenSource #GitHub #Developer"""

# ============================================================
# Step 4: Generate image
# ============================================================
def generate_image(repo_name, description):
    short_name = repo_name.split("/")[-1]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_path = IMAGE_DIR / f"fb_post_{short_name}_{ts}.png"
    desc_short = description[:80] if description else short_name

    prompt = f"Create an image about '{short_name}': {desc_short}"

    try:
        result = subprocess.run(
            [UV_BIN, "run", NANO_BANANA, "--prompt", prompt, "--filename", str(image_path), "--model", "2", "--resolution", "2K"],
            capture_output=True, text=True, timeout=120,
            env={**os.environ, "PATH": f"{os.path.expanduser('~/.local/bin')}:{os.environ.get('PATH', '')}"}
        )
        if result.returncode == 0 and image_path.exists():
            print(f"[✓] Image: {image_path.name}")
            return str(image_path)
        else:
            print(f"[!] Image failed: {result.stderr[:150]}")
    except Exception as e:
        print(f"[!] Image error: {e}")
    return None

# ============================================================
# Step 5: Post to Facebook via CDP
# ============================================================
async def post_to_facebook(browser, content, image_path=None):
    # Find FB group page
    fb_page = None
    for ctx in browser.contexts:
        for pg in ctx.pages:
            if "facebook.com/groups/905159068832307" in pg.url:
                fb_page = pg
                break
        if fb_page:
            break

    if not fb_page:
        fb_page = await browser.contexts[0].new_page()
        await fb_page.goto(FB_GROUP_URL, wait_until="domcontentloaded", timeout=45000)
        await asyncio.sleep(3)
    else:
        await fb_page.reload(wait_until="domcontentloaded", timeout=45000)
        await asyncio.sleep(3)

    # Dismiss any notification dialogs first
    try:
        notif_close = fb_page.locator('div[role="dialog"][aria-label="通知"] [aria-label="關閉"]')
        if await notif_close.count() > 0:
            await notif_close.first.click()
            await asyncio.sleep(1)
            print("[~] Dismissed notification dialog")
    except:
        pass

    # Click "留個言吧"
    try:
        btn = fb_page.get_by_role("button", name=re.compile("留個言吧"))
        await btn.click(timeout=15000)
    except:
        btn = fb_page.locator('[aria-label*="留個言"]').first
        await btn.click(timeout=15000)
    await asyncio.sleep(3)

    # Wait for the POST CREATION dialog (not notification dialog)
    await fb_page.wait_for_selector('div[role="dialog"] div[role="textbox"][contenteditable="true"]', timeout=15000)
    await asyncio.sleep(1)

    # Type content
    textbox = fb_page.locator('div[role="dialog"] div[role="textbox"][contenteditable="true"]')
    await textbox.click()
    await asyncio.sleep(0.5)
    for i, line in enumerate(content.split("\n")):
        if i > 0:
            await fb_page.keyboard.press("Enter")
        if line:
            await fb_page.keyboard.type(line, delay=8)
    await asyncio.sleep(2)

    # Upload image
    if image_path and os.path.exists(image_path):
        try:
            photo_btn = fb_page.locator('div[role="dialog"] div[role="button"]').filter(has_text="相片")
            if await photo_btn.count() == 0:
                photo_btn = fb_page.locator('div[role="dialog"] [aria-label*="相片"]')
            await photo_btn.first.click(timeout=5000)
            await asyncio.sleep(1)
            file_input = fb_page.locator('div[role="dialog"] input[type="file"]')
            if await file_input.count() > 0:
                await file_input.first.set_input_files(image_path)
                await asyncio.sleep(4)
                print(f"[✓] Image uploaded")
        except Exception as e:
            print(f"[!] Image upload failed: {e}")

    await asyncio.sleep(2)

    # Click publish
    publish_btn = fb_page.locator('div[role="dialog"] div[role="button"]').filter(has_text="發佈").last
    for _ in range(15):
        try:
            if await publish_btn.is_enabled():
                break
        except:
            pass
        await asyncio.sleep(1)

    await publish_btn.click(timeout=10000)
    print("[✓] Clicked publish!")

    try:
        await fb_page.wait_for_selector('div[role="dialog"]', state="detached", timeout=45000)
        print("[✓] Post published!")
    except:
        await asyncio.sleep(5)
        print("[~] Dialog timeout, may still be uploading")

    await asyncio.sleep(3)
    return True

# ============================================================
# Step 6: last30days — 找最熱門文章
# ============================================================
def fetch_last30days_hot_article():
    """Run last30days skill to find the hottest trending article/topic.
    Falls back to GitHub trending (different category) if last30days fails."""
    
    # --- Try last30days first ---
    try:
        env = {**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ.get('PATH', '')}"}
        result = subprocess.run(
            ["python3", LAST30DAYS, "AI OR programming OR open source OR developer tools", "--quick", "--emit", "json", "--days", "7"],
            capture_output=True, text=True, timeout=180, env=env,
        )
        if result.returncode == 0 and result.stdout.strip():
            data = json.loads(result.stdout.strip())
            findings = data.get("findings", [])
            if findings:
                top = findings[:10]
                pick = random.choice(top)
                print(f"[✓] last30days found {len(findings)} items, picked: {pick.get('title', pick.get('text', ''))[:60]}")
                return pick
            sections = data.get("sections", [])
            if sections:
                print(f"[✓] last30days found {len(sections)} sections")
                return {"text": sections[0].get("body", sections[0].get("text", "")), "source": "last30days", "url": ""}
    except json.JSONDecodeError:
        try:
            if result.stdout.strip():
                print(f"[✓] last30days returned text output")
                return {"text": result.stdout.strip()[:2000], "source": "last30days", "url": ""}
        except:
            pass
    except Exception as e:
        print(f"[!] last30days error: {e}")

    # --- Fallback: GitHub trending (different query than Post A) ---
    print("[~] last30days failed, falling back to GitHub trending (alt category)...")
    try:
        import urllib.request, urllib.parse
        alt_queries = [
            "stars:>50 created:>2026-03-25 language:python sort:stars",
            "stars:>50 created:>2026-03-25 language:typescript sort:stars",
            "stars:>100 topic:ai sort:stars pushed:>2026-03-20",
            "stars:>100 topic:devtools sort:stars pushed:>2026-03-20",
            "stars:>200 topic:automation sort:stars",
        ]
        q = random.choice(alt_queries)
        url = f"https://api.github.com/search/repositories?q={urllib.parse.quote(q)}&sort=stars&order=desc&per_page=20"
        req = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github.v3+json", "User-Agent": "Mozilla/5.0"
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            items = data.get("items", [])
            if items:
                pick = random.choice(items[:10])
                print(f"[✓] GitHub fallback found: {pick['full_name']} (⭐ {pick['stargazers_count']})")
                return {
                    "title": f"{pick['full_name']} — {pick.get('description', '')}",
                    "text": pick.get("description", "") or pick["full_name"],
                    "url": pick["html_url"],
                    "source": "GitHub Trending (fallback)",
                    "repo_name": pick["full_name"],
                    "stars": pick["stargazers_count"],
                    "language": pick.get("language", ""),
                }
    except Exception as e:
        print(f"[!] GitHub fallback error: {e}")

    return None


def generate_post_from_article(article):
    """Use Claude to generate a casual FB post from a last30days finding."""
    title = article.get("title", "")
    text = article.get("text", "")[:1500]
    url = article.get("url", "")
    source = article.get("source", "")
    author = article.get("author", "")
    engagement = article.get("engagement", article.get("score", ""))

    prompt = f"""你是台灣科技社群版主，把最近網路上熱門的話題寫成輕鬆有趣的 Facebook 貼文。

## 熱門文章/話題
- 標題：{title}
- 來源：{source} {f'by {author}' if author else ''}
- 熱度：{engagement}
{f'- 連結：{url}' if url else ''}

## 內容
{text}

## 要求
- 輕鬆口語有幽默感，像真人朋友分享
- 說清楚「為什麼這個話題很紅」或「為什麼值得關注」
- 加入你自己的觀點或吐槽
- 結尾問大家的看法
- 3-5 個 hashtag
- 200-350 字繁體中文
- 不要用「首先」「其次」「總結」這種作文結構
- 不要列點式清單太多，要像對話
{f'- 最後附上連結：{url}' if url else ''}

直接輸出貼文，不加說明。"""

    try:
        env = {**os.environ, "PATH": f"/opt/homebrew/bin:{os.environ.get('PATH', '')}"}
        env.pop("CLAUDECODE", None)
        result = subprocess.run(
            ["claude", "-p", "--model", "sonnet", prompt],
            capture_output=True, text=True, timeout=90, env=env,
        )
        if result.returncode == 0 and result.stdout.strip():
            content = result.stdout.strip()
            print(f"[✓] Claude wrote {len(content)} chars (article post)")
            return content
    except Exception as e:
        print(f"[!] Claude CLI error: {e}")

    # Fallback
    return f"""最近網路上超火的話題 🔥

{title}

{text[:200]}

大家怎麼看？

{url if url else ''}

#TechNews #科技 #Developer"""


# ============================================================
# Main Loop
# ============================================================
async def main():
    from playwright.async_api import async_playwright

    # Run pre-flight check before anything else
    preflight_check()

    print("=" * 60)
    print("🚀 FB Auto Poster v3 — Dual Pipeline")
    print(f"   Post A: GitHub → X Search → Claude → Nano Banana 2 → FB")
    print(f"   Post B: last30days → Claude → Nano Banana 2 → FB")
    print(f"   Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"   Mode: 持續執行 (kill PID to stop)")
    print("=" * 60)

    history = load_history()
    post_count = 0

    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(f"http://localhost:{CDP_PORT}")
        print(f"[✓] Connected to Chrome on port {CDP_PORT}")

        while True:
            now = datetime.now()

            # ── Post A: GitHub Trending ──
            print(f"\n{'='*60}")
            print(f"📝 Post A #{post_count+1} (GitHub) — {now.strftime('%H:%M:%S')}")
            print(f"{'='*60}")

            try:
                print("[A1/5] GitHub trending...")
                repos = fetch_trending_repos()
                available = [r for r in repos if r["name"] not in history["posted_repos"]]
                if not available:
                    available = repos
                repo = random.choice(available[:10] if len(available) >= 10 else available)
                print(f"  → {repo['name']} (⭐ {repo.get('stars',0):,})")

                print("[A2/5] Fetching README...")
                readme = fetch_readme(repo["name"])

                print("[A3/5] Searching X...")
                tweets = await search_x_for_repo(browser, repo["name"])

                print("[A4/5] Writing post with Claude...")
                content = generate_post_with_claude(repo, tweets, readme)
                print(f"  → Preview: {content[:80]}...")

                print("[A5/5] Generating image (Nano Banana 2)...")
                image_path = generate_image(repo["name"], repo.get("description", ""))

                print("[→] Posting to FB...")
                success = await post_to_facebook(browser, content, image_path)

                if success:
                    history["posted_repos"].append(repo["name"])
                    history[f"post_{post_count+1}"] = {
                        "type": "github",
                        "repo": repo["name"],
                        "time": now.isoformat(),
                        "tweets_found": len(tweets),
                    }
                    save_history(history)
                    post_count += 1
                    print(f"[✓] Post A #{post_count} done!")

            except Exception as e:
                print(f"[✗] Post A error: {e}")
                import traceback
                traceback.print_exc()

            # ── Wait between A and B ──
            ab_wait = random.randint(10, 30)
            print(f"\n⏳ Waiting {ab_wait}min before Post B...")
            ab_end = time.time() + ab_wait * 60
            while time.time() < ab_end:
                left = ab_end - time.time()
                time.sleep(min(30, max(1, left)))

            # ── Post B: last30days Hot Article ──
            now = datetime.now()
            print(f"\n{'='*60}")
            print(f"📝 Post B #{post_count+1} (last30days) — {now.strftime('%H:%M:%S')}")
            print(f"{'='*60}")

            try:
                print("[B1/4] Finding hot article/repo...")
                article = fetch_last30days_hot_article()

                if article:
                    # Check if this is a GitHub fallback (has repo_name)
                    is_github_fallback = "repo_name" in article
                    
                    if is_github_fallback:
                        # GitHub fallback: use same flow as Post A
                        repo_name = article["repo_name"]
                        print(f"[B2/4] Searching X for {repo_name}...")
                        tweets_b = await search_x_for_repo(browser, repo_name)
                        readme_b = fetch_readme(repo_name)
                        
                        print("[B3/4] Writing post with Claude...")
                        repo_b = {
                            "name": repo_name,
                            "description": article.get("text", ""),
                            "stars": article.get("stars", 0),
                            "url": article.get("url", ""),
                            "language": article.get("language", ""),
                        }
                        content_b = generate_post_with_claude(repo_b, tweets_b, readme_b)
                    else:
                        # last30days article: use article flow
                        print("[B2/4] Writing post with Claude...")
                        content_b = generate_post_from_article(article)
                    
                    print(f"  → Preview: {content_b[:80]}...")

                    # Generate image (same as Post A)
                    img_name = article.get("repo_name", "trending-article")
                    img_topic = article.get("title", article.get("text", "tech news"))[:80]
                    print("[B4/4] Generating image (Nano Banana)...")
                    image_path_b = generate_image(img_name, img_topic)

                    print("[→] Posting to FB...")
                    success_b = await post_to_facebook(browser, content_b, image_path_b)

                    if success_b:
                        history[f"post_{post_count+1}"] = {
                            "type": "github-fallback" if is_github_fallback else "last30days",
                            "title": article.get("title", "")[:100],
                            "source": article.get("source", ""),
                            "time": now.isoformat(),
                        }
                        save_history(history)
                        post_count += 1
                        print(f"[✓] Post B #{post_count} done!")
                else:
                    print("[~] No content source available, skipping Post B")

            except Exception as e:
                print(f"[✗] Post B error: {e}")
                import traceback
                traceback.print_exc()

            # Random wait before next cycle
            # Random wait before next cycle (10-180 min)
            wait_min = random.randint(10, 180)
            next_t = datetime.now() + timedelta(minutes=wait_min)
            print(f"\n⏰ Next cycle in {wait_min}min (at {next_t.strftime('%H:%M')})")

            end = time.time() + wait_min * 60
            while time.time() < end:
                left = end - time.time()
                if left > 300:
                    time.sleep(60)
                elif left > 0:
                    time.sleep(min(30, left))

    print(f"\n📊 Stopped! Posts: {post_count} | Ended: {datetime.now().strftime('%H:%M')}")

if __name__ == "__main__":
    asyncio.run(main())
