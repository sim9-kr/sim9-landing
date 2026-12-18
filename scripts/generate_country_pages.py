#!/usr/bin/env python3
"""SIM9 국가별 SEO 페이지(41개국 + 목록 + 사이트맵) 재생성.

2026-12-16에 만든 국가별 페이지는 가격이 그날 스냅샷으로 고정돼 있어,
매일 스냅샷 갱신과 함께 이 스크립트로 다시 만들지 않으면 검색 유입 페이지의
가격·기준일이 낡는다. Supabase esim_plans에서 나라별 최저가 8개와
요금제 수·제공업체 수를 가져와 기존 페이지와 같은 구조로 다시 쓴다.

실행: python3 scripts/generate_country_pages.py [출력디렉터리]
  기본 출력은 static/ (static/countries/*.html, static/countries.html,
  static/sitemap.xml). 공개 anon 키만 사용한다(fetch_home_snapshot와 동일).
"""
import html
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_home_snapshot import (  # noqa: E402
    FX_API_URL, PROVIDERS, SUPABASE_ANON_KEY, SUPABASE_URL,
    fmt_data, get_json, parse_count,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KST = timezone(timedelta(hours=9))

# (코드, 한국어 이름) — 2026-12-16 배포된 41개국, 목록 순서 유지
COUNTRIES = [
    ("JP", "일본"), ("TH", "태국"), ("VN", "베트남"), ("CN", "중국"),
    ("TW", "대만"), ("HK", "홍콩"), ("MO", "마카오"), ("SG", "싱가포르"),
    ("MY", "말레이시아"), ("ID", "인도네시아"), ("PH", "필리핀"),
    ("KH", "캄보디아"), ("LA", "라오스"), ("MN", "몽골"), ("IN", "인도"),
    ("NP", "네팔"), ("LK", "스리랑카"), ("MV", "몰디브"), ("US", "미국"),
    ("CA", "캐나다"), ("MX", "멕시코"), ("GB", "영국"), ("FR", "프랑스"),
    ("DE", "독일"), ("IT", "이탈리아"), ("ES", "스페인"), ("PT", "포르투갈"),
    ("NL", "네덜란드"), ("CH", "스위스"), ("AT", "오스트리아"),
    ("CZ", "체코"), ("HU", "헝가리"), ("HR", "크로아티아"), ("GR", "그리스"),
    ("TR", "튀르키예"), ("AU", "호주"), ("NZ", "뉴질랜드"), ("GU", "괌"),
    ("AE", "아랍에미리트"), ("QA", "카타르"), ("EG", "이집트"),
]

CSS = """*{box-sizing:border-box}body{margin:0;background:#FFFFFF;color:#111111;font-family:Pretendard,-apple-system,'Malgun Gothic',sans-serif;line-height:1.6}
.wrap{max-width:880px;margin:0 auto;padding:24px 20px 56px}
header{border-bottom:2px solid #111111;padding:16px 0;margin-bottom:28px}
.logo{font-weight:800;font-size:20px;color:#111111;text-decoration:none}
.logo span{color:#a9341f}
h1{font-size:30px;margin:0 0 8px}
.lead{color:#444;margin:0 0 24px}
.summary{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:28px}
.card{border:1px solid #e5e0dc;border-radius:12px;padding:14px 18px;min-width:140px}
.card .k{font-size:13px;color:#777}.card .v{font-size:20px;font-weight:700}
.card .v em{color:#a9341f;font-style:normal}
.tablewrap{overflow-x:auto;border:1px solid #e5e0dc;border-radius:12px}
table{border-collapse:collapse;width:100%;min-width:520px;font-size:15px}
th,td{padding:11px 14px;text-align:left;border-bottom:1px solid #f0ebe8;white-space:nowrap}
th{background:#faf7f5;font-size:13px;color:#666}
tr:last-child td{border-bottom:none}
.price{font-weight:700}.price small{color:#888;font-weight:400}
.cta{display:inline-block;margin:24px 0;background:#a9341f;color:#fff;text-decoration:none;font-weight:700;padding:13px 22px;border-radius:10px}
h2{font-size:19px;margin:32px 0 12px}
.countries{display:flex;flex-wrap:wrap;gap:8px}
.countries a{border:1px solid #e5e0dc;border-radius:999px;padding:6px 14px;color:#111;text-decoration:none;font-size:14px}
.countries a:hover{border-color:#a9341f;color:#a9341f}
.note{color:#888;font-size:13px;margin-top:28px}
footer{margin-top:40px;padding-top:16px;border-top:1px solid #e5e0dc;color:#888;font-size:13px}
footer a{color:#a9341f;text-decoration:none}"""


def krw(usd, rate):
    return format(round(usd * rate), ",d") + "원"


def usd_label(usd):
    return "$" + ("%g" % usd)


def head(title, desc, canonical, extra=""):
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canonical}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<meta property="og:site_name" content="SIM9">
<meta property="og:locale" content="ko_KR">
<meta property="og:image" content="https://sim9.kr/images/og-1200x630.png">
<link rel="icon" href="/favicon-32.png">
{extra}<style>
{CSS}
</style>
</head>
<body>
<div class="wrap">
<header><a class="logo" href="https://sim9.kr/">S9 <span>SIM9</span></a></header>
"""


def country_page(code, ko, data, rate, fx_date, today):
    plans, count, providers = data["plans"], data["count"], data["providers"]
    lowest = plans[0]["price_usd"]
    desc = (f"{ko} eSIM 요금제 {count}개를 비교하세요. "
            f"최저가 {krw(lowest, rate)}({usd_label(lowest)})부터, {fx_date} 환율 기준입니다.")
    items = []
    for i, p in enumerate(plans, 1):
        provider = PROVIDERS.get(p["provider"], p["provider"])
        items.append({"@type": "ListItem", "position": i, "item": {
            "@type": "Product",
            "name": f"{ko} eSIM {fmt_data(p)} {p['validity_days']}일",
            "description": (f"{provider} 제공 {ko} eSIM 요금제, "
                            f"데이터 {fmt_data(p)}, 사용 기간 {p['validity_days']}일"),
            "image": "https://sim9.kr/images/og-1200x630.png",
            "brand": {"@type": "Brand", "name": provider},
            "offers": {"@type": "Offer", "price": p["price_usd"],
                       "priceCurrency": "USD",
                       "availability": "https://schema.org/InStock",
                       "url": f"https://sim9.kr/compare/?country={code}"}}})
    ld = ('<script type="application/ld+json">'
          + json.dumps({"@context": "https://schema.org", "@type": "ItemList",
                        "name": f"{ko} eSIM 요금제", "numberOfItems": count,
                        "itemListElement": items}, ensure_ascii=False)
          + "</script>\n")
    rows = "".join(
        f"<tr><td>{html.escape(PROVIDERS.get(p['provider'], p['provider']))}</td>"
        f"<td>{html.escape(fmt_data(p))}</td><td>{p['validity_days']}일</td>"
        f"<td class=\"price\">{krw(p['price_usd'], rate)} "
        f"<small>({usd_label(p['price_usd'])})</small></td></tr>"
        for p in plans)
    others = "".join(
        f'<a href="{c.lower()}.html">{html.escape(name)}</a>'
        for c, name in COUNTRIES if c != code)
    return head(f"{ko} eSIM 가격비교 | SIM9", desc,
                f"https://sim9.kr/countries/{code.lower()}.html", ld) + f"""<h1>{ko} eSIM</h1>
