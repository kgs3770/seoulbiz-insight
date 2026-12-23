"""자동 생성 Markdown 보고서 2종.

  - reports/seoul_industry_growth_report.md  (업종별 성장·쇠퇴 분석 보고서)
  - reports/seoul_policy_proposal.md         (지역별 기업지원 정책 제안서)

모든 수치는 analytics 모듈이 서울시 사업체조사 실측 CSV에서 계산한 값이다.
"""
from __future__ import annotations

from pathlib import Path

from django.conf import settings

from . import analytics as A
from . import data as D

REPORT_FILES = {
    "growth": "seoul_industry_growth_report.md",
    "policy": "seoul_policy_proposal.md",
}
REPORT_TITLES = {
    "growth": "서울시 업종별 성장·쇠퇴 분석 보고서",
    "policy": "서울시 지역별 기업지원 정책 제안서",
}


def _n(v, nd=0) -> str:
    if v is None:
        return "—"
    if nd == 0:
        return f"{v:,.0f}"
    return f"{v:,.{nd}f}"


def _p(v, nd=1) -> str:
    if v is None:
        return "—"
    return f"{v:+.{nd}f}%"


def _p0(v, nd=1) -> str:
    if v is None:
        return "—"
    return f"{v:.{nd}f}%"


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "/") for c in r) + " |")
    return "\n".join(out)


# 분류 개편(제11차) 영향 업종 — 2024년 증감률 해석 시 주의
CLASSIFICATION_MOVED = {
    "J": "우편업이 J(정보통신업) → H(운수·창고업)으로 이동",
    "H": "우편업이 J(정보통신업) → H(운수·창고업)으로 이동",
    "K": "사회보장보험 등 정부 사회보장제도가 K(금융·보험업) → O(공공행정)으로 이동",
    "O": "사회보장보험 등 정부 사회보장제도가 K(금융·보험업) → O(공공행정)으로 이동",
}


