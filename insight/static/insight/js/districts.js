/* SeoulBiz Insight — ③ 지역별 산업구조 비교 · LQ 히트맵 · 상권 분석 */
(function () {
  const GEO = JSON.parse(document.getElementById("geo-data").textContent);
  const state = {
    tab: "compare", a: "강남구", b: "금천구", year: 2024, view: "chart",
    lqYear: 2024, lqMetric: "workers",
    bdYear: 2024, bdIndustry: "", bdMetric: "density", bdLayer: "both"
  };
  let OPTIONS = null, COMPARE = null, LQ = null, BD = null;
  const loaded = { compare: false, lq: false, bd: false };

  // 상권 배지 위치 미세 조정 (구 중심점 기준 dx, dy)
  const BADGE_OFFSET = {
    "종로구": [-36, -16], "중구": [34, 20], "용산구": [-42, 14], "성동구": [26, 24],
    "광진구": [34, 4], "동대문구": [30, -24], "중랑구": [40, -10], "성북구": [-14, -30],
    "강북구": [-42, -2], "도봉구": [26, -12], "노원구": [30, -16], "은평구": [-40, -18],
    "서대문구": [-44, 14], "마포구": [-44, -16], "양천구": [-36, 18], "강서구": [-36, -8],
    "구로구": [-40, 8], "금천구": [-12, 26], "영등포구": [-46, -4], "동작구": [34, 18],
    "관악구": [40, 6], "서초구": [-10, 30], "강남구": [34, 28], "송파구": [34, 8], "강동구": [28, 22]
  };

  function init() {
    SBI.getJSON("/api/filters/").then(function (f) {
      OPTIONS = f;
      fillSelects(f);
      readURL();
      bindEvents();
      switchTab(state.tab, true);
    });
  }

  function fillSelects(f) {
    ["c-a", "c-b"].forEach(function (id) {
      const s = document.getElementById(id);
      f.districts.forEach(function (d) { const o = document.createElement("option"); o.value = d; o.textContent = d; s.appendChild(o); });
    });
    const ly = document.getElementById("l-year");
    f.years.forEach(function (y) { const o = document.createElement("option"); o.value = y; o.textContent = y + "년"; if (y === f.latest_year) o.selected = true; ly.appendChild(o); });
    document.getElementById("c-a").value = state.a;
    document.getElementById("c-b").value = state.b;
    document.getElementById("c-year").value = String(state.year);
    document.getElementById("c-year-label").textContent = state.year + "년";
  }

  function readURL() {
    const p = new URLSearchParams(location.search);
    if (p.get("tab")) state.tab = p.get("tab");
    if (p.get("a") && OPTIONS.districts.indexOf(p.get("a")) >= 0) state.a = p.get("a");
    if (p.get("b") && OPTIONS.districts.indexOf(p.get("b")) >= 0) state.b = p.get("b");
    if (p.get("year")) state.year = Number(p.get("year"));
    document.getElementById("c-a").value = state.a;
    document.getElementById("c-b").value = state.b;
    document.getElementById("c-year").value = String(state.year);
    document.getElementById("c-year-label").textContent = state.year + "년";
    document.querySelectorAll("#d-tabs button").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === state.tab); });
  }

  function syncURL() {
    const p = new URLSearchParams();
    if (state.tab !== "compare") p.set("tab", state.tab);
    p.set("a", state.a); p.set("b", state.b); p.set("year", state.year);
    history.replaceState(null, "", "?" + p.toString());
  }

  function bindEvents() {
    document.querySelectorAll("#d-tabs button").forEach(function (b) {
      b.addEventListener("click", function () { switchTab(b.dataset.tab); });
    });
    document.getElementById("c-a").addEventListener("change", function (e) { state.a = e.target.value; loaded.compare = false; syncURL(); loadCompare(); });
    document.getElementById("c-b").addEventListener("change", function (e) { state.b = e.target.value; loaded.compare = false; syncURL(); loadCompare(); });
    document.getElementById("c-year").addEventListener("input", function (e) {
      state.year = Number(e.target.value);
      document.getElementById("c-year-label").textContent = state.year + "년";
    });
    document.getElementById("c-year").addEventListener("change", function () { loaded.compare = false; syncURL(); loadCompare(); });
    document.querySelectorAll("#c-view button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.view = b.dataset.view;
        document.querySelectorAll("#c-view button").forEach(function (x) { x.classList.toggle("on", x === b); });
        document.getElementById("c-bars").style.display = state.view === "chart" ? "" : "none";
        document.getElementById("c-table-wrap").style.display = state.view === "table" ? "" : "none";
      });
    });
    document.getElementById("c-reset").addEventListener("click", function () {
      state.a = "강남구"; state.b = "금천구"; state.year = 2024; state.view = "chart";
      document.getElementById("c-a").value = state.a; document.getElementById("c-b").value = state.b;
      document.getElementById("c-year").value = "2024"; document.getElementById("c-year-label").textContent = "2024년";
      document.querySelectorAll("#c-view button").forEach(function (x) { x.classList.toggle("on", x.dataset.view === "chart"); });
      document.getElementById("c-bars").style.display = ""; document.getElementById("c-table-wrap").style.display = "none";
      loaded.compare = false; syncURL(); loadCompare();
    });
    document.getElementById("l-year").addEventListener("change", function (e) { state.lqYear = Number(e.target.value); loaded.lq = false; loadLQ(); });
    document.querySelectorAll("#l-metric button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.lqMetric = b.dataset.metric;
        document.querySelectorAll("#l-metric button").forEach(function (x) { x.classList.toggle("on", x === b); });
        loaded.lq = false; loadLQ();
      });
    });
    document.querySelectorAll("#bd-layer button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.bdLayer = b.dataset.layer;
        document.querySelectorAll("#bd-layer button").forEach(function (x) { x.classList.toggle("on", x === b); });
        if (BD) renderBD();
      });
    });
  }

  function switchTab(tab, initial) {
    if (["compare", "lq", "bd"].indexOf(tab) < 0) tab = "compare";
    state.tab = tab;
    document.querySelectorAll("#d-tabs button").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === tab); });
    document.querySelectorAll(".tab-panel").forEach(function (p) { p.classList.toggle("on", p.id === "tab-" + tab); });
    if (!initial) syncURL();
    if (tab === "compare" && !loaded.compare) loadCompare();
    if (tab === "lq" && !loaded.lq) loadLQ();
    if (tab === "bd" && !loaded.bd) loadBD();
  }

  // ======================= TAB 1 : 지역 비교 =======================
  function loadCompare() {
    const q = new URLSearchParams({ a: state.a, b: state.b, year: state.year });
    SBI.getJSON("/api/districts/compare/?" + q.toString()).then(function (data) {
      COMPARE = data; loaded.compare = true; renderCompare();
    });
  }

  function renderCompare() {
    const tabBtn = document.querySelector('#d-tabs button[data-tab="compare"]');
    if (tabBtn) tabBtn.textContent = "① 지역 비교 (" + COMPARE.a + " vs " + COMPARE.b + ")";
    renderCompareSummary();
    renderCompareBars();
    renderCompareTable();
  }

  function renderCompareSummary() {
    const host = document.getElementById("c-summary");
    const A = COMPARE.summary.a, B = COMPARE.summary.b;
    function card(d, cls) {
      return '<div class="dist-sum ' + cls + '">' +
        '<div><div class="ds-name">' + d.district + '</div><div class="muted">면적 ' + d.area_km2.toFixed(1) + '㎢ · ' + COMPARE.year + '년 기준</div></div>' +
        '<div class="ds-kpis">' +
        '<div class="ds-kpi"><div class="lb">사업체 수</div><div class="vl">' + SBI.fmtInt(d.establishments) + ' <small>' + SBI.pct(d.growth_est) + '</small></div></div>' +
        '<div class="ds-kpi"><div class="lb">종사자 수</div><div class="vl">' + SBI.man(d.workers) + ' <small>' + SBI.pct(d.growth_wrk) + '</small></div></div>' +
        '<div class="ds-kpi"><div class="lb">평균 종사자 규모</div><div class="vl">' + d.avg_workers_per_estab.toFixed(1) + ' <small>명/사업체</small></div></div>' +
        '<div class="ds-kpi"><div class="lb">산업 집중도 HHI</div><div class="vl">' + SBI.fmtInt(Math.round(d.hhi_wrk)) + ' <small>종사자</small></div></div>' +
        '<div class="ds-kpi"><div class="lb">특화 산업 (LQ 1위)</div><div class="vl">' + d.top_lq.short + ' <small>LQ ' + d.top_lq.lq_wrk.toFixed(2) + '</small></div></div>' +
        '</div></div>';
    }
    host.innerHTML = card(A, "a") + card(B, "b");
  }

  function renderCompareBars() {
    const host = document.getElementById("c-bars");
    const A = COMPARE.summary.a.district, B = COMPARE.summary.b.district;
    const rows = COMPARE.industries.slice().sort(function (x, y) { return y.a_share_est - x.a_share_est; });
    const maxShare = d3.max(rows, function (r) { return Math.max(r.a_share_est, r.b_share_est); }) || 10;
    const axisMax = Math.max(10, Math.ceil(maxShare / 10) * 10);
    function col(d, side, cls) {
      const title = '<div class="col-bars-title ' + cls + '">' + d + ' <span class="unit">산업별 비중 (%)</span></div>';
      const rowsHtml = rows.map(function (r) {
        const v = side === "a" ? r.a_share_est : r.b_share_est;
        const w = Math.max(0.6, v / axisMax * 100);
        return '<div class="cb-row" title="' + r.name + '"><span class="cb-name">' + r.short + '</span>' +
          '<span class="cb-track"><span class="cb-bar" style="width:' + w.toFixed(2) + '%"></span></span>' +
          '<span class="cb-val">' + v.toFixed(1) + '%</span></div>';
      }).join("");
      const axis = '<div class="cb-axis"><span>0%</span><span>' + (axisMax / 2) + '%</span><span>' + axisMax + '%</span></div>';
      return title + '<div class="col-bars ' + cls + '">' + rowsHtml + '</div>' + axis;
    }
    host.innerHTML = '<div>' + col(A, "a", "navy") + '</div><div>' + col(B, "b", "crimson") + '</div>';
  }

  function renderCompareTable() {
    const tbl = document.getElementById("c-table");
    const rows = COMPARE.industries.slice().sort(function (x, y) { return y.a_share_est - x.a_share_est; });
    let html = "<thead><tr><th>산업대분류</th><th>" + COMPARE.a + " 사업체</th><th>비중</th><th>" + COMPARE.b + " 사업체</th><th>비중</th><th>비중 차이</th><th>A LQ</th><th>B LQ</th></tr></thead><tbody>";
    rows.forEach(function (r) {
      const diff = r.share_diff_pp;
      html += "<tr><td><b>" + r.code + "</b> " + r.short + "</td>" +
        "<td>" + SBI.fmtInt(r.a_est) + "</td><td>" + r.a_share_est.toFixed(1) + "%</td>" +
        "<td>" + SBI.fmtInt(r.b_est) + "</td><td>" + r.b_share_est.toFixed(1) + "%</td>" +
        '<td class="' + (diff >= 0 ? "pos-t" : "neg-t") + '">' + (diff >= 0 ? "+" : "") + diff.toFixed(1) + "%p</td>" +
        "<td>" + r.a_lq_wrk.toFixed(2) + "</td><td>" + r.b_lq_wrk.toFixed(2) + "</td></tr>";
    });
    html += "</tbody>";
    tbl.innerHTML = html;
  }

  // ======================= TAB 2 : LQ 히트맵 =======================
  function loadLQ() {
    const q = new URLSearchParams({ year: state.lqYear, metric: state.lqMetric });
    SBI.getJSON("/api/districts/lq/?" + q.toString()).then(function (data) {
      LQ = data.lq; loaded.lq = true; renderLQ();
    });
  }

  function lqColor(v) {
    return d3.scaleLinear().domain([0, 1, 1.8, 2.8, 4.2]).range(["#f7fafd", "#d5e4f4", "#8fb4da", "#3d6da3", "#0b2c52"]).clamp(true)(v);
  }

  function renderLQ() {
    const W = 1000, H = 512;
    const leftW = 50, topH = 40;
    const cols = LQ.columns;
    const rows = LQ.rows; // HHI 내림차순
    const cw = (W - leftW - 4) / cols.length;
    const ch = (H - topH - 2) / rows.length;
    const svg = d3.select("#lq-heat");
    svg.selectAll("*").remove();
    const tip = document.getElementById("lq-tip");
    const wrap = tip.parentElement;

    // 헤더
    cols.forEach(function (c, j) {
      const cx = leftW + j * cw + cw / 2;
      svg.append("text").attr("transform", "translate(" + (cx + 3) + "," + (topH - 4) + ") rotate(-34)")
        .attr("font-size", 8.6).attr("font-weight", 700).attr("fill", "#33445a").attr("text-anchor", "start")
        .text(c.short.replace(/·/g, ""));
    });
    // 행 = 자치구
    rows.forEach(function (r, i) {
      const y = topH + i * ch;
      svg.append("text").attr("x", leftW - 5).attr("y", y + ch / 2 + 3).attr("text-anchor", "end")
        .attr("font-size", 9.5).attr("font-weight", 700).attr("fill", "#16202c").text(r.district.replace("구", ""));
      cols.forEach(function (c, j) {
        const v = r.lq[c.code];
        const x = leftW + j * cw;
        const g = svg.append("g").attr("class", "lq-cell");
        g.append("rect").attr("x", x).attr("y", y).attr("width", cw - 1).attr("height", ch - 1)
          .attr("rx", 1.5).attr("fill", lqColor(v));
        if (v >= 1.5) {
          g.append("text").attr("class", "lq-text").attr("x", x + cw / 2 - 1).attr("y", y + ch / 2 + 3)
            .attr("text-anchor", "middle").attr("fill", v >= 2.4 ? "#ffffff" : "#0b2c52")
            .text(v >= 10 ? v.toFixed(0) : v.toFixed(1));
        }
        g.on("mousemove", function (event) {
          const p = d3.pointer(event, wrap);
          SBI.showTip(tip, "<b>" + r.district + " · " + c.short + "</b>" +
            '<div class="ct-row"><span>입지계수 LQ</span><span style="font-weight:800;color:#0b2c52">' + v.toFixed(2) + "</span></div>" +
            '<div class="ct-row"><span>해석</span><span>' + (v >= 2 ? "고도 특화" : v >= 1 ? "서울 평균 이상" : "서울 평균 미만") + "</span></div>" +
            '<div class="ct-row"><span>자치구 HHI</span><span>' + SBI.fmtInt(Math.round(r.hhi)) + "</span></div>", p[0], p[1], wrap);
        }).on("mouseleave", function () { SBI.hideTip(tip); });
      });
    });
    // 열 구분선
    svg.append("line").attr("x1", leftW - 2).attr("x2", leftW - 2).attr("y1", topH - 2).attr("y2", H - 2).attr("stroke", "#c9d4e2");
    svg.append("line").attr("x1", leftW).attr("x2", W - 4).attr("y1", topH - 2).attr("y2", topH - 2).attr("stroke", "#c9d4e2");

    // HHI 순위 리스트
    const host = document.getElementById("hhi-list");
    const maxH = d3.max(LQ.hhi_ranking, function (d) { return d.hhi; }) || 1;
    host.innerHTML = LQ.hhi_ranking.map(function (d, i) {
      return '<div class="hhi-row" title="산업구조 유형: ' + (d.cluster_name || "—") + '"><span class="hhi-rank">' + (i + 1) + '</span>' +
        '<span class="hhi-name"><span class="cl-dot" style="background:' + (d.cluster_color || "#64748b") + '"></span>' + d.district + '</span>' +
        '<span class="hhi-track"><span class="hhi-bar" style="width:' + (d.hhi / maxH * 100).toFixed(1) + '%"></span></span>' +
        '<span class="hhi-val">' + SBI.fmtInt(Math.round(d.hhi)) + '</span>' +
        '<span class="hhi-top" title="특화 1위: ' + d.top_lq.short + ' (LQ ' + d.top_lq.lq.toFixed(2) + ')">' + d.top_lq.short + ' ' + d.top_lq.lq.toFixed(1) + '</span></div>';
    }).join("");
    const clHost = document.getElementById("cluster-legend");
    clHost.innerHTML = (LQ.clusters || []).map(function (g) {
      return '<span class="cl-item"><span class="cl-dot" style="background:' + g.color + '"></span>' + g.name + ' (' + g.districts.length + ')</span>';
    }).join("") + '<span class="cl-item" style="color:#8a98ab">K-Means k=4 · 산업구조 유형</span>';
    document.getElementById("l-seoul-hhi").textContent = SBI.fmtInt(Math.round(LQ.seoul_hhi));
  }

  // ======================= TAB 3 : 상권 분석 =======================
  function loadBD() {
    const q = new URLSearchParams({ year: state.bdYear, industry: state.bdIndustry || "", metric: state.bdMetric });
    SBI.getJSON("/api/business-districts/?" + q.toString()).then(function (data) {
      BD = data; loaded.bd = true; renderBDFilters(); renderBD();
    });
  }

  function renderBDFilters() {
    const indHost = document.getElementById("bd-industry");
    if (!indHost.dataset.ready) {
      let html = '<button type="button" class="chip on crimson" data-code="">전체 업종</button>';
      OPTIONS.industries.forEach(function (i) {
        html += '<button type="button" class="chip crimson" data-code="' + i.code + '" title="' + i.name + '">' + i.short + "</button>";
      });
      indHost.innerHTML = html;
      indHost.dataset.ready = "1";
      indHost.querySelectorAll(".chip").forEach(function (c) {
        c.addEventListener("click", function () {
          state.bdIndustry = c.dataset.code;
          indHost.querySelectorAll(".chip").forEach(function (x) { x.classList.toggle("on", x === c); });
          loaded.bd = false; loadBD();
        });
      });
    }
    const metHost = document.getElementById("bd-metric");
    metHost.innerHTML = BD.metrics.map(function (m) {
      return '<button type="button" class="chip' + (m.key === state.bdMetric ? " on" : "") + '" data-key="' + m.key + '">' +
        m.label + "</button>";
    }).join("");
    metHost.querySelectorAll(".chip").forEach(function (c) {
      c.addEventListener("click", function () {
        state.bdMetric = c.dataset.key;
        metHost.querySelectorAll(".chip").forEach(function (x) { x.classList.toggle("on", x === c); });
        loaded.bd = false; loadBD();
      });
    });
  }

  function bdFmtValue(d, metric) {
    if (metric === "density") return SBI.man(d.establishments) + "개";
    if (metric === "sales") return "매출 " + d.sales_index.toFixed(0);
    if (metric === "footfall") return "유동 " + d.footfall_index.toFixed(0);
    return "폐업 " + d.closure_rate_pct.toFixed(1) + "%";
  }
  function bdFmtValueFull(d, metric) {
    if (metric === "density") return SBI.fmtInt(Math.round(d.density)) + "개/㎢";
    if (metric === "sales") return d.sales_index.toFixed(1) + " (지수)";
    if (metric === "footfall") return d.footfall_index.toFixed(1) + " (지수)";
    return d.closure_rate_pct.toFixed(2) + "%";
  }

  function renderBD() {
    const metric = BD.metric;
    const districts = BD.districts;
    const W = 960, H = 490;
    const svgSel = "#bd-map";
    const ctx = SBI.drawChoropleth(svgSel, GEO, {
      width: W, height: H,
      fill: function () { return "#e9edf3"; },
      onOver: null, onClick: null, river: true
    });
    const svg = d3.select(svgSel);
    svg.selectAll(".district-path").attr("stroke", "#c6d0dc").attr("stroke-width", 1.2);

    const values = districts.map(function (d) { return d.value; });
    const maxV = d3.max(values) || 1, minV = d3.min(values) || 0;

    // ---- 히트맵 레이어 ----
    if (state.bdLayer !== "badge") {
      const defs = svg.append("defs");
      const grad = defs.append("radialGradient").attr("id", "heatGrad");
      grad.append("stop").attr("offset", "0%").attr("stop-color", "#f0294a").attr("stop-opacity", 0.80);
      grad.append("stop").attr("offset", "38%").attr("stop-color", "#f2622e").attr("stop-opacity", 0.62);
      grad.append("stop").attr("offset", "68%").attr("stop-color", "#fb9d2e").attr("stop-opacity", 0.36);
      grad.append("stop").attr("offset", "100%").attr("stop-color", "#fed766").attr("stop-opacity", 0.0);
      const rScale = d3.scaleSqrt().domain([minV * 0.9, maxV]).range([20, 74]);
      const heatG = svg.append("g").attr("class", "heat-layer");
      districts.slice().sort(function (a, b) { return a.value - b.value; }).forEach(function (d) {
        const pt = ctx.projection([d.centroid_lon, d.centroid_lat]);
        if (!pt) return;
        const r = rScale(d.value);
        heatG.append("circle").attr("cx", pt[0]).attr("cy", pt[1]).attr("r", r)
          .attr("fill", "url(#heatGrad)").attr("opacity", 0.92);
      });
    }

    // ---- 증감배지 레이어 ----
    if (state.bdLayer !== "heat") {
      const top = districts.slice().sort(function (a, b) { return b.value - a.value; }).slice(0, 14);
      const badgeG = svg.append("g").attr("class", "badge-layer");
      top.forEach(function (d) {
        const pt = ctx.projection([d.centroid_lon, d.centroid_lat]);
        if (!pt) return;
        const off = BADGE_OFFSET[d.district] || [0, 0];
        const x = pt[0] + off[0], y = pt[1] + off[1];
        const w = 72, h = 36;
        const g = badgeG.append("g").attr("transform", "translate(" + x + "," + y + ")")
          .style("cursor", "default").attr("class", "bd-badge");
        g.append("rect").attr("x", -w / 2).attr("y", -h / 2).attr("width", w).attr("height", h).attr("rx", 6)
          .attr("fill", "rgba(255,255,255,.97)").attr("stroke", "#b9c7d8").attr("stroke-width", 1)
          .attr("filter", "url(#badgeShadow)");
        // shadow filter
        if (!svg.select("filter#badgeShadow").node()) {
          const f = svg.append("defs").append("filter").attr("id", "badgeShadow").attr("x", "-30%").attr("y", "-30%").attr("width", "160%").attr("height", "170%");
          f.append("feDropShadow").attr("dx", 0).attr("dy", 1.2).attr("stdDeviation", 1.6).attr("flood-color", "#0f233c").attr("flood-opacity", 0.28);
        }
        g.append("text").attr("text-anchor", "middle").attr("y", -8).attr("font-size", 9.5).attr("font-weight", 800).attr("fill", "#33445a")
          .text(d.district);
        g.append("text").attr("text-anchor", "middle").attr("y", 2.5).attr("font-size", 10.5).attr("font-weight", 800).attr("fill", "#0b2c52")
          .text(bdFmtValue(d, metric));
        const hasG = d.growth !== null && d.growth !== undefined;
        if (hasG) {
          const cls = d.growth > 0 ? "#1b6fd1" : (d.growth < 0 ? "#d02b3f" : "#64748b");
          g.append("rect").attr("x", -22).attr("y", 5.5).attr("width", 44).attr("height", 11).attr("rx", 3).attr("fill", cls);
          g.append("text").attr("text-anchor", "middle").attr("y", 14).attr("font-size", 8.6).attr("font-weight", 800).attr("fill", "#fff")
            .text(SBI.pct(d.growth));
        }
        g.on("mousemove", function (event) {
          const tip = document.getElementById("bd-tip");
          const wrap = tip.parentElement;
          const p = d3.pointer(event, wrap);
          SBI.showTip(tip, "<b>" + d.district + " <span class='muted'>" + BD.industry_short + "</span></b>" +
            '<div class="ct-row"><span>사업체 수</span><span>' + SBI.fmtInt(Math.round(d.establishments)) + "개</span></div>" +
            '<div class="ct-row"><span>종사자 수</span><span>' + SBI.fmtInt(Math.round(d.workers)) + "명</span></div>" +
            '<div class="ct-row"><span>점포 밀집도(실측)</span><span>' + SBI.fmtInt(Math.round(d.density)) + "개/㎢</span></div>" +
            '<div class="ct-row"><span>사업체 증감률(실측)</span><span>' + (hasG ? SBI.pct(d.growth) : "—") + "</span></div>" +
            '<div class="ct-row"><span>' + BD.metric_label + "</span><span>" + bdFmtValueFull(d, metric) + "</span></div>", p[0], p[1], wrap);
        }).on("mouseleave", function () { SBI.hideTip(document.getElementById("bd-tip")); });
      });
    }

    // 부제
    document.getElementById("bd-sub").textContent = "· " + BD.year + "년 · " + BD.industry_short + " · " + BD.metric_label +
      (BD.is_simulated ? " [시뮬레이션]" : " [실측]");

    // 상위 리스트
    const host = document.getElementById("bd-toplist");
    const top10 = districts.slice().sort(function (a, b) { return b.value - a.value; }).slice(0, 10);
    const maxT = top10.length ? top10[0].value : 1;
    host.innerHTML = top10.map(function (d, i) {
      return '<div class="bd-top-row"><span class="n">' + d.district + '</span>' +
        '<span class="t"><span class="b" style="width:' + (d.value / maxT * 100).toFixed(1) + '%"></span></span>' +
        '<span class="v">' + bdFmtValueFull(d, metric) + '</span></div>';
    }).join("");
    document.getElementById("bd-unit").textContent = BD.metric_unit + (BD.is_simulated ? " · 시뮬" : " · 실측");
  }

  init();
})();
