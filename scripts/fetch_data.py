#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
上海学区速查 —— 数据抓取与解析

每日由 GitHub Actions 运行：
1. 访问各区教育专栏（https://www.shanghai.gov.cn/{site}/）列出当年公告；
2. 按关键词匹配到「划片 / 对口 / 地段」类公告，取年度最新的一条；
3. 用对应解析器转成统一的 items / pairs 结构；
4. 任一转出环节失败时保留上一次的数据（不清空），只在 status 里标注。

只依赖 Python 标准库。
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_FILE = DATA_DIR / "schools.json"

CST = timezone(timedelta(hours=8))
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# ---------------------------------------------------------------- 数据源清单
# site: 市政府网区级教育专栏路径前缀；match: 公告标题关键词（全部命中才算）
SOURCES = [
    {
        "key": "pd_primary",
        "district": "浦东新区",
        "site": "pdxqywjy",
        "match": ["公办小学", "地段"],
        "level": 0,
        "parser": "pudong",
    },
    {
        "key": "pd_junior",
        "district": "浦东新区",
        "site": "pdxqywjy",
        "match": ["公办初中", "地段"],
        "level": 1,
        "parser": "pudong",
    },
    {
        "key": "mh_junior",
        "district": "闵行区",
        "site": "mhqywjy",
        "match": ["公办初中", "划片"],
        "level": 1,
        "parser": "minhang",
    },
    {
        "key": "mh_primary",
        "district": "闵行区",
        "site": "mhqywjy",
        "match": ["公办小学", "划片"],
        "level": 0,
        "parser": "minhang",
    },
    {
        "key": "hp_pair",
        "district": "黄浦区",
        "site": "hpqywjy",
        "match": ["初中预备班", "对口"],
        "level": None,
        "parser": "huangpu_pair",
    },
    {
        "key": "pt_pair",
        "district": "普陀区",
        "site": "ptqywjy",
        "match": ["小学升初中", "对口"],
        "level": None,
        "parser": "putuo_pair",
    },
]


def fetch(url: str, retries: int = 3, timeout: int = 45) -> str:
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            raw = urllib.request.urlopen(req, timeout=timeout).read()
            return raw.decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + i * 3)
    raise RuntimeError(f"抓取失败 {url}: {last}")


def find_announcements(site: str) -> list[tuple[int, str, str]]:
    """返回 [(年份, 标题, 绝对URL)]，按年份倒序。"""
    html = fetch(f"https://www.shanghai.gov.cn/{site}/")
    out = []
    for href, title in re.findall(r'href="([^"]+)"[^>]*>([^<]{4,120})</a>', html):
        t = re.sub(r"\s+", " ", unescape(title)).strip()
        m = re.search(r"(20\d\d)", t)
        if not m:
            continue
        u = href if href.startswith("http") else "https://www.shanghai.gov.cn" + href
        out.append((int(m.group(1)), t, u))
    out.sort(key=lambda x: (-x[0], x[2]))
    return out


def pick(anns: list[tuple[int, str, str]], keywords: list[str]) -> tuple[int, str, str] | None:
    for year, title, url in anns:
        if all(k in title for k in keywords):
            return year, title, url
    return None


# ---------------------------------------------------------------- 表格工具
def cells(tr: str) -> list[str]:
    tds = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)
    out = []
    for t in tds:
        t = re.sub(r"<br\s*/?>", " ", t)
        t = re.sub(r"<[^>]+>", "", t)
        out.append(re.sub(r"\s+", " ", unescape(t)).strip())
    return out


def rows_of(html: str) -> list[list[str]]:
    return [cells(tr) for tr in re.findall(r"<tr[^>]*>.*?</tr>", html, re.S)]


def split_items(s: str) -> list[str]:
    """按顿号/分号切分，跳过括号内部的顿号。"""
    items, buf, depth = [], "", 0
    for ch in s:
        if ch in "（(":
            depth += 1
            buf += ch
        elif ch in "）)":
            depth = max(0, depth - 1)
            buf += ch
        elif ch in "、，；;" and depth == 0:
            items.append(buf)
            buf = ""
        else:
            buf += ch
    if buf:
        items.append(buf)
    return [i.strip().strip("。").strip() for i in items if i.strip()]


# ---------------------------------------------------------------- 解析器
def parse_pudong(html: str, level: int) -> list[list]:
    """浦东：7 列 —— 年级/序号/学校/对口地段/街镇/小区/说明。

    统一行结构：[街镇, 小区, 学校, 层级, 对口门牌, 备注]
    """
    grade = "1" if level == 0 else "6"
    items = []
    for c in rows_of(html):
        if len(c) == 7 and c[0] == grade:
            school, addr, street, community, note = c[2], c[3], c[4], c[5], c[6]
            items.append([street, community or addr, school, level, addr, note])
    return items


def parse_minhang(html: str, level: int) -> list[list]:
    """闵行：4 列 —— 序号/学校/地址/招生划片范围（顿号分隔的小区）。

    统一行结构同上。闵行公告不带街镇，留空。
    """
    items = []
    for c in rows_of(html):
        if len(c) < 4 or not c[0].isdigit():
            continue
        school, area = c[1].strip(), c[3]
        for piece in split_items(area):
            piece = piece.strip()
            if not piece:
                continue
            m = re.match(r"^(.*?)[（(]([^）)]*)[）)]\s*$", piece)
            if m and m.group(1).strip():
                name, addr = m.group(1).strip(), m.group(2).strip()
            elif re.match(r"^[\u4e00-\u9fa5]{1,12}[路街弄号]", piece):
                name, addr = piece, piece
            else:
                name, addr = piece, ""
            items.append(["", name, school, level, addr, ""])
    return items


