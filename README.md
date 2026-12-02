# 上海学区速查

输入小区名或门牌地址，查这个地址对口的**小学和初中**。数据全部取自上海市各区教育局当年招生公示，每日由 GitHub Actions 自动抓取更新。

## 覆盖范围

| 区 | 数据 | 层级 |
|---|---|---|
| 浦东新区 | 公办小学 / 初中招生地段公示 | 小区级，含门牌 |
| 闵行区 | 公办小学 / 初中招生划片范围 | 小区级，含门牌 |
| 黄浦区 | 初中预备班对口入学方案 | 小学 → 对口初中 |
| 普陀区 | 小学升初中对口方案 | 小学 → 对口初中 |

徐汇、静安、长宁、杨浦、虹口等区以「学籍对口」或「电脑派位」为主，官方未公开小区级对应关系，因此不在本工具覆盖范围内——这不是数据缺失，而是官方口径本身没有这层映射。

## 两个查询模式

1. **小区查学校**：输入小区名（`联洋年华`）或门牌（`博兴路1185弄`），返回该地址对口的小学、初中，并列出匹配到的门牌号；每所学校后面带**梯队徽章**与**特色标签**。
2. **小学查对口初中**：输入小学名（`曹光彪小学`）正向查，输入初中名（`格致初级中学`）反向查，同时显示初中的梯队与特色。

## 学校等级与特色（profiles.json）

`data/profiles.json` 是**人工维护**的学校画像库，不由 Actions 生成，抓取脚本也不会覆盖它：

```json
{ "k": "建平中学西校", "tier": 2, "tags": ["建平教育集团","超大规模"],
  "basis": "700+ 约 25%（二档）＋ 市重率近四成（二档）＋ 2026 自招浦东第二（顶格），但 700+ 占比未破 30%",
  "metrics": [["参考人数","1200+ 人"],["700 分以上","300+ 人，占比约 25%"]],
  "note": "航母校，2026 强势回归" }
```

- `k`：学校名关键字，前端用「去括号后的校名包含 k」匹配，所以 `上海市建平中学西校（华城校区）` 能命中 `建平中学西校`；多条命中时取最长的 `k`。
- `tier`：1～4 对应一～四梯队，可省略（省略则不显示徽章）。
- `basis`：**为什么是这一档**，逐条列出所用指标及所处档位（顶格／二档／三档），这是给读者看的口径，必须与 `metrics` 数字对得上。
- `tags`：特色标签，只写能核实的内容（集团归属、艺术/科技/外语特色、办学特征）。
- `metrics`：键值对数组，初中给参考人数、700+ 人数/占比、最高分、市重点率、自招；小学不参加中考，改给校区、课程、升学去向、学位预警。
- `note`：一句话短评，可省略。

`meta` 里的 `tier_rule_junior` / `tier_rule_primary` 是页面折叠区展示的判定规则：初中按 700+、市重率、自招三项加权；小学没有中考，改看择校去向、学位热度、是否老牌或强集团本部。

**口径必须清楚**：梯队是家长社群与教育自媒体依据中考高分段、市重点率做的**民间汇总**，上海市教委与各区教育局从不发布义务教育阶段学校排名，因此不存在官方等级；特色标签取自学校官网、教育局公示与公开报道。新增学校时直接往 `schools` 数组里加一条即可，无需改代码。

## 项目结构

```
├─ index.html                  前端页面（纯静态，无依赖）
├─ data/schools.json           生成的数据（由 Actions 自动提交）
├─ data/profiles.json          学校梯队与特色画像（人工维护，不自动更新）
├─ scripts/fetch_data.py       抓取 + 解析脚本（仅用标准库）
├─ scripts/build_offline.py    打包单文件离线版（数据内嵌，双击即用）
└─ .github/workflows/
   ├─ update-data.yml          每日 09:00（北京时间）抓取并提交数据
   └─ pages.yml                 推送 main 时发布到 GitHub Pages
```

## 数据是怎么来的

`scripts/fetch_data.py` 的流程：

1. 访问各区教育专栏（`https://www.shanghai.gov.cn/{区}qywjy/`），解析出当年全部公告标题与链接；
2. 按「公办小学 + 地段」这类关键词匹配合适的公告，取**年份最新**的一条——所以每年 4 月新公告发布后，下一次运行会自动切换；
3. 用该区对应的解析器把表格转成统一的 `items` / `pairs` 结构；
4. 某区抓取失败时，**保留上一次的数据**，只在 `sources` 里标注错误，不会把整张表清空。

因此「每日更新」的实际含义是：官网有新公告时自动跟进；没有变化时不做任何提交（commit 记录不会刷屏）。

## 对外提供数据接口

部署到 GitHub Pages 后，这两个 URL 就是**只读 JSON 接口**，别的网站、小程序、脚本都可直接 `GET`：

```
https://<用户名>.github.io/shanghai-school-lookup/data/schools.json
https://<用户名>.github.io/shanghai-school-lookup/data/profiles.json
```

- GitHub Pages 默认返回 `Access-Control-Allow-Origin: *`，浏览器跨域 `fetch` 不会报 CORS；
- 数据随每日 Actions 自动更新，无需额外服务器；若需要 CDN 加速，可把 URL 换成 `https://cdn.jsdelivr.net/gh/<用户名>/shanghai-school-lookup@main/data/schools.json`（注意 CDN 有缓存延迟）。