def build_growth_report(year: int = D.LATEST_YEAR) -> str:
    year = A._norm_year(year)
    ig = A.industry_growth(year)
    meta = D.load_metadata()
    prev = ig["prev_year"]
    tot = ig["seoul_total"]
    lines: list[str] = []

    lines.append(f"# {REPORT_TITLES['growth']}")
    lines.append("")
    lines.append(f"> **데이터 기준일**: {meta['snapshot_date']} ({meta['snapshot_label']}) · "
                 f"**출처**: {meta['primary_source']['name']} (서울특별시 데이터전략과) · "
                 f"**분석 기준연도**: {year}년" + (f" (전년 {prev}년 대비)" if prev else ""))
    lines.append(">")
    lines.append("> 본 보고서는 서울시 사업체조사 보고서의 '산업대분류 및 서울특별시 구별 현황' 표(19개 산업대분류 × 25개 자치구)를 "
                 "파싱한 실측값으로 자동 생성되었습니다. 상권 매출·폐업률 등 API 키가 필요한 보완 지표는 사용하지 않았습니다.")
    lines.append("")

    # 1. 요약
    lines.append("## 1. 핵심 요약")
    lines.append("")
    if tot["est_growth"] is not None:
        lines.append(f"- {year}년 서울시 전체 사업체는 **{_n(tot['establishments'])}개**, 종사자는 **{_n(tot['workers'])}명**으로 "
                     f"전년({prev}년) 대비 사업체 **{_p(tot['est_growth'])}**, 종사자 **{_p(tot['wrk_growth'])}** 변동했다.")
    else:
        lines.append(f"- {year}년 서울시 전체 사업체는 **{_n(tot['establishments'])}개**, 종사자는 **{_n(tot['workers'])}명**이다.")
    lines.append(f"- 19개 산업대분류 중 사업체·종사자가 **동반 증가한 업종은 {ig['quadrants']['동반성장']['count']}개**, "
                 f"동반 감소(위기주의) 업종은 {ig['quadrants']['위기주의']['count']}개, "
                 f"규모화 {ig['quadrants']['규모화']['count']}개, 과밀경쟁 {ig['quadrants']['과밀경쟁']['count']}개다.")
    if ig["top_growth"]:
        g = ig["top_growth"]
        lines.append("- 사업체 수 증가율 상위 업종: " + ", ".join(
            f"**{r['short']}**({_p(r['est_growth'])}, 종사자 {_p(r['wrk_growth'])})" for r in g[:5]) + ".")
    if ig["top_decline"]:
        d = ig["top_decline"]
        lines.append("- 사업체 수 감소율이 큰 업종: " + ", ".join(
            f"{r['short']}({_p(r['est_growth'])}, 종사자 {_p(r['wrk_growth'])})" for r in d[:5]) + ".")
    lines.append("- ⚠️ **해석 원칙**: 사업체 수 감소만으로 해당 업종이 위기라고 단정하지 않는다. 종사자 증감률·특화도(LQ)·고용 규모·변동성을 "
                 "함께 확인한 **복합 지원 필요 지수**(정책 제안서)로 판단해야 한다.")
    if year == 2024:
        lines.append("- ⚠️ **분류 개편 주의**: 2024년 기준부터 제11차 한국표준산업분류가 적용되어 우편업(J→H), 사회보장보험(K→O) 등 일부 "
                     "업종이 대분류 경계를 이동했다. J·H·K·O의 2024년 증감률은 분류 개편 효과를 포함하므로 2023년(제10차 일관 비교) "
                     "증감률과 함께 해석해야 한다.")
    lines.append("")

    # 2. 데이터·방법론
    lines.append("## 2. 데이터와 방법론")
    lines.append("")
    lines.append(f"- **1차 자료**: {meta['primary_source']['name']}, {meta['primary_source']['publisher']} "
                 f"(통계법 제15조·제17조·제18조, 승인번호 제201005호).")
    lines.append(f"- **대상 표**: {meta['primary_source']['table']}")
    lines.append("- **사용 연도**: 2021~2024년 기준(조사기준시점 매년 12월 31일). 2024년은 제11차, 2021~2023년은 제10차 한국표준산업분류.")
    lines.append("- **증감률** = (당해연도 − 전년도) ÷ 전년도 × 100")
    lines.append("- **3년 연평균성장률(CAGR)** = (2024년 ÷ 2021년)^(1/3) − 1")
    lines.append("- **4분면 분류**: X축 사업체 증감률, Y축 종사자 증감률의 부호로 구분")
    lines.append("  - 동반성장(+, +): 사업체·종사자 모두 증가 — 확장 국면")
    lines.append("  - 규모화(−, +): 사업체 감소·종사자 증가 — 구조조정·생산성 개선 신호")
    lines.append("  - 과밀경쟁(+, −): 사업체 증가·종사자 감소 — 신규 진입은 많으나 고용 창출 약함")
    lines.append("  - 위기주의(−, −): 사업체·종사자 모두 감소 — 다중 지표 추가 확인 필요")
    lines.append("- **비공개 셀(×)**: 사업체 2개 이하 셀은 비밀보호로 비공개이며, 합계 계산 시 0으로 처리.")
    lines.append("")

    # 3. 서울시 전체 추이
    lines.append("## 3. 서울시 전체 추이 (2021~2024)")
    lines.append("")
    s_rows = []
    for p in tot["series"]:
        s_rows.append([f"{p['year']}", _n(p["establishments"]), _n(p["workers"])])
    lines.append(_md_table(["연도", "사업체 수(개)", "종사자 수(명)"], s_rows))
    lines.append("")

    # 4. 업종별 성장·쇠퇴 표
    lines.append(f"## 4. {year}년 업종별 성장·쇠퇴 (서울시 전체)")
    lines.append("")
    rows = []
    for r in sorted(ig["industries"], key=lambda x: x["est_growth"] if x["est_growth"] is not None else -999, reverse=True):
        caution = " ⚠" if (year == 2024 and r["code"] in CLASSIFICATION_MOVED) else ""
        rows.append([
            f"{r['code']} {r['short']}{caution}", _n(r["establishments"]), _p(r["est_growth"]),
            _n(r["workers"]), _p(r["wrk_growth"]), _p(r["cagr3_est"]),
            r["quadrant"] or "—",
        ])
    lines.append(_md_table(["산업대분류", "사업체 수", "사업체 증감률", "종사자 수", "종사자 증감률", "3년 CAGR", "4분면"], rows))
    lines.append("")
    if year == 2024:
        lines.append("⚠ 표시: 제11차 분류 개편(대분류 경계 이동) 영향 업종 — J 정보통신업(우편업 → H), H 운수·창고업(우편업 ↑), "
                     "K 금융·보험업(사회보장보험 → O), O 공공행정(사회보장보험 ↑).")
        lines.append("")

    # 5. 4분면 해석
    lines.append("## 5. 성장·쇠퇴 4분면 해석")
    lines.append("")
    for q in D.QUADRANTS:
        info = ig["quadrants"][q]
        lines.append(f"### {q} — {D.QUADRANT_DESC[q]} ({info['count']}개)")
        lines.append("")
        if info["industries"]:
            lines.append("- " + ", ".join(f"{i['short']}({_p(i['est_growth'])}, 종사자 {_p(i['wrk_growth'])})"
                                           for i in info["industries"]))
        else:
            lines.append("- 해당 업종 없음")
        lines.append("")

    # 6. 성장 업종 Top 5
    lines.append("## 6. 성장 업종 심층 (사업체 증감률 상위 5개)")
    lines.append("")
    rows = []
    for r in ig["top_growth"]:
        rows.append([r["short"], _n(r["establishments"]), _p(r["est_growth"]), _n(r["workers"]),
                     _p(r["wrk_growth"]), _p(r["cagr3_est"]), r["quadrant"] or "—"])
    lines.append(_md_table(["업종", "사업체 수", "사업체 증감률", "종사자 수", "종사자 증감률", "3년 CAGR", "4분면"], rows))
    lines.append("")
    lines.append("- 해석: 사업체와 종사자가 함께 늘어난 업종은 실질적 확장 신호로 볼 수 있다. 다만 2024년 J·H·K·O는 분류 개편 효과가 섞여 있으므로 "
                 "2021→2024 3년 CAGR과 함께 확인한다.")
    lines.append("")

    # 7. 위기주의 업종
    lines.append("## 7. 주의 업종 (사업체·종사자 동반 감소 = 위기주의)")
    lines.append("")
    risk = [r for r in ig["industries"] if r["quadrant"] == "위기주의"]
    if risk:
        rows = [[r["short"], _n(r["establishments"]), _p(r["est_growth"]), _n(r["workers"]),
                 _p(r["wrk_growth"]), _p(r["cagr3_est"])] for r in risk]
        lines.append(_md_table(["업종", "사업체 수", "사업체 증감률", "종사자 수", "종사자 증감률", "3년 CAGR"], rows))
        lines.append("")
        lines.append("> 사업체 수 감소만으로 위기라고 단정하지 않는다. 위 표는 4분면상 '동반 감소' 신호일 뿐이며, "
                     "매출·폐업률(실측 연동 시)·지역 특화도(LQ)·고용 규모를 함께 본 복합 지원 필요 지수에서 "
                     "상위권에 오른 구×업종을 정책 우선순위로 삼는다. → `seoul_policy_proposal.md` 참조.")
    else:
        lines.append("- 해당 없음")
    lines.append("")

    # 8. 추세 전망
    lines.append("## 8. 추세 기반 전망 (2025~2027, 참고용)")
    lines.append("")
    lines.append("> 2021~2024년 실측치에 대한 **단순 선형 추세(OLS) 외삽**이다. 정책·경기·분류 개편 변수를 반영하지 않은 참고용 추정치이며 "
                 "인과 예측이 아니다.")
    lines.append("")
    rows = []
    for r in ig["industries"]:
        fc = [p for p in r["series"] if p["forecast"]]
        if not fc:
            continue
        rows.append([r["short"], _n(r["establishments"]), _n(fc[2]["establishments"]),
                     _p(fc[0]["est_growth"]), _p(fc[2]["est_growth"])])
    lines.append(_md_table(["업종", "2024 실측 사업체 수", "2027 전망 사업체 수", "2025E 증감률", "2027E 증감률"], rows[:10]))
    lines.append("")
    lines.append("- 상위 10개 업종(2024년 사업체 수 기준)만 표기. 전체 산업은 웹 `/industries/` 화면에서 확인.")
    lines.append("")

    # 9. 2023년 비교
    if year == 2024:
        ig23 = A.industry_growth(2023)
        lines.append("## 9. 참고: 2023년(제10차 분류 일관 비교) 증감률")
        lines.append("")
        rows = []
        for r in sorted(ig23["industries"], key=lambda x: x["est_growth"] if x["est_growth"] is not None else -999, reverse=True):
            rows.append([r["short"], _n(r["establishments"]), _p(r["est_growth"]), _p(r["wrk_growth"]), r["quadrant"] or "—"])
        lines.append(_md_table(["업종", "2023 사업체 수", "사업체 증감률(2022→2023)", "종사자 증감률", "4분면"], rows))
        lines.append("")
        lines.append(f"- 2023년 서울시 전체: 사업체 {_n(ig23['seoul_total']['establishments'])}개 ({_p(ig23['seoul_total']['est_growth'])}), "
                     f"종사자 {_n(ig23['seoul_total']['workers'])}명 ({_p(ig23['seoul_total']['wrk_growth'])}). 두 해 모두 제10차 분류로 일관 비교 가능.")
        lines.append("")

    # 10. 한계
    lines.append("## 10. 데이터 해석 원칙과 한계")
    lines.append("")
    for c in meta["caveats"]:
        lines.append(f"- {c}")
    lines.append("- 사업체조사는 연 1회(12월 31일 기준) 횡단면 조사로, 월별·분기별 변동이나 신생·소멸 기업의 동태(개업률·폐업률)를 직접 보여주지 않는다.")
    lines.append("- 매출액은 사업체조사 항목에 포함되나 공표 표에는 포함되지 않아, 본 보고서는 사업체 수·종사자 수 기반으로만 분석했다.")
    lines.append("- 지역별 분석은 자치구 단위(25개)이며, 상권 단위(행정동·상권) 분석은 서울시 상권분석서비스 API 연동 시 확장 가능하다.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*생성: SeoulBiz Insight 자동 보고서 생성기 · 데이터: {meta['primary_source']['name']} ({meta['snapshot_label']}) · "
                 f"지도 경계: southkorea/seoul-maps*")
    lines.append("")
    return "\n".join(lines)