def parse_huangpu_pair(html: str) -> list[list]:
    """黄浦：3 列 —— 序号/毕业小学/对口中学。"""
    pairs = []
    for c in rows_of(html):
        if len(c) == 3 and c[0].isdigit():
            jr = re.sub(r"\s+", "", c[2])
            for p in re.split(r"[、，\s]+", c[1]):
                p = p.strip()
                if p and not p.startswith("（"):
                    pairs.append([p, jr])
    return pairs


def parse_putuo_pair(html: str) -> list[list]:
    """普陀：6 列 —— 三组（小学/对口中学），单元格内多校以空格分隔。"""
    pairs = []
    for c in rows_of(html):
        if len(c) != 6 or c[0] == "小 学":
            continue
        for i in (0, 2, 4):
            jr = re.sub(r"\s+", "", c[i + 1])
            toks, out = c[i].split(), []
            for t in toks:
                if t in ("小学部", "（电脑派位）", "(电脑派位)"):
                    if out:
                        out[-1] += t
                else:
                    out.append(t)
            # 合并被空格切断的校名（“华东师大”+“四附中”）
            merged = []
            for t in out:
                if merged and merged[-1].endswith(("附中", "附小")) and not t.startswith("小学部"):
                    merged[-1] += t
                else:
                    merged.append(t)
            for p in merged:
                if p:
                    pairs.append([p, jr])
    return pairs


PARSERS = {
    "pudong": lambda h, lv: parse_pudong(h, lv),
    "minhang": lambda h, lv: parse_minhang(h, lv),
    "huangpu_pair": lambda h, lv: parse_huangpu_pair(h),
    "putuo_pair": lambda h, lv: parse_putuo_pair(h),
}


# ---------------------------------------------------------------- 主流程
def main() -> int:
    DATA_DIR.mkdir(exist_ok=True)
    old = {}
    if OUT_FILE.exists():
        try:
            old = json.loads(OUT_FILE.read_text("utf-8"))
        except Exception:  # noqa: BLE001
            old = {}

    items, pairs, status = [], [], []
    for src in SOURCES:
        entry = {"key": src["key"], "district": src["district"], "level": src["level"]}
        try:
            anns = find_announcements(src["site"])
            hit = pick(anns, src["match"])
            if not hit:
                raise RuntimeError("未找到匹配公告")
            year, title, url = hit
            html = fetch(url)
            parsed = PARSERS[src["parser"]](html, src["level"])
            if not parsed:
                raise RuntimeError(f"解析结果为空（页面结构可能已变化）：{url}")
            entry.update({"title": title, "url": url, "year": year, "rows": len(parsed)})
            if src["parser"].endswith("_pair"):
                pairs.extend([src["district"]] + p for p in parsed)
            else:
                items.extend([src["district"]] + p for p in parsed)
            print(f"[OK] {src['key']} {year} {title} -> {len(parsed)} 行")
        except Exception as e:  # noqa: BLE001
            # 失败时回退到旧数据，避免某区官网临时不可用导致整表丢失
            fallback = [r for r in old.get("items", []) if r[0] == src["district"] and r[4] == src["level"]]
            if src["level"] is None:
                fallback = [r for r in old.get("pairs", []) if r[0] == src["district"]]
            if fallback:
                (pairs if src["level"] is None else items).extend(fallback)
                entry.update({"error": str(e), "fallback": len(fallback)})
                print(f"[WARN] {src['key']} 抓取失败，沿用上次数据 {len(fallback)} 行：{e}", file=sys.stderr)
            else:
                entry.update({"error": str(e)})
                print(f"[FAIL] {src['key']} {e}", file=sys.stderr)
        status.append(entry)

    # 去重（同小区同校同层级合并门牌）
    # 行结构：[区, 街镇, 小区, 学校, 层级, 对口门牌, 备注]
    agg, order = {}, []
    for it in items:
        street, community, school, level, addr, note = it[1], it[2], it[3], it[4], it[5], it[6]
        k = (it[0], community, school, level)
        if k in agg:
            if addr and addr not in agg[k][5]:
                agg[k][5] = f"{agg[k][5]}、{addr}" if agg[k][5] else addr
        else:
            agg[k] = [it[0], street, community, school, level, addr, note]
            order.append(k)
    items = [agg[k] for k in order]

    dedup, seen = [], set()
    for p in pairs:
        k = (p[0], p[1], p[2])
        if k not in seen:
            seen.add(k)
            dedup.append(p)
    pairs = dedup

    payload = {
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "sources": status,
        "items": items,
        "pairs": pairs,
    }
    # 只有在拿到有效数据时才落盘，避免误清空
    if not items:
        print("[FAIL] 本轮未获得任何小区级数据，保留原文件。", file=sys.stderr)
        return 1
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), ), "utf-8")
    print(f"[DONE] items={len(items)} pairs={len(pairs)} -> {OUT_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