`schools.json` 的结构：

```jsonc
{
  "generated_at": "2026-12-02T09:45:45+08:00",
  "sources": [ /* 各区公示来源与抓取状态 */ ],
  "items": [
    ["浦东新区", "潍坊新村街道", "联洋年华", "进才实验小学", 0, "博兴路1185弄", ""]
  ],
  "pairs": [
    ["黄浦区", "曹光彪小学", "格致初级中学"]
  ]
}
```

`items` 是位置数组：`[区, 街道, 小区, 学校, 层级, 门牌, 备注]`，层级 `0` = 小学、`1` = 初中；`pairs` 是 `[区, 小学, 初中]`。`profiles.json` 为 `{ meta, schools: [{ k, tier, tags, basis, metrics, note }] }`，按 `k` 做校名包含匹配。

调用示例：

```js
const base = 'https://<用户名>.github.io/shanghai-school-lookup/data';
const { items, pairs } = await fetch(`${base}/schools.json`).then(r => r.json());
const hit = items.filter(row => row[2].includes('联洋年华') || (row[5] || '').includes('联洋年华'));
```

**限制**：GitHub Pages 只有静态文件，不能原生提供 `?q=小区名` 这种服务端查询接口。页面上的 `index.html?q=联洋年华` 是浏览器下载完 JSON 后在前端过滤的结果；外部调用方也需要自行过滤。若确实要“传参数返回 JSON”的接口，可在 Cloudflare Workers（免费额度）里放一个几十行的脚本，从上面的 URL 拉取数据并复用同一套匹配逻辑，我可以继续帮你写。

## 首次发布（3 步）

1. 在 GitHub 新建一个 **Public** 仓库（建议名 `shanghai-school-lookup`），**不要**勾选自动创建 README、不要加 .gitignore。
2. 把本目录的文件推上去（zip 里不含 `.git`，先初始化再推）：

   ```bash
   cd shanghai-school-lookup
   git init -b main
   git add -A
   git commit -m "init: 上海学区速查"
   git remote add origin https://github.com/<你的用户名>/shanghai-school-lookup.git
   git push -u origin main
   ```

   **网页上传的坑**：拖拽文件夹时浏览器常会跳过 `.github` 这种隐藏目录，导致 Actions 完全不触发。若只能用网页，就在仓库页 `Add file → Create new file`，文件名直接填 `.github/workflows/update-data.yml`（GitHub 会自动建目录），再把本仓库同名文件的内容粘进去；`pages.yml` 同样处理。
3. **打开两个开关**（缺一个都会跑不通）：
   - `Settings → Actions → General → Workflow permissions` → 选 **Read and write permissions**（否则每日更新无法把新数据提交回仓库）
   - `Settings → Pages → Source` → 选 **GitHub Actions**（不是 Deploy from a branch）

发布后访问 `https://<你的用户名>.github.io/shanghai-school-lookup/`。

验证顺序：`Actions` → 手动 `Run workflow` 跑一次「每日更新学区数据」，日志里应出现 `[OK] pd_primary …`；再跑一次「部署到 GitHub Pages」，等 1–2 分钟打开站点，随便搜一个小区看是否有结果。

> 站点只部署 `index.html` + `data/`（workflow 里先拷到 `dist` 再上传），源码脚本不会被发布到页面上。

> 部署日志出现 `Get Pages site failed ... Not Found`：说明仓库还没启用 Pages。请到 `Settings → Pages → Source` 选 **GitHub Actions**（这一步 `GITHUB_TOKEN` 代替不了，必须手动设置）。若不想手动设置，可添加仓库 Secret `PAGES_ENABLE_TOKEN`（PAT，需 `repo` 或 `pages:write` 权限），工作流会用它在 `configure-pages` 中自动启用；未启用且无该 Secret 时，检查步骤会直接给出这条提示，而不是抛出 Octokit 异常。
> GitHub 的定时任务在整点附近可能延迟 10～60 分钟，属正常；海外 runner 抓国内政府网站偶发超时，日志显示 `[WARN] 沿用上次数据` 时数据不会被破坏，只是当天没更新，必要时把 `scripts/fetch_data.py` 里的 `retries` 调大。

> 若 Actions 抓取国内政府网站超时（海外 runner 偶发），日志会显示 `[WARN] 沿用上次数据`——此时数据不会被破坏，只是当天没更新。必要时可在 `scripts/fetch_data.py` 里把 `retries` 调大。

## 本地运行

```bash
python3 scripts/fetch_data.py     # 重新抓取，写入 data/schools.json
python3 -m http.server 8000       # 直接打开 index.html 会因 CORS 读不到本地 JSON
# 浏览器访问 http://localhost:8000
```

> 页面用 `fetch()` 读 `data/schools.json`，必须经 HTTP 访问；双击打开 html 会加载失败。

## 需要知道的限制

- **划片每年微调**，官方也可能临时调整；工具只做信息速查。
- 能否录取还取决于「人户一致顺位、入户年限、五年一户、学位是否被占用」，这些不在数据里。
- 抓取脚本假设各区表格结构稳定；若官网改版，对应数据源会标记 error 并沿用旧数据，需要更新解析器。

## 免责声明

本项目仅整理公开的政府公示信息，不构成入学建议或承诺。一切以区教育局当年公示与学校招生告示为准。