def build_policy_report(year: int = D.LATEST_YEAR) -> str:
    year = A._norm_year(year)
    po = A.policy(year)
    meta = D.load_metadata()
    lines: list[str] = []

    lines.append(f"# {REPORT_TITLES['policy']}")
    lines.append("")
    lines.append(f"> **핵심 질문**: \"서울에서 어떤 업종이 성장하고 있으며, 어떤 지역과 업종에 정책적 지원이 필요한가?\"")
    lines.append(">")
    lines.append(f"> **데이터 기준일**: {meta['snapshot_date']} · **출처**: {meta['primary_source']['name']} · "
                 f"**분석 기준연도**: {year}년 · **복합 지원 필요 지수**: 5개 지표 가중합(0~100 백분위)")
    lines.append("")

    # 1. 요약
    lines.append("## 1. 핵심 요약")
    lines.append("")
    lines.append(f"- 25개 자치구 × 19개 산업대분류 = **{po['total_cells']}개 구×업종 셀**을 복합 지표로 평가했다.")
    lines.append(f"- **고위험 모니터링 구×업종**: {po['flagged_count']}개 "
                 f"(사업체·종사자 동반 감소 + 지원 필요 지수 ≥ {po['flag_threshold']:.0f} + 종사자 1,000명 이상).")
    if po["flagged_cells"]:
        top = po["flagged_cells"][:5]
        lines.append("- 최우선 모니터링 대상(상위 5): " + ", ".join(
            f"**{c['district']} {c['short']}**(지수 {c['support_index']:.1f}, 사업체 {_p(c['est_growth'])}, 종사자 {_p(c['wrk_growth'])})"
            for c in top) + ".")
    if po["growth_bars"]:
        lines.append("- 서울시 성장 상위 업종(사업체 증감률): " + ", ".join(
            f"**{b['label']}**({_p(b['value'])})" for b in po["growth_bars"]) + ".")
    lines.append(f"- **원칙**: {po['principle']}")
    if year == 2024:
        lines.append("- ⚠️ 2024년은 제11차 한국표준산업분류 적용으로 우편업(J→H), 사회보장보험(K→O) 이동이 포함된다. "
                     "J·H·K·O 업종의 고위험 판정은 분류 개편 효과를 함께 고려해 해석해야 한다(2023년 기준 분석 병행 권장).")
    lines.append("")

    # 2. 방법론
    lines.append("## 2. 정책 우선순위 산정 방법 — 복합 지원 필요 지수")
    lines.append("")
    lines.append(f"> {po['method_note']}")
    lines.append("")
    w_rows = [[w["key"], f"{w['weight']:.2f}", w["direction"], w["desc"]] for w in po["weights"]]
    lines.append(_md_table(["지표", "가중치", "방향", "설명"], w_rows))
    lines.append("")
    lines.append("- **왜 복합 지표인가**: 사업체 수 감소만으로는 위기를 단정할 수 없다. 예를 들어 사업체는 줄어도 종사자가 늘면 "
                 "'규모화'(구조조정·생산성 개선)일 수 있고, 사업체가 늘어도 종사자가 줄면 '과밀경쟁'일 수 있다. "
                 "따라서 증감률(사업체·고용)뿐 아니라 지역 특화도(LQ)·고용 규모·최근 3년 변동성을 함께 본다.")
    lines.append("- **작은 셀 보정**: 사업체 수가 적은 셀의 −100% 같은 이상치를 완화하기 위해 전년 규모 가중치 w = 전년 사업체수 ÷ (전년 사업체수 + 20) [종사자는 + 50]로 "
                 "셀 증감률을 서울 동일 업종 성장률에 축소(shrinkage) 보정했다. 고용 규모 1,000명 미만 셀은 고위험 모니터링에서 제외한다.")
    lines.append("- **LQ(입지계수)** = (자치구 내 산업 비중) ÷ (서울 전체 산업 비중). 1 초과면 서울 평균보다 특화된 산업.")
    lines.append("")

    # 3. 고위험 모니터링 표
    lines.append(f"## 3. 고위험 모니터링 구×업종 ({year}년, 상위 {min(len(po['flagged_cells']), 24)}개)")
    lines.append("")
    rows = []
    for c in po["flagged_cells"][:24]:
        caution = " ⚠" if (year == 2024 and c["industry_code"] in CLASSIFICATION_MOVED) else ""
        rows.append([c["rank"], f"{c['district']} {c['short']}{caution}", _p(c["est_growth"]), _p(c["wrk_growth"]),
                     f"{c['lq_wrk']:.2f}", _n(c["workers"]), f"{c['support_index']:.1f}", c["direction"]])
    lines.append(_md_table(["순위", "자치구 · 업종", "사업체 증감률", "종사자 증감률", "LQ(종사자)", "종사자 수", "지원 필요 지수", "지원 방향"], rows))
    lines.append("")
    lines.append("> **판정 근거 예시**: " + (po["flagged_cells"][0]["reason"] if po["flagged_cells"] else "—"))
    lines.append("")

    # 4. 자치구별 우선순위
    lines.append("## 4. 자치구별 지원 우선순위 (지원 필요 지수 가중평균 상위 10개)")
    lines.append("")
    rows = []
    for i, d in enumerate(po["district_summary"][:10], start=1):
        top3 = ", ".join(f"{t['short']}({t['support_index']:.0f})" for t in d["top_industries"])
        rows.append([i, d["district"], f"{d['support_index']:.1f}", d["flagged_count"], _p(d["growth_est"]), _p(d["growth_wrk"]), top3])
    lines.append(_md_table(["순위", "자치구", "지원 필요 지수", "고위험 셀 수", "사업체 증감률", "종사자 증감률", "상위 위험 업종(지수)"], rows))
    lines.append("")
    lines.append("- 자치구 지수 = 구 내 19개 업종의 지원 필요 지수를 종사자 수로 가중평균한 값. 사업체 수가 아니라 고용 기반 가중치이므로 "
                 "실제 일자리 영향이 큰 업종에 가중치가 실린다.")
    lines.append("")

    # 5. 정책 방향
    lines.append("## 5. 정책 방향 카드 — 지역 특성에 맞는 기업지원")
    lines.append("")
    for card in po["direction_cards"]:
        lines.append(f"### {card['icon']} {card['title']} ({card['count']}개 셀)")
        lines.append("")
        lines.append(card["desc"])
        lines.append("")
        if card["targets"]:
            lines.append("**대상 예시:**")
            for t in card["targets"]:
                flag = " (고위험 모니터링)" if t["flagged"] else ""
                lines.append(f"- {t['district']} · {t['short']}{flag} — 지수 {t['support_index']:.1f}, "
                             f"사업체 {_p(t['est_growth'])}, 종사자 {_p(t['wrk_growth'])}, 종사자 {_n(t['workers'])}명")
            lines.append("")

    # 6. 성장 상위 vs 지원 필요
    lines.append("## 6. 성장 상위 업종 vs 지원 필요 구×업종")
    lines.append("")
    rows = []
    for i in range(5):
        g = po["growth_bars"][i] if i < len(po["growth_bars"]) else None
        s = po["support_bars"][i] if i < len(po["support_bars"]) else None
        rows.append([
            f"{g['label']} ({_p(g['value'])})" if g else "—",
            f"{s['label']} ({s['value']:.1f}점, {s['sub']})" if s else "—",
        ])
    lines.append(_md_table(["성장 상위 업종 (사업체 증감률)", "지원 필요 상위 구×업종 (지원 필요 지수)"], rows))
    lines.append("")

    # 7. 해석 원칙
    lines.append("## 7. 데이터 해석 원칙")
    lines.append("")
    lines.append("> **\"사업체 수 감소만으로 해당 업종이 위기라고 단정하면 안 돼. 매출, 고용, 폐업률 등의 지표를 함께 확인해야 해.\"**")
    lines.append("")
    lines.append("- 본 제안서의 모든 '지원 필요' 판단은 사업체 증감률 + 고용 증감률 + 특화도(LQ) + 고용 규모 + 변동성의 복합 지표에 근거한다.")
    lines.append("- 고위험 모니터링 플래그는 **사업체·종사자 모두 감소**하고 복합 지수가 상위 20%이며 고용 규모가 1,000명 이상일 때만 켜진다.")
    lines.append("- 실측 매출·폐업률 데이터가 연동되면(서울시 상권분석서비스 API 등) 같은 프레임에 지표를 추가해 정교화할 수 있다.")
    lines.append("")

    # 8. 한계와 다음 단계
    lines.append("## 8. 한계와 다음 단계")
    lines.append("")
    for c in meta["caveats"]:
        lines.append(f"- {c}")
    lines.append("- **미연동 보완 지표**: 추정 매출지수·유동인구지수·폐업률·개업률은 공공데이터 API 인증키가 없어 시뮬레이션 값으로 표시된다. "
                 "`collectors/seoul_open_data.py`에 API 키를 설정하면 실측값으로 교체된다.")
    lines.append("- **다음 단계 ①**: 서울시 상권분석서비스(추정매출-행정동, 유동인구) 및 KOSIS 폐업률 통계 API 연동 → 복합 지수에 매출·폐업률 가중 추가.")
    lines.append("- **다음 단계 ②**: 자치구별 예산·기존 지원사업 데이터와 결합해 사업 중복·공백 분석.")
    lines.append("- **다음 단계 ③**: 자치구·업종 시계열 5년 이상 확보(2019년 이전은 SBR 전환으로 비교 부적절, 2020년 이후 유지).")
    lines.append("")

    # 9. 출처
    lines.append("## 9. 데이터 출처 및 부록")
    lines.append("")
    lines.append(f"- **통계**: {meta['primary_source']['name']} — {meta['primary_source']['url']}")
    lines.append(f"- **보고서 원문 예**: {meta['primary_source']['report_url']}")
    lines.append(f"- **경계 데이터**: {meta['geo_source']['name']} — {meta['geo_source']['url']}")
    lines.append("- **분석 코드**: `work/seoulbiz-insight/` (Django + pandas/scikit-learn, `/api/policy/` JSON 제공)")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"*생성: SeoulBiz Insight 자동 보고서 생성기 · 기준일 {meta['snapshot_date']}*")
    lines.append("")
    return "\n".join(lines)


def write_reports(year: int = D.LATEST_YEAR) -> dict[str, Path]:
    """두 보고서를 reports/ 에 저장하고 경로 반환."""
    out_dir = Path(settings.REPORTS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    growth = build_growth_report(year)
    policy = build_policy_report(year)
    paths = {}
    for key, content in (("growth", growth), ("policy", policy)):
        p = out_dir / REPORT_FILES[key]
        p.write_text(content, encoding="utf-8")
        paths[key] = p
    return paths


def read_report(key: str) -> str | None:
    key = key if key in REPORT_FILES else "growth"
    p = Path(settings.REPORTS_DIR) / REPORT_FILES[key]
    if not p.exists():
        write_reports()
    return p.read_text(encoding="utf-8") if p.exists() else None
