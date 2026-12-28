#!/usr/bin/env python3
"""SIM9 홈페이지 빌드 시점 최저가 스냅샷 생성 (항목 9).

Supabase에서 JP/TH/VN 최저가 + 12개국 최저가/플랜 수를 가져와
  - data/home_snapshot.json (원본 데이터)
  - content/_index.md 의 <!-- SNAPSHOT:PLANS/DESTS --> 마커 사이 정적 HTML
을 갱신한다. JS가 로드되면 화면을 새로고침하므로 스냅샷은 초기 표시/JS-off/SEO용이다.
가격은 원 단위 반올림(홈페이지·/compare/와 동일 방식)으로 계산한다.

실행: python3 scripts/fetch_home_snapshot.py
환경변수: SUPABASE_ANON_KEY (없으면 코드에 포함된 공개 anon 키 사용 — 이미 사이트 JS에 공개돼 있음)
"""
import html
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

SUPABASE_URL = "https://vxthhdcyttrzbqwequhn.supabase.co"
SUPABASE_ANON_KEY = os.environ.get(
    "SUPABASE_ANON_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InZ4dGhoZGN5dHRyemJxd2VxdWhuIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzUyOTQzODQsImV4cCI6MjA5MDg3MDM4NH0.iVl8Nvsth9vniP2ue6hqWzlOnsade8_qxGrOmizJbHY",
)
FX_API_URL = "https://api.exchangerate-api.com/v4/latest/USD"