<p class="lead">{ko} 여행용 eSIM 요금제를 가격순으로 비교해 보세요. 데이터 용량과 사용 기간이 다른 요금제가 함께 있으니, 일정에 맞는 조건으로 골라 보세요.</p>
<div class="summary">
<div class="card"><div class="k">비교 요금제</div><div class="v">{count}개</div></div>
<div class="card"><div class="k">최저가</div><div class="v"><em>{krw(lowest, rate)}</em></div></div>
<div class="card"><div class="k">제공업체</div><div class="v">{providers}곳</div></div>
</div>
<h2>가격이 낮은 요금제</h2>
<div class="tablewrap"><table>
<thead><tr><th>제공업체</th><th>데이터</th><th>기간</th><th>가격</th></tr></thead>
<tbody>{rows}</tbody>
</table></div>
<a class="cta" href="https://sim9.kr/compare/?country={code}">{ko} 요금제 전체 비교하기</a>
<h2>다른 나라 eSIM</h2>
<div class="countries">{others}</div>
<p class="note">가격은 {today} 기준이며 변동될 수 있습니다. 원화 가격은 {fx_date} 환율(1달러 {rate:,.2f}원)로 환산한 참고 가격입니다.</p>
<footer><a href="https://sim9.kr/">SIM9 홈</a> · <a href="https://sim9.kr/countries.html">나라별 eSIM</a> · <a href="https://sim9.kr/compare/">전체 가격비교</a></footer>
</div>
</body>
</html>
"""


def index_page(all_data, rate, fx_date, today):
    links = "".join(
        f'<a href="countries/{code.lower()}.html">{html.escape(ko)} · '
        f'{all_data[code]["count"]}개 · '
        f'{krw(all_data[code]["plans"][0]["price_usd"], rate)}부터</a>'
        for code, ko in COUNTRIES)
    desc = ("일본, 태국, 베트남, 미국 등 41개 나라의 eSIM 요금제를 나라별로 "
            "비교하세요. 최저가와 요금제 수를 한눈에 확인하실 수 있습니다.")
    return head("나라별 eSIM 가격비교 | SIM9", desc,
                "https://sim9.kr/countries.html") + f"""<h1>나라별 eSIM</h1>
