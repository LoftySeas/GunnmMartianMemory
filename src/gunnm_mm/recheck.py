"""Build a read-only, single-entry visual review sheet from ParaTranz or a local export."""
from __future__ import annotations

import argparse
from base64 import b64encode
from getpass import getpass
from html import escape
from html.parser import HTMLParser
import http.client
import json
import os
from pathlib import Path
import re
from urllib.parse import urljoin

SITE = "https://paratranz.cn"
TAG = re.compile(r"-\{.*?\}-", re.S)


class Captures(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages: dict[int, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return
        values = dict(attrs)
        match = re.fullmatch(r"第 ([1-9][0-9]*) 页", values.get("alt") or "")
        if not match:
            return
        src = values.get("src") or ""
        if not re.fullmatch(r"(?:https://paratranz\.cn)?/media/[a-f0-9]{32}\.webp", src):
            raise ValueError("untrusted screenshot URL")
        page = int(match[1])
        if page in self.pages:
            raise ValueError("duplicate page")
        self.pages[page] = urljoin(SITE, src)


def fetch(project: int, sid: int) -> dict:
    token = os.environ.get("PARATRANZ_TOKEN") or getpass("ParaTranz token: ")
    if not token.strip():
        raise ValueError("missing token")
    conn = http.client.HTTPSConnection("paratranz.cn", timeout=40)
    try:
        conn.request("GET", f"/api/projects/{project}/strings/{sid}",
                     headers={"Authorization": "Bearer " + token.strip()})
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError(f"ParaTranz HTTP {res.status}")
        row = json.loads(res.read(2**20))
    finally:
        conn.close()
    if row["id"] != sid or row["project"] != project:
        raise ValueError("unexpected project or entry")
    return row


def select(path: Path, key: str) -> dict:
    data = json.loads(path.read_text("utf-8-sig"))
    if isinstance(data, dict):
        data = data.get("results", [data])
    found = [r for r in data if r["key"] == key]
    if len(found) != 1:
        raise ValueError("expected one matching key in the export")
    return found[0]


def sheet(row: dict, page: int | None = None, capture: Path | None = None,
          proposal: str | None = None) -> str:
    images = Captures()
    images.feed(row.get("context") or "")
    images.close()
    if page is not None and page not in images.pages:
        raise ValueError(f"page unavailable, available pages: {sorted(images.pages)}")
    if capture and page is None:
        raise ValueError("select a page for the comparison")
    key = escape(row["key"])
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
             '<meta name="referrer" content="no-referrer">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
             'img-src https://paratranz.cn data:; style-src \'unsafe-inline\'">',
             f'<title>{key}</title><style>body{{max-width:1120px;margin:2em auto;padding:0 16px;'
             'font:16px/1.55 system-ui;color:#153333;background:#f5f7f5;overflow-wrap:anywhere}'
             'section{display:flex;gap:14px;flex-wrap:wrap}figure{margin:0;flex:1 1 340px}'
             'img{width:100%}p{white-space:pre-wrap;background:white;padding:10px}'
             'b{color:#a33116}</style><main>',
             f'<h1>{key}</h1>历史画面仅供对照，可能早于当前译文。点击图片查看大图。']
    if not images.pages:
        parts.append("<p>本条没有已标页的实机图。</p>")
    parts.append("<section>")
    for n, url in sorted(images.pages.items()):
        if page is None or page == n:
            parts.append(f'<figure>历史图 · 第 {n} 页<a href="{url}" target="_blank" rel="noopener">'
                         f'<img src="{url}" alt="第 {n} 页，需联网查看"></a></figure>')
    if capture:
        raw = capture.read_bytes()
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("comparison capture must be PNG")
        parts.append(f'<figure>本地对照图 · 第 {page} 页（自行确认版本）'
                     f'<img alt="对照图" src="data:image/png;base64,{b64encode(raw).decode()}"></figure>')
    parts.append("</section><h2>整条原文与译文</h2>")
    original = row["original"]
    translation = row.get("translation") or ""
    parts.append(f'<p lang="ja">{escape(original)}</p><p>{escape(translation)}</p>')
    if proposal is not None:
        same = TAG.findall(translation) == TAG.findall(proposal)
        message = "控制符序列一致，仍需核对字形和分页。" if same else "控制符序列有变动，请先复查。"
        parts.append(f"<h2>本地建议</h2><b>{message}</b><p>{escape(proposal)}</p>")
    parts.append("</main></html>")
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--export", type=Path)
    source.add_argument("--id", type=int)
    parser.add_argument("--project", type=int, default=20482)
    parser.add_argument("--key")
    parser.add_argument("--page", type=int)
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--proposal", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.export and not args.key:
        parser.error("--export requires --key")
    row = select(args.export, args.key) if args.export else fetch(args.project, args.id)
    if args.key and row["key"] != args.key:
        parser.error("unexpected key")
    proposal = args.proposal.read_text("utf-8-sig") if args.proposal else None
    html = sheet(row, args.page, args.capture, proposal)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(html)
    print(args.output)


if __name__ == "__main__":
    main()