COUNTRIES = [
    ("JP", "일본", "Japan"), ("KR", "한국", "Korea"), ("TH", "태국", "Thailand"),
    ("VN", "베트남", "Vietnam"), ("US", "미국", "United States"),
    ("CA", "캐나다", "Canada"), ("AU", "호주", "Australia"),
    ("GB", "영국", "United Kingdom"), ("SG", "싱가포르", "Singapore"),
    ("CN", "중국", "China"), ("MY", "말레이시아", "Malaysia"),
    ("ID", "인도네시아", "Indonesia"),
]
PROVIDERS = {"airalo": "Airalo", "esimgo": "eSIM Go", "esimaccess": "eSIM Access"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_json(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8")), r.headers.get("content-range")


def parse_count(content_range):
    if not content_range:
        return None
    m = re.search(r"/(\d+)", content_range)
    return int(m.group(1)) if m else None


def fmt_data(plan):
    if plan.get("is_unlimited"):
        return "무제한"
    gb = plan.get("data_gb")
    if gb is None:
        return "데이터"
    if gb >= 1:
        v = round(gb, 2)
        return (str(int(v)) if v == int(v) else str(v)) + "GB"
    if gb >= 0.95:
        return "1GB"
    per_gb = 1000 if plan.get("provider") == "esimgo" else 1024
    return str(int(round(gb * per_gb / 10) * 10)) + "MB"


def fmt_krw(usd, rate):
    return "₩" + format(round(usd * rate), ",d")


def fmt_gb(plan):
    if plan.get("is_unlimited"):
        return "무제한"
    gb = plan.get("data_gb")
    if gb is None:
        return "데이터"
    return (str(int(gb)) if float(gb) == int(gb) else str(gb)) + "GB"


def fmt_usd(usd):
    return "$" + f"{usd:.2f}"

def fmt_per_gb(plan):
    if plan.get("is_unlimited"):
        return "무제한"
    gb = plan.get("data_gb")
    if not gb:
        return "-"
    return fmt_usd(plan["price_usd"] / gb) + "/GB"


DEST_PHOTOS = {"JP": "/images/sim9_06.png", "TH": "/images/sim9_08.png",
               "VN": "/images/sim9_03.png", "ID": "/images/sim9_01.png"}


def dest_size(code):
    if code == "JP":
        return "s9-dest--feature"
    if code in ("TH", "VN"):
        return "s9-dest--medium"
    return "s9-dest--small"



def main():
    headers = {
        "apikey": SUPABASE_ANON_KEY,
        "Authorization": "Bearer " + SUPABASE_ANON_KEY,
        "Prefer": "count=exact",
    }
    fx, _ = get_json(FX_API_URL)
    rate = float(fx["rates"]["KRW"])
    fx_date = fx["date"]

    total, cr = get_json(
        SUPABASE_URL + "/rest/v1/esim_plans?select=plan_id&limit=1", headers)
    total_count = parse_count(cr)

    dests = []
    by_code = {}
    for code, ko, en in COUNTRIES:
        rows, cr = get_json(
            SUPABASE_URL
            + "/rest/v1/esim_plans?country_code=eq." + code
            + "&order=price_usd.asc&limit=1&select=provider,plan_name,data_gb,is_unlimited,validity_days,price_usd",
            headers,
        )
        plan = rows[0] if rows else None
        d = {"code": code, "ko": ko, "en": en,
             "count": parse_count(cr), "plan": plan}
        dests.append(d)
        by_code[code] = d


    # 국가 페이지 41개국 중 홈 12개국에 없는 30개국의 드롭다운 수 갱신용 조회
    for code in ("TW","HK","MO","PH","KH","LA","MN","IN","NP","LK","MV","MX","DE","FR","IT","ES","PT","NL","CH","AT","CZ","HU","HR","GR","TR","NZ","GU","AE","QA","EG"):
        _rows, cr = get_json(
            SUPABASE_URL + "/rest/v1/esim_plans?country_code=eq." + code
            + "&limit=1&select=plan_id", headers)
        by_code[code] = {"code": code, "count": parse_count(cr)}

    popular = []
    for code in ("JP", "TH", "VN"):
        d = by_code[code]
        if d["plan"]:
            popular.append({"country": d, "plan": d["plan"]})

    snapshot = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fx_rate": rate,
        "fx_date": fx_date,
        "total_count": total_count,
        "popular": [
            {"country_code": x["country"]["code"], "country_ko": x["country"]["ko"],
             "provider": x["plan"]["provider"], "plan_name": x["plan"].get("plan_name"),
             "data_gb": x["plan"].get("data_gb"), "is_unlimited": x["plan"].get("is_unlimited"),
             "validity_days": x["plan"].get("validity_days"), "price_usd": x["plan"]["price_usd"]}
            for x in popular
        ],
        "destinations": [
            {"country_code": d["code"], "country_ko": d["ko"], "country_en": d["en"],
             "count": d["count"],
             "lowest_price_usd": d["plan"]["price_usd"] if d["plan"] else None}
            for d in dests
        ],
    }
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "home_snapshot.json"), "w") as f:
        json.dump(snapshot, f, ensure_ascii=False, indent=2)

    # --- 정적 HTML 렌더링 (프리미엄 행 + 벤토) ---
    plans_html = []
    for x in popular:
        c, plan = x["country"], x["plan"]
        days = f'{plan["validity_days"]}일' if plan.get("validity_days") else "-"
        plans_html.append(
            f'<a class="s9-plan" href="/compare/?country={c["code"]}">'
            '<span class="s9-plan-main"><span class="s9-plan-badge">최저가</span>'
            f'<span class="s9-plan-provider">{html.escape(PROVIDERS.get(plan["provider"], plan["provider"]))}</span>'
            f'<span class="s9-plan-name">{html.escape(plan.get("plan_name") or fmt_data(plan))}</span>'
            f'<span class="s9-plan-country">{html.escape(c["ko"])} · {c["code"]}</span></span>'
            '<span class="s9-plan-specs">'
            f'<span class="s9-plan-spec"><b>{html.escape(fmt_data(plan))}</b><i>데이터</i></span>'
            f'<span class="s9-plan-spec"><b>{html.escape(days)}</b><i>유효기간</i></span>'
            f'<span class="s9-plan-spec"><b>{html.escape(fmt_per_gb(plan))}</b><i>GB당 가격</i></span>'
            '</span>'
            f'<span class="s9-plan-pricebox"><span class="s9-plan-price">{fmt_krw(plan["price_usd"], rate)}</span>'
            f'<span class="s9-plan-price-usd">{fmt_usd(plan["price_usd"])}</span></span>'
            '<span class="s9-plan-cta">비교하기 →</span></a>'
        )
    dests_html = []
    for d in dests:
        photo = DEST_PHOTOS.get(d["code"])
        inner = ""
        if photo:
            inner += (f'<span class="s9-dest-photo"><img src="{photo}" alt="{html.escape(d["ko"])} 여행" loading="lazy"></span>')
        inner += (f'<span class="s9-dest-body"><span class="s9-dest-code">{d["code"]}</span>'
                  f'<span class="s9-dest-name">{html.escape(d["ko"])}</span>'
                  f'<span class="s9-dest-en">{html.escape(d["en"])}</span>')
        if d["plan"]:
            inner += f'<span class="s9-dest-price">최저가 {fmt_krw(d["plan"]["price_usd"], rate)}</span>'
            if d["count"] is not None:
                inner += f'<span class="s9-dest-count">{d["count"]:,}개 플랜</span>'
        inner += '<span class="s9-dest-go">요금제 보기 →</span></span>'
        dests_html.append(
            f'<a class="s9-dest {dest_size(d["code"])}" href="/compare/?country={d["code"]}">{inner}</a>')
    dests_html.append(
        '<a class="s9-dest s9-dest--small s9-dest--viewall" href="/compare/">'
        '<span class="s9-dest-body"><span class="s9-dest-code">ALL</span>'
        '<span class="s9-dest-name">모든 목적지 보기</span>'
        f'<span class="s9-dest-en">42개국 · {(total_count//100*100):,}개 이상 플랜</span>'
        '<span class="s9-dest-go">가격비교로 이동 →</span></span></a>')

    idx_path = os.path.join(ROOT, "content", "_index.md")
    md = open(idx_path).read()
    md2, n1 = re.subn(r"(<!-- SNAPSHOT:PLANS:START -->).*?(<!-- SNAPSHOT:PLANS:END -->)",
                      lambda m: m.group(1) + "\n      " + "\n      ".join(plans_html) + "\n      " + m.group(2),
                      md, count=1, flags=re.S)
    assert n1 == 1, "PLANS 마커를 찾지 못함"
    md2, n2 = re.subn(r"(<!-- SNAPSHOT:DESTS:START -->).*?(<!-- SNAPSHOT:DESTS:END -->)",
                      lambda m: m.group(1) + "".join(dests_html) + m.group(2),
                      md2, count=1, flags=re.S)
    assert n2 == 1, "DESTS 마커를 찾지 못함"

    # --- 히어로 플로팅 카드 가격도 스냅샷 값으로 갱신 ---
    # s9-hero-price / s9-hero-plan-price는 SNAPSHOT 마커 밖에 있어 그동안 갱신이 안 됐다.
    # JS가 뜨면 실시간 값으로 덮지만, 초기 표시·JS-off·SEO용으로 스냅샷 값과 일치시켜야 한다.
    jp = next((x for x in popular if x["country"]["code"] == "JP"), None)
    if jp is not None:
        jp_krw = fmt_krw(jp["plan"]["price_usd"], rate)
        md2, n3 = re.subn(r'(<strong id="s9-hero-price">)₩[\d,]+(</strong>)',
                          lambda m: m.group(1) + jp_krw + m.group(2), md2, count=1)
        assert n3 == 1, "s9-hero-price를 찾지 못함"
        md2, n4 = re.subn(r'(<strong id="s9-hero-plan-price">)₩[\d,]+(</strong>)',
                          lambda m: m.group(1) + jp_krw + m.group(2), md2, count=1)
        assert n4 == 1, "s9-hero-plan-price를 찾지 못함"
        jp_count = next((d["count"] for d in dests if d["code"] == "JP"), None)
        if jp_count is not None:
            md2, n5 = re.subn(r'(<span id="s9-hero-count">)[\d,]+개 플랜(</span>)',
                              lambda m: m.group(1) + f"{jp_count:,}개 플랜" + m.group(2), md2, count=1)
            assert n5 == 1, "s9-hero-count를 찾지 못함"

    open(idx_path, "w").write(md2)

    # --- 총 플랜 수 표기 자동 반영 (실제 총수 100 단위 내림, 2026-12-19 사용자 결정) ---
    label = f"{(total_count // 100 * 100):,}"
    for rel in ["content/_index.md", "static/compare/index.html",
                "layouts/partials/head.html", "config/_default/languages.ko.toml"]:
        fp = os.path.join(ROOT, rel)
        txt = open(fp).read()
        txt = re.sub(r"[\d,]+개 이상", label + "개 이상", txt)
        txt = re.sub(r"[\d,]+개\+", label + "개+", txt)
        open(fp, "w").write(txt)

    # --- /compare/ 정적 표 재생성 (일본 최저가 10개 + 다른 목적지 최저가, 2026-12-22 추가) ---
    # 이 섹션이 2026-12-19 값으로 고정돼 홈 최저가와 어긋났던 문제의 재발 방지.
    jp_rows, _ = get_json(
        SUPABASE_URL
        + "/rest/v1/esim_plans?country_code=eq.JP"
        + "&order=price_usd.asc&limit=10&select=provider,plan_name,data_gb,is_unlimited,validity_days,price_usd",
        headers,
    )
    assert len(jp_rows) == 10, "일본 최저가 10개 조회 실패"
    kst_today = (datetime.now(timezone.utc) + timedelta(hours=9)).strftime("%Y-%m-%d")
    rows_html = []
    for plan in jp_rows:
        days = f'{plan["validity_days"]}일' if plan.get("validity_days") else "-"
        rows_html.append(
            "<tr><td>" + html.escape(PROVIDERS.get(plan["provider"], plan["provider"])) + "</td>"
            "<td>" + html.escape(plan.get("plan_name") or fmt_gb(plan)) + "</td>"
            "<td>" + html.escape(fmt_gb(plan)) + "</td>"
            "<td>" + html.escape(days) + "</td>"
            "<td>" + fmt_krw(plan["price_usd"], rate) + "</td></tr>"
        )
    dest_items = []
    for code in ("US", "TH", "VN", "SG", "CN", "AU", "CA", "GB", "ID", "MY", "KR"):
        d = by_code[code]
        plan = d["plan"]
        assert plan, code + " 최저가 플랜 없음"
        days = f'{plan["validity_days"]}일' if plan.get("validity_days") else "-"
        dest_items.append(
            f'<li><a href="/countries/{code.lower()}.html">{html.escape(d["ko"])} eSIM</a> '
            f'최저 {fmt_krw(plan["price_usd"], rate)} '
            f'({html.escape(PROVIDERS.get(plan["provider"], plan["provider"]))}, '
            f'{html.escape(fmt_gb(plan))}, {html.escape(days)})</li>'
        )
    static_section = (
        '  <section class="card" aria-labelledby="staticTopTitle" style="padding:20px;margin-top:16px">\n'
        '    <h2 id="staticTopTitle">일본 eSIM 요금제 최저가 10개</h2>\n'
        f'    <p>{kst_today} 확인 · 환율 1달러 = {rate:,.2f}원 환산 참고 금액입니다. '
        '위 필터에서 목적지·기간·데이터 조건으로 전체 요금제를 비교할 수 있습니다.</p>\n'
        '    <div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:14px">\n'
        '      <thead><tr><th style="text-align:left;padding:8px">제공업체</th>'
        '<th style="text-align:left;padding:8px">요금제</th>'
        '<th style="text-align:left;padding:8px">데이터</th>'
        '<th style="text-align:left;padding:8px">기간</th>'
        '<th style="text-align:left;padding:8px">가격</th></tr></thead>\n'
        '      <tbody>' + "\n".join(rows_html) + '\n</tbody>\n'
        '    </table></div>\n'
        '    <h3>다른 목적지 최저가</h3>\n'
        '    <ul>' + "\n".join(dest_items) + '\n</ul>\n'
        '  </section>'
    )
    cmp_path = os.path.join(ROOT, "static", "compare", "index.html")
    cmp_txt = open(cmp_path).read()
    cmp_txt2, n6 = re.subn(
        r"(<!-- STATIC:COMPARE:START -->).*?(<!-- STATIC:COMPARE:END -->)",
        lambda m: m.group(1) + "\n" + static_section + "\n  " + m.group(2),
        cmp_txt, count=1, flags=re.S)
    assert n6 == 1, "STATIC:COMPARE 마커를 찾지 못함"

    # --- /compare/ 목적지 드롭다운 국가별 플랜 수 갱신 (2026-12-25 추가) ---
    # COUNTRIES count가 2026-12-04 실측값으로 고정돼 홈·국가 페이지(일본 113개)와
    # 어긋나던 문제의 재발 방지. 드롭다운에 "(80개)"처럼 그대로 보인다.
    def _count_repl(m):
        d = by_code.get(m.group(2))
        assert d is not None and d["count"] is not None, m.group(2) + " 플랜 수 없음"
        return m.group(1) + str(d["count"]) + m.group(3)
    cmp_txt2, n7 = re.subn(
        r"(\{ code: '([A-Z]{2})', name: '[^']+', count: )\d+( \})",
        _count_repl, cmp_txt2)
    assert n7 == 42, f"COUNTRIES count 갱신 {n7}건 (42건이어야 함)"
    open(cmp_path, "w").write(cmp_txt2)

    print(f"스냅샷 생성 완료: 환율 {rate} ({fx_date}), 총 {total_count}개 플랜, "
          f"인기 {len(plans_html)}개, 목적지 {len(dests_html)}개")


if __name__ == "__main__":
    main()