<p class="lead">여행하실 나라를 골라 eSIM 요금제 최저가와 개수를 확인해 보세요.</p>
<div class="countries">{links}</div>
<p class="note">가격은 {today} 기준이며 변동될 수 있습니다. 원화 가격은 {fx_date} 환율로 환산한 참고 가격입니다.</p>
<footer><a href="https://sim9.kr/">SIM9 홈</a> · <a href="https://sim9.kr/compare/">전체 가격비교</a></footer>
</div>
</body>
</html>
"""


def sitemap(out_dir, today):
    # 글 페이지는 매일 바뀌지 않으므로 기존 lastmod를 유지한다
    posts_mod = "2026-12-16"
    old = os.path.join(out_dir, "sitemap.xml")
    if os.path.exists(old):
        m = re.search(r"sim9\.kr/posts/</loc><lastmod>([\d-]+)</lastmod>",
                      open(old).read())
        if m:
            posts_mod = m.group(1)
    urls = [("https://sim9.kr/", today),
            ("https://sim9.kr/compare/", today),
            ("https://sim9.kr/posts/", posts_mod),
            ("https://sim9.kr/posts/guide/", posts_mod),
            ("https://sim9.kr/countries.html", today)]
    urls += [(f"https://sim9.kr/countries/{c.lower()}.html", today)
             for c, _ in COUNTRIES]
    body = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d in urls)
    return ('<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + body + "\n</urlset>\n")


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "static")
    headers = {"apikey": SUPABASE_ANON_KEY,
               "Authorization": "Bearer " + SUPABASE_ANON_KEY,
               "Prefer": "count=exact"}
    fx, _ = get_json(FX_API_URL)
    rate, fx_date = float(fx["rates"]["KRW"]), fx["date"]
    today = datetime.now(KST).strftime("%Y-%m-%d")

    all_data = {}
    for code, ko in COUNTRIES:
        plans, cr = get_json(
            SUPABASE_URL + "/rest/v1/esim_plans?country_code=eq." + code
            + "&order=price_usd.asc&limit=8"
            + "&select=provider,data_gb,is_unlimited,validity_days,price_usd",
            headers)
        prov_rows, _ = get_json(
            SUPABASE_URL + "/rest/v1/esim_plans?country_code=eq." + code
            + "&limit=1000&select=provider", headers)
        if not plans:
            raise SystemExit(f"{code} 요금제가 없어 중단합니다 (기존 페이지 유지)")
        all_data[code] = {
            "plans": plans, "count": parse_count(cr),
            "providers": len({r["provider"] for r in prov_rows})}

    os.makedirs(os.path.join(out_dir, "countries"), exist_ok=True)
    for code, ko in COUNTRIES:
        path = os.path.join(out_dir, "countries", code.lower() + ".html")
        with open(path, "w") as f:
            f.write(country_page(code, ko, all_data[code], rate, fx_date, today))
    with open(os.path.join(out_dir, "countries.html"), "w") as f:
        f.write(index_page(all_data, rate, fx_date, today))
    with open(os.path.join(out_dir, "sitemap.xml"), "w") as f:
        f.write(sitemap(out_dir, today))
    jp = all_data["JP"]
    print(f"국가별 페이지 재생성 완료: {len(COUNTRIES)}개국 + 목록 + 사이트맵, "
          f"기준일 {today}, 환율 {rate} ({fx_date}), "
          f"일본 {jp['count']}개 최저가 {krw(jp['plans'][0]['price_usd'], rate)}")


if __name__ == "__main__":
    main()
