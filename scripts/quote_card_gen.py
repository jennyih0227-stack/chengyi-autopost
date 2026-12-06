#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
編號語錄卡產生器 — 誠毅傳承（藏青金版型，1080x1080）
把 posts/posts.json 裡指定 id 的語錄，套進 quote_card/template.html，
用 Edge 無頭模式渲染成 2x 高清圖，再縮成 1080 存到 posts/images/<NN_title>.jpg。

用法：
  python scripts/quote_card_gen.py 61 62 63      # 只渲染這幾個 id
  python scripts/quote_card_gen.py 61-80         # 渲染 id 61 到 80
  python scripts/quote_card_gen.py --all-new     # 渲染所有 posts/images 裡還沒有圖的語錄(id<100)
"""
import os, sys, json, html, subprocess, tempfile, shutil, time
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS_DIR = os.path.join(ROOT, "posts")
IMG_DIR = os.path.join(POSTS_DIR, "images")
CARD_DIR = os.path.join(ROOT, "quote_card")
TEMPLATE = os.path.join(CARD_DIR, "template.html")

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]


def find_edge():
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    raise RuntimeError("找不到 Edge（msedge.exe），請確認已安裝 Microsoft Edge。")


def load_posts():
    with open(os.path.join(POSTS_DIR, "posts.json"), encoding="utf-8") as f:
        return json.load(f)


def _wait_for_file(path, timeout=40):
    """Edge 無頭截圖是非同步寫檔，等檔案出現且大小穩定。"""
    deadline = time.time() + timeout
    last = -1
    while time.time() < deadline:
        if os.path.exists(path):
            sz = os.path.getsize(path)
            if sz > 0 and sz == last:
                return True
            last = sz
        time.sleep(0.4)
    return os.path.exists(path) and os.path.getsize(path) > 0


def render_card(post, edge):
    num = f"{post['id']:02d}"
    theme = html.escape(post.get("theme", ""))
    title = html.escape(post.get("title", ""))
    body = html.escape(post.get("body", ""))

    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    page = (tpl.replace("{{NUM}}", num)
               .replace("{{THEME}}", theme)
               .replace("{{TITLE}}", title)
               .replace("{{BODY}}", body))

    # 重要：Edge 無頭對「中文路徑」會讀不到/寫不出，一律在 ASCII 暫存資料夾作業
    work = tempfile.mkdtemp(prefix="cycard_")
    try:
        shutil.copy(os.path.join(CARD_DIR, "emblem.png"),
                    os.path.join(work, "emblem.png"))
        render_html = os.path.join(work, "render.html")
        with open(render_html, "w", encoding="utf-8") as f:
            f.write(page)
        png_path = os.path.join(work, "card.png")
        udd = os.path.join(work, "udd")  # 獨立 user-data-dir，避免接手你已開著的 Edge

        cmd = [
            edge,
            "--headless=old",
            "--disable-gpu",
            "--no-sandbox",
            f"--user-data-dir={udd}",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            "--window-size=1080,1080",
            "--default-background-color=00000000",
            "--virtual-time-budget=5000",
            f"--screenshot={png_path}",
            "file:///" + render_html.replace("\\", "/"),
        ]
        subprocess.run(cmd, capture_output=True, timeout=120)
        if not _wait_for_file(png_path):
            raise RuntimeError(f"Edge 未產出截圖：id={post['id']}")

        img = Image.open(png_path).convert("RGB")
        if img.size != (1080, 1080):
            img = img.resize((1080, 1080), Image.LANCZOS)
        out_name = f"{num}_{post['title']}.jpg"
        out_path = os.path.join(IMG_DIR, out_name)
        img.save(out_path, "JPEG", quality=92)
        return out_name, os.path.getsize(out_path) // 1024
    finally:
        shutil.rmtree(work, ignore_errors=True)


def parse_ids(args, posts):
    ids = []
    by_id = {p["id"]: p for p in posts}
    if "--all-new" in args:
        for p in posts:
            if p["id"] < 100:
                exists = any(fn.startswith(f"{p['id']:02d}_")
                             for fn in os.listdir(IMG_DIR))
                if not exists:
                    ids.append(p["id"])
        return ids
    for a in args:
        if "-" in a and not a.startswith("-"):
            lo, hi = a.split("-")
            ids += list(range(int(lo), int(hi) + 1))
        else:
            ids.append(int(a))
    return [i for i in ids if i in by_id]


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return
    posts = load_posts()
    by_id = {p["id"]: p for p in posts}
    edge = find_edge()
    ids = parse_ids(args, posts)
    if not ids:
        print("沒有要渲染的 id。")
        return
    print(f"準備渲染 {len(ids)} 張：{ids}")
    for pid in ids:
        post = by_id[pid]
        name, kb = render_card(post, edge)
        print(f"  [OK] {name}  ({kb} KB)")
    print("完成。")


if __name__ == "__main__":
    main()
