/* SeoulBiz Insight — ① 산업 현황 대시보드 (개요 + 자치구 단계구분도) */
(function () {
  const GEO = JSON.parse(document.getElementById("geo-data").textContent);
  const state = { year: 2024, district: null, industry: null, metric: "establishments" };
  let META = null, OPTIONS = null, DATA = null, MAPCTX = null;

  const MAP_METRICS = {
    establishments: {
      label: "사업체 수", legendTitle: "자치구별 사업체 수 (단위: 개)",
      value: function (r) { return r.establishments; },
      fmtFull: function (v) { return SBI.fmtInt(Math.round(v)) + "개"; },
      fmtLabel: function (v) { return SBI.man(v) + "개"; },
      fmtLegend: function (v) { return SBI.man(v, 1); },
      breaks: function (vals) { return SBI.quantileBreaks(vals, 5); }
    },
    workers: {
      label: "종사자 수", legendTitle: "자치구별 종사자 수 (단위: 명)",
      value: function (r) { return r.workers; },
      fmtFull: function (v) { return SBI.fmtInt(Math.round(v)) + "명"; },
      fmtLabel: function (v) { return SBI.man(v) + "명"; },
      fmtLegend: function (v) { return SBI.man(v, 1); },
      breaks: function (vals) { return SBI.quantileBreaks(vals, 5); }
    },
    density: {
      label: "종사자 밀도 (명/㎢)", legendTitle: "종사자 밀도 (종사자/㎢)",
      value: function (r) { return r.density; },
      fmtFull: function (v) { return SBI.fmtInt(Math.round(v)) + "명/㎢"; },
      fmtLabel: function (v) { return SBI.man(v) + "/㎢"; },
      fmtLegend: function (v) { return SBI.man(v, 1); },
      breaks: function (vals) { return SBI.quantileBreaks(vals, 5); }
    },
    growth: {
      label: "사업체 증감률 (%)", legendTitle: "전년 대비 사업체 증감률 (%)",
      value: function (r) { return r.growth; },
      fmtFull: function (v) { return (v === null ? "—" : SBI.pct(v)); },
      fmtLabel: function (v) { return (v === null ? "—" : SBI.pct(v)); },
      fmtLegend: function (v) { return (v >= 0 ? "+" : "") + Number(v).toFixed(1) + "%"; },
      breaks: function (vals) { return SBI.quantileBreaks(vals, 5); }
    },
    support: {
      label: "지원 필요 지수", legendTitle: "복합 지원 필요 지수 (0~100)",
      value: function (r) { return r.support_index; },
      fmtFull: function (v) { return Number(v).toFixed(1) + "점"; },
      fmtLabel: function (v) { return Math.round(v) + "점"; },
      fmtLegend: function (v) { return String(Math.round(v)) + "점"; },
      breaks: function () { return [20, 40, 60, 80]; }
    }
  };

  // 라벨 미세 조정 (구 중심점 → 라벨 위치)
  const LABEL_NUDGE = {
    "중구": [2, 3], "동대문구": [4, 0], "성동구": [4, -2], "광진구": [2, -3],
    "용산구": [-2, 6], "서대문구": [-4, 0], "종로구": [0, 0], "금천구": [0, 2],
    "동작구": [2, 4], "영등포구": [-4, -2], "마포구": [-6, 3], "강서구": [-4, 0],
    "양천구": [-4, 0], "구로구": [-2, 0], "관악구": [0, 2], "서초구": [4, 4],
    "강남구": [2, 2], "송파구": [4, -2], "강동구": [4, -2], "노원구": [0, 2],
    "도봉구": [0, 0], "강북구": [0, 0], "성북구": [0, 0], "중랑구": [0, 0], "은평구": [0, 0]
  };

  function init() {
    SBI.getJSON("/api/filters/").then(function (f) {
      OPTIONS = f;
      META = f.meta;
      populateSelects(f);
      readURL();
      bindEvents();
      load();
    });
  }

  function populateSelects(f) {
    const ys = document.getElementById("f-year");
    f.years.forEach(function (y) {
      const o = document.createElement("option");
      o.value = y; o.textContent = y + "년";
      if (y === f.latest_year) o.selected = true;
      ys.appendChild(o);
    });
    const ds = document.getElementById("f-district");
    f.districts.forEach(function (d) {
      const o = document.createElement("option"); o.value = d; o.textContent = d; ds.appendChild(o);
    });
    const is = document.getElementById("f-industry");
    f.industries.forEach(function (i) {
      const o = document.createElement("option"); o.value = i.code; o.textContent = i.code + " · " + i.short; is.appendChild(o);
    });
  }

  function readURL() {
    const p = new URLSearchParams(location.search);
    if (p.get("year")) state.year = Number(p.get("year"));
    if (p.get("district")) state.district = p.get("district");
    if (p.get("industry")) state.industry = p.get("industry");
    if (p.get("metric")) state.metric = p.get("metric");
    document.getElementById("f-year").value = String(state.year);
    document.getElementById("f-district").value = state.district || "";
    document.getElementById("f-industry").value = state.industry || "";
    document.querySelectorAll("#map-pills button").forEach(function (b) {
      b.classList.toggle("on", b.dataset.metric === state.metric);
    });
  }

  function syncURL() {
    const p = new URLSearchParams();
    p.set("year", state.year);
    if (state.district) p.set("district", state.district);
    if (state.industry) p.set("industry", state.industry);
    if (state.metric !== "establishments") p.set("metric", state.metric);
    history.replaceState(null, "", "?" + p.toString());
  }

  function bindEvents() {
    document.getElementById("f-year").addEventListener("change", function (e) { state.year = Number(e.target.value); load(); });
    document.getElementById("f-district").addEventListener("change", function (e) { state.district = e.target.value || null; load(); });
    document.getElementById("f-industry").addEventListener("change", function (e) { state.industry = e.target.value || null; load(); });
    document.getElementById("f-reset").addEventListener("click", function () {
      state.year = OPTIONS.latest_year; state.district = null; state.industry = null; state.metric = "establishments";
      document.getElementById("f-year").value = String(state.year);
      document.getElementById("f-district").value = "";
      document.getElementById("f-industry").value = "";
      document.querySelectorAll("#map-pills button").forEach(function (b) { b.classList.toggle("on", b.dataset.metric === "establishments"); });
      load();
    });
    document.querySelectorAll("#map-pills button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.metric = b.dataset.metric;
        document.querySelectorAll("#map-pills button").forEach(function (x) { x.classList.toggle("on", x === b); });
        renderMap();
        syncURL();
      });
    });
  }

  function load() {
    const q = new URLSearchParams({ year: state.year });
    if (state.district) q.set("district", state.district);
    if (state.industry) q.set("industry", state.industry);
    document.querySelector(".grid-overview").classList.add("loading");
    SBI.getJSON("/api/overview/?" + q.toString()).then(function (data) {
      DATA = data;
      document.querySelector(".grid-overview").classList.remove("loading");
      syncURL();
      renderAll();
    });
  }

  function renderAll() {
    renderKpis();
    renderMap();
    renderDonut();
    renderTop10();
    renderDistrictInfo();
  }

  // ---------------- KPI ----------------
  function renderKpis() {
    const k = DATA.kpis;
    document.getElementById("kpi-est").innerHTML = SBI.man(k.total_establishments, 1) + "<small>개</small>";
    document.getElementById("kpi-wrk").innerHTML = SBI.man(k.total_workers, 1) + "<small>명</small>";
    document.getElementById("kpi-avg").innerHTML = (k.avg_workers_per_estab ? k.avg_workers_per_estab.toFixed(1) : "—") + "<small>명/사업체</small>";
    document.getElementById("kpi-grow").innerHTML = (k.growing_industries_comparable ? k.growing_industries : "—") + "<small>/ " + (k.growing_industries_comparable || 19) + "개</small>";
    document.getElementById("kpi-risk").innerHTML = (k.prev_year ? k.high_risk_cells : "—") + "<small>개</small>";

    const growthFoot = (k.prev_year && k.growth_estab !== null)
      ? "전년 대비 " + SBI.deltaSpan(k.growth_estab) + " " + SBI.fmtInt(Math.round(k.total_establishments - 0)) + "개 · " + DATA.scope_label
      : DATA.scope_label + " · 전년 자료 없음";
    document.getElementById("kpi-est-foot").innerHTML = (k.prev_year ? "전년 대비 " + SBI.deltaSpan(k.growth_estab) : DATA.scope_label);
    document.getElementById("kpi-wrk-foot").innerHTML = (k.prev_year ? "전년 대비 " + SBI.deltaSpan(k.growth_workers) : DATA.scope_label + " 기준");
    document.getElementById("kpi-avg-foot").textContent = "종사자 ÷ 사업체 · " + DATA.scope_label;
    document.getElementById("kpi-grow-foot").textContent = (k.prev_year ? "(" + k.prev_year + "→" + DATA.year + "년) 사업체·종사자 동반 증가" : "전년 자료 없음");
    document.getElementById("kpi-risk-foot").innerHTML = '<span class="tag-caution">복합지수</span> 동반감소 & 상위 20%';
  }

  // ---------------- 지도 ----------------
  function renderMap() {
    const svgSel = "#seoul-map";
    const mm = MAP_METRICS[state.metric];
    const rows = DATA.map;
    const values = rows.map(mm.value);
    const breaks = mm.breaks(values);

    MAPCTX = SBI.drawChoropleth(svgSel, GEO, {
      width: 980, height: 540,
      fill: function (f) {
        const row = rowByDistrict(f.properties.name);
        const ci = SBI.classIndex(mm.value(row), breaks);
        return SBI.WARM5[ci];
      },
      onOver: onMapOver, onOut: onMapOut, onClick: onMapClick
    });

    // 선택 구 강조
    MAPCTX.regions
      .attr("stroke", function (f) { return f.properties.name === state.district ? "#0b2c52" : "#ffffff"; })
      .attr("stroke-width", function (f) { return f.properties.name === state.district ? 2.6 : 1.2; });

    // 라벨 (구명 + 주요 수치)
    const labels = MAPCTX.labels;
    rows.forEach(function (r) {
      const pt = MAPCTX.projection([r.centroid_lon, r.centroid_lat]);
      if (!pt) return;
      const nudge = LABEL_NUDGE[r.district] || [0, 0];
      const x = pt[0] + nudge[0], y = pt[1] + nudge[1];
      const val = mm.value(r);
      const ci = SBI.classIndex(val, breaks);
      const dark = ci >= 4;
      const col = dark ? "#ffffff" : "#1d2a3a";
      const g = labels.append("g").attr("transform", "translate(" + x + "," + y + ")").style("pointer-events", "none");
      const nameT = g.append("text").attr("text-anchor", "middle").attr("y", 0)
        .attr("font-size", 11.5).attr("font-weight", 800).attr("fill", col);
      if (!dark) { nameT.attr("stroke", "#ffffff").attr("stroke-width", 2.6).attr("paint-order", "stroke").attr("stroke-linejoin", "round"); }
      nameT.text(r.district);
      const valT = g.append("text").attr("text-anchor", "middle").attr("y", 12.5)
        .attr("font-size", 9.5).attr("font-weight", 700).attr("fill", col);
      if (!dark) { valT.attr("stroke", "#ffffff").attr("stroke-width", 2.4).attr("paint-order", "stroke").attr("stroke-linejoin", "round"); }
      valT.text(mm.fmtLabel(val));
    });

    // 범례
    SBI.drawLegend(MAPCTX.svg, {
      x: 8, y: 8, width: 188, title: mm.legendTitle, breaks: breaks, colors: SBI.WARM5, fmt: mm.fmtLegend
    });

    // 부제
    let sub = mm.label;
    if (state.industry) sub += " · " + OPTIONS.industries.filter(function (i) { return i.code === state.industry; })[0].short;
    if (state.year === 2021 && state.metric === "growth") sub += " (2021년은 전년 자료 없음)";
    document.getElementById("map-sub").textContent = sub;
  }

  function rowByDistrict(name) {
    return DATA.map.filter(function (r) { return r.district === name; })[0];
  }

  function onMapOver(event, f) {
    const r = rowByDistrict(f.properties.name);
    const tip = document.getElementById("map-tip");
    const wrap = tip.parentElement;
    const p = d3.pointer(event, wrap);
    const html = "<b>" + r.district + "</b>" +
      ttRow("사업체 수", SBI.fmtInt(Math.round(r.establishments)) + "개") +
      ttRow("종사자 수", SBI.fmtInt(Math.round(r.workers)) + "명") +
      ttRow("종사자 밀도", SBI.fmtInt(Math.round(r.density)) + "명/㎢") +
      ttRow("사업체 증감률", r.growth === null ? "—" : SBI.pct(r.growth)) +
      ttRow("지원 필요 지수", Number(r.support_index).toFixed(1) + "점");
    SBI.showTip(tip, html, p[0], p[1], wrap);
  }
  function ttRow(k, v) {
    return '<div class="tt-row"><span>' + k + "</span><span>" + v + "</span></div>";
  }
  function onMapOut() { SBI.hideTip(document.getElementById("map-tip")); }
  function onMapClick(event, f) {
    const name = f.properties.name;
    state.district = (state.district === name) ? null : name;
    document.getElementById("f-district").value = state.district || "";
    load();
  }

  function renderDistrictInfo() {
    const el = document.getElementById("district-info");
    const d = DATA.district_detail;
    if (!d) { el.style.display = "none"; el.innerHTML = ""; return; }
    el.style.display = "block";
    const top = d.top_industries[0];
    const lq = d.top_lq[0];
    const risk = d.risk_cells[0];
    el.innerHTML =
      '<h4>' + d.district + ' <button class="di-close" type="button" title="닫기">×</button></h4>' +
      '<div class="di-row"><span>사업체 수</span><b>' + SBI.fmtInt(Math.round(d.establishments)) + '개</b></div>' +
      '<div class="di-row"><span>종사자 수</span><b>' + SBI.fmtInt(Math.round(d.workers)) + '명</b></div>' +
      '<div class="di-row"><span>평균 종사자 규모</span><b>' + (d.avg_workers_per_estab ? d.avg_workers_per_estab.toFixed(1) : "—") + '명</b></div>' +
      '<div class="di-row"><span>1위 업종</span><b>' + top.short + ' ' + top.share_estab.toFixed(1) + '%</b></div>' +
      '<div class="di-row"><span>특화 업종 (LQ)</span><b>' + lq.short + ' ' + lq.lq_wrk.toFixed(2) + '</b></div>' +
      '<div class="di-row"><span>지원 필요 상위</span><b>' + risk.short + ' ' + risk.support_index.toFixed(1) + '점</b></div>' +
      '<a class="di-link" href="/districts/?a=' + encodeURIComponent(d.district) + '">지역 비교 화면으로 →</a>';
    el.querySelector(".di-close").addEventListener("click", function () {
      state.district = null;
      document.getElementById("f-district").value = "";
      load();
    });
  }

  // ---------------- 도넛 (산업군 비중) ----------------
  function renderDonut() {
    const host = document.getElementById("donut");
    host.innerHTML = "";
    const groups = {};
    DATA.industry_share.forEach(function (r) {
      if (!groups[r.group]) groups[r.group] = { group: r.group, establishments: 0, workers: 0, industries: [] };
      groups[r.group].establishments += r.establishments;
      groups[r.group].workers += r.workers;
      groups[r.group].industries.push(r.short);
    });
    const order = OPTIONS.groups;
    const rows = order.filter(function (g) { return groups[g]; }).map(function (g) { return groups[g]; });
    const total = d3.sum(rows, function (d) { return d.establishments; });
    rows.forEach(function (r) { r.share = total ? r.establishments / total * 100 : 0; });

    const W = 176, R = 80, r0 = 50;
    const svg = d3.select(host).append("svg").attr("width", W).attr("height", W).attr("viewBox", "0 0 " + W + " " + W);
    const g = svg.append("g").attr("transform", "translate(" + W / 2 + "," + W / 2 + ")");
    const pie = d3.pie().value(function (d) { return d.establishments; }).sort(null);
    const arc = d3.arc().innerRadius(r0).outerRadius(R).padAngle(0.012).cornerRadius(3);
    g.selectAll("path").data(pie(rows)).join("path")
      .attr("d", arc)
      .attr("fill", function (d, i) { return SBI.GROUP_COLORS[i % SBI.GROUP_COLORS.length]; })
      .attr("stroke", "#fff").attr("stroke-width", 1)
      .on("mousemove", function (event, d) {
        const tip = document.getElementById("donut-tip");
        const wrap = tip.parentElement;
        const p = d3.pointer(event, wrap);
        SBI.showTip(tip, "<b>" + d.data.group + "</b>" + ttRow("비중", d.data.share.toFixed(1) + "%") +
          ttRow("사업체", SBI.fmtInt(Math.round(d.data.establishments)) + "개") +
          ttRow("포함 업종", d.data.industries.slice(0, 4).join(", ")), p[0], p[1], wrap);
      })
      .on("mouseleave", function () { SBI.hideTip(document.getElementById("donut-tip")); });

    g.append("text").attr("text-anchor", "middle").attr("y", 2).attr("font-size", 20).attr("font-weight", 800)
      .attr("fill", "#0b2c52").text(SBI.man(total, 1));
    g.append("text").attr("text-anchor", "middle").attr("y", 17).attr("font-size", 10).attr("fill", "#64748b")
      .text("사업체 수(개)");

    const legend = document.getElementById("donut-legend");
    legend.innerHTML = rows.map(function (r, i) {
      return '<div class="dl-row"><span class="dot" style="background:' + SBI.GROUP_COLORS[i % SBI.GROUP_COLORS.length] + '"></span>' +
        '<span class="dl-name">' + r.group + '</span><span class="dl-val">' + r.share.toFixed(1) + '%</span></div>';
    }).join("");
    document.getElementById("donut-sub").textContent = (state.district || "서울시 전체") + " · 사업체 수";
  }

  // ---------------- TOP 10 ----------------
  function renderTop10() {
    const host = document.getElementById("top10");
    const rows = DATA.top_districts;
    const max = d3.max(rows, function (r) { return r.establishments; }) || 1;
    host.innerHTML = rows.map(function (r) {
      const w = Math.max(1.5, r.establishments / max * 100);
      return '<div class="top10-row" data-district="' + r.district + '" title="클릭하면 해당 자치구로 필터">' +
        '<span class="t10-rank">' + r.rank + '</span>' +
        '<span class="t10-name">' + r.district + '</span>' +
        '<span class="t10-track"><span class="t10-bar" style="width:' + w + '%"></span></span>' +
        '<span class="t10-val">' + SBI.man(r.establishments) + '개</span>' +
        '<span class="t10-share">' + r.share.toFixed(1) + '%</span></div>';
    }).join("");
    host.querySelectorAll(".top10-row").forEach(function (el) {
      el.addEventListener("click", function () {
        const name = el.dataset.district;
        state.district = (state.district === name) ? null : name;
        document.getElementById("f-district").value = state.district || "";
        load();
      });
    });
    let sub = "사업체 수 기준";
    if (state.industry) sub = OPTIONS.industries.filter(function (i) { return i.code === state.industry; })[0].short + " 사업체 수";
    document.getElementById("top10-sub").textContent = sub;
  }

  init();
})();
