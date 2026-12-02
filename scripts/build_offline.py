#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 fetch 版 index.html 打包成单文件离线版（数据内嵌，双击即用）。"""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
html = (ROOT / "index.html").read_text("utf-8")
schools = json.loads((ROOT / "data" / "schools.json").read_text("utf-8"))
profiles = json.loads((ROOT / "data" / "profiles.json").read_text("utf-8"))

start = html.index("Promise.all([")
end = html.index(".then(([d, p])=>")
inline = "Promise.resolve([window.__SCHOOLS_DATA__, window.__SCHOOLS_PROF__])\n  "
html = html[:start] + inline + html[end:]

inject = (
    "<script>\nwindow.__SCHOOLS_DATA__ = "
    + json.dumps(schools, ensure_ascii=False, separators=(",", ":"))
    + ";\nwindow.__SCHOOLS_PROF__ = "
    + json.dumps(profiles, ensure_ascii=False, separators=(",", ":"))
    + ";\n</script>\n<script>\nconst state"
)
html = html.replace("<script>\nconst state", inject, 1)

out = ROOT.parent / "上海学区速查-离线版.html"
out.write_text(html, "utf-8")
print(f"离线版已生成：{out}  {out.stat().st_size/1024:.0f} KB")
print(f"数据：{len(schools['items'])} 条记录 / {len(schools['pairs'])} 条对口 / {len(profiles['schools'])} 条画像")
