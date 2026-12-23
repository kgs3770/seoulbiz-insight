/* SeoulBiz Insight — ② 업종별 성장·쇠퇴 분석 (이중축 추이 + 4분면 산점도 + 표) */
(function () {
  const state = { year: 2024, industry: "Q", metric: "establishments", sort: "est_growth", q: "" };
  let OPTIONS = null, DATA = null;
  let trendCtx = null;

  function init() {
    SBI.getJSON("/api/filters/").then(function (f) {
      OPTIONS = f;
      populateSelects(f);
      readURL();
      bindEvents();
      load();
    });
  }

  function populateSelects(f) {
    const ys = document.getElementById("i-year");
    f.years.filter(function (y) { return y >= 2022; }).forEach(function (y) { // 2021은 전년 비교 불가
      const o = document.createElement("option"); o.value = y; o.textContent = y + "년";
      if (y === f.latest_year) o.selected = true;
      ys.appendChild(o);
    });
    const is = document.getElementById("i-industry");
    f.industries.forEach(function (i) {
      const o = document.createElement("option"); o.value = i.code; o.textContent = i.code + " · " + i.short; is.appendChild(o);
    });
  }

  function readURL() {
    const p = new URLSearchParams(location.search);
    if (p.get("year")) state.year = Number(p.get("year"));
    if (p.get("industry")) state.industry = p.get("industry");
    if (p.get("metric")) state.metric = p.get("metric");
    document.getElementById("i-year").value = String(state.year);
    document.getElementById("i-industry").value = state.industry;
    document.querySelectorAll("#i-metric-pills button").forEach(function (b) {
      b.classList.toggle("on", b.dataset.metric === state.metric);
    });
  }

  function syncURL() {
    const p = new URLSearchParams();
    p.set("year", state.year); p.set("industry", state.industry);
    if (state.metric !== "establishments") p.set("metric", state.metric);
    history.replaceState(null, "", "?" + p.toString());
  }

  function bindEvents() {
    document.getElementById("i-year").addEventListener("change", function (e) { state.year = Number(e.target.value); load(); });
    document.getElementById("i-industry").addEventListener("change", function (e) { state.industry = e.target.value; load(); });
    document.querySelectorAll("#i-metric-pills button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.metric = b.dataset.metric;
        document.querySelectorAll("#i-metric-pills button").forEach(function (x) { x.classList.toggle("on", x === b); });
        renderTrend();
        renderSummary();
        syncURL();
      });
    });
    document.getElementById("t-search").addEventListener("input", SBI.debounce(function (e) { state.q = e.target.value.trim(); renderTable(); }, 120));
    document.getElementById("t-sort").addEventListener("change", function (e) { state.sort = e.target.value; renderTable(); });
  }

  function load() {
    const q = new URLSearchParams({ year: state.year, industry: state.industry, metric: state.metric });
    document.querySelector(".grid-industries-top").classList.add("loading");
    SBI.getJSON("/api/industries/?" + q.toString()).then(function (data) {
      DATA = data;
      document.querySelector(".grid-industries-top").classList.remove("loading");
      if (!DATA.selected_industry) {
        state.industry = "Q";
        document.getElementById("i-industry").value = "Q";
        return load();
      }
      syncURL();
      renderTrend();
      renderSummary();
      renderQuadrant();
      renderTable();
    });
  }

  function selectIndustry(code) {
    state.industry = code;
    document.getElementById("i-industry").value = code;
    load();
  }

  function fmtLevel(v) {
    if (v >= 10000) return (v / 10000).toFixed(v % 10000 === 0 ? 0 : 1) + "만";
    return SBI.fmtInt(Math.round(v));
  }
  function levelUnit(metric) { return metric === "establishments" ? "개" : "명"; }

  // ---------------- 이중축 추이 + 전망 ----------------
  function renderTrend() {
    const ind = DATA.selected_industry;
    if (!ind) return;
    const metric = state.metric;
    const levelKey = metric;
    const gKey = metric === "establishments" ? "est_growth" : "wrk_growth";
    const series = ind.series;
    const W = 830, H = 306;
    const m = { top: 28, right: 58, bottom: 26, left: 58 };
    const svg = d3.select("#trend-chart");
    svg.selectAll("*").remove();
    const wrap = document.getElementById("trend-tip").parentElement;

    const x = d3.scalePoint().domain(series.map(function (d) { return d.year; })).range([m.left, W - m.right]);
    const maxL = d3.max(series, function (d) { return d[levelKey]; }) || 1;
    const yL = d3.scaleLinear().domain([0, maxL * 1.15]).nice().range([H - m.bottom, m.top]);
    const gvals = series.map(function (d) { return d[gKey]; }).filter(function (v) { return v !== null && v !== undefined && !isNaN(v); });
    const gspan = Math.max(1, Math.abs(d3.max(gvals) || 0), Math.abs(d3.min(gvals) || 0)) * 1.45;
    const yR = d3.scaleLinear().domain([-gspan, gspan]).nice().range([H - m.bottom, m.top]);

    // 전망 음영
    const x0 = (x(2024) + x(2025)) / 2;
    svg.append("rect").attr("x", x0).attr("y", m.top - 6).attr("width", W - m.right + 34 - x0)
      .attr("height", H - m.top - m.bottom + 6).attr("rx", 9).attr("fill", "#eaf1f9");
    svg.append("text").attr("x", (x0 + W - m.right + 6) / 2).attr("y", m.top + 8).attr("text-anchor", "middle")
      .attr("class", "forecast-note").text("전망(추세 기반 추정)");

    // 가로 그리드 (좌축)
    const gridG = svg.append("g").attr("class", "grid");
    yL.ticks(5).forEach(function (t) {
      gridG.append("line").attr("x1", m.left).attr("x2", W - m.right).attr("y1", yL(t)).attr("y2", yL(t)).attr("stroke", "#e8eef5");
    });

    // 축
    svg.append("g").attr("class", "axis").attr("transform", "translate(" + (m.left - 6) + ",0)")
      .call(d3.axisLeft(yL).ticks(5).tickFormat(fmtLevel).tickSize(0));
    svg.selectAll(".axis .domain").remove();
    const axR = svg.append("g").attr("class", "axis axis-right").attr("transform", "translate(" + (W - m.right) + ",0)")
      .call(d3.axisRight(yR).ticks(5).tickFormat(function (d) { return (d >= 0 ? "+" : "") + d.toFixed(0) + "%"; }).tickSize(0));
    axR.selectAll("text").attr("fill", "#b51d4c").attr("font-weight", 700);
    axR.selectAll(".domain").remove();
    const axX = svg.append("g").attr("class", "axis").attr("transform", "translate(0," + (H - m.bottom) + ")")
      .call(d3.axisBottom(x).tickSize(0).tickPadding(8));
    axX.selectAll(".domain").remove();
    axX.selectAll("text").attr("font-size", 10.5).attr("fill", function (d) { return d >= 2025 ? "#4a5f7c" : "#64748b"; });

    // 좌축 라벨 (단위)
    svg.append("text").attr("x", 6).attr("y", m.top - 8).attr("font-size", 10).attr("fill", "#0b2c52").attr("font-weight", 800)
      .text(metric === "establishments" ? "사업체 수(개)" : "종사자 수(명)");
    svg.append("text").attr("x", W - 6).attr("y", m.top - 8).attr("font-size", 10).attr("fill", "#b51d4c").attr("font-weight", 800)
      .attr("text-anchor", "end").text("증감률(%)");

    // 규모 라인 (실측 + 전망)
    const lineL = d3.line().x(function (d) { return x(d.year); }).y(function (d) { return yL(d[levelKey]); }).curve(d3.curveMonotoneX);
    const actual = series.filter(function (d) { return !d.forecast; });
    const from2024 = series.filter(function (d) { return d.year >= 2024; });
    svg.append("path").datum(actual).attr("d", lineL).attr("fill", "none").attr("stroke", SBI.NAVY).attr("stroke-width", 2.4);
    svg.append("path").datum(from2024).attr("d", lineL).attr("fill", "none").attr("stroke", SBI.NAVY).attr("stroke-width", 2.2)
      .attr("opacity", 0.88);

    // 증감률 라인 (우축, 레드 점선)
    const lineG = d3.line().defined(function (d) { return d[gKey] !== null && d[gKey] !== undefined; })
      .x(function (d) { return x(d.year); }).y(function (d) { return yR(d[gKey]); }).curve(d3.curveMonotoneX);
    svg.append("path").datum(series).attr("d", lineG).attr("fill", "none").attr("stroke", SBI.CRIMSON)
      .attr("stroke-width", 1.8).attr("stroke-dasharray", "5 4");

    // 데이터 포인트
    svg.selectAll(".lv-dot").data(series).join("circle")
      .attr("cx", function (d) { return x(d.year); }).attr("cy", function (d) { return yL(d[levelKey]); })
      .attr("r", function (d) { return d.forecast ? 3 : 3.8; })
      .attr("fill", function (d) { return d.forecast ? "#ffffff" : SBI.NAVY; })
      .attr("stroke", SBI.NAVY).attr("stroke-width", 1.6);

    // 2024 / 2025 경계 점선
    svg.append("line").attr("x1", x0).attr("x2", x0).attr("y1", m.top - 6).attr("y2", H - m.bottom)
      .attr("stroke", "#9fb4cb").attr("stroke-dasharray", "3 3").attr("stroke-width", 1);

    // 호버 가이드 + 강조 링
    const guide = svg.append("line").attr("y1", m.top - 6).attr("y2", H - m.bottom).attr("stroke", "#0b2c52")
      .attr("stroke-width", 1).attr("stroke-dasharray", "2 3").attr("opacity", 0.45);
    const ring = svg.append("circle").attr("r", 7.5).attr("fill", "none").attr("stroke", SBI.NAVY).attr("stroke-width", 2);
    const ringG = svg.append("circle").attr("r", 4).attr("fill", "none").attr("stroke", SBI.CRIMSON).attr("stroke-width", 1.6);

    const tip = document.getElementById("trend-tip");
    let hoverIdx = 3; // 기본 고정: 최신 실측연도(2024)
    const years = series.map(function (d) { return d.year; });

    function callout(idx) {
      const d = series[idx];
      guide.attr("x1", x(d.year)).attr("x2", x(d.year)).attr("opacity", 0.45);
      ring.attr("cx", x(d.year)).attr("cy", yL(d[levelKey])).style("display", null);
      if (d[gKey] !== null && d[gKey] !== undefined) {
        ringG.attr("cx", x(d.year)).attr("cy", yR(d[gKey])).style("display", null);
      } else { ringG.style("display", "none"); }
      const html = "<b>" + d.year + "년" + (d.forecast ? ' <span class="muted">· 전망</span>' : ' <span class="muted">· 실측</span>') + "</b>" +
        '<div class="ct-row"><span>' + (metric === "establishments" ? "사업체 수" : "종사자 수") + "</span>" +
        '<span style="font-weight:800;color:#0b2c52">' + SBI.fmtInt(Math.round(d[levelKey])) + levelUnit(metric) + "</span></div>" +
        '<div class="ct-row"><span>증감률</span><span style="font-weight:800;color:#b51d4c">' +
        (d[gKey] === null || d[gKey] === undefined ? "—" : SBI.pct(d[gKey])) + "</span></div>";
      tip.innerHTML = html;
      tip.style.opacity = 1;
      const rect = svg.node().getBoundingClientRect();
      const wrapRect = wrap.getBoundingClientRect();
      const px = (x(d.year) / W) * rect.width + (rect.left - wrapRect.left);
      const py = (yL(d[levelKey]) / H) * rect.height + (rect.top - wrapRect.top);
      const tw = tip.offsetWidth || 130, th = tip.offsetHeight || 58;
      let left = px + 16, top = py - th - 16;
      if (left + tw > wrap.clientWidth - 4) left = px - tw - 16;
      if (top < 2) top = py + 14;
      tip.style.left = left + "px";
      tip.style.top = top + "px";
    }
    function show(idx) { hoverIdx = idx; callout(idx); }

    svg.append("rect").attr("x", m.left).attr("y", m.top - 6).attr("width", W - m.left - m.right + 20)
      .attr("height", H - m.top - m.bottom + 6).attr("fill", "transparent")
      .on("mousemove", function (event) {
        const mx = d3.pointer(event, svg.node())[0];
        let best = 0, bd = 1e9;
        years.forEach(function (y, i) { const d = Math.abs(x(y) - mx); if (d < bd) { bd = d; best = i; } });
        show(best);
      })
      .on("mouseleave", function () { show(3); });

    callout(3);
    document.getElementById("trend-title").innerHTML = ind.short + " — " + (metric === "establishments" ? "사업체 수" : "종사자 수") +
      " 추이 및 증감률 <span class='muted'>(" + DATA.year + "년 기준)</span>";
  }

  // ---------------- 선택 업종 요약 카드 ----------------
  function renderSummary() {
    const ind = DATA.selected_industry;
    const host = document.getElementById("summary-card");
    const caution = (state.year === 2024 && ["J", "H", "K", "O"].indexOf(ind.code) >= 0);
    const fc = ind.series.filter(function (d) { return d.forecast; });
    const fcLast = fc[fc.length - 1];
    const metric = state.metric;
    const fcKey = metric;
    const fcGrowth = metric === "establishments" ? fcLast.est_growth : fcLast.wrk_growth;
    const q = ind.quadrant || "동반성장";
    host.innerHTML =
      '<div class="sel-ind-title"><span class="code">' + ind.code + "</span><h2>" + ind.short + "</h2>" +
      '<span class="quad-chip q-' + q + '">' + q + "</span>" +
      (caution ? ' <span class="tag-caution" title="우편업 J→H, 사회보장보험 K→O 이동 — 2023년 기준과 함께 해석">⚠ 분류 개편 영향</span>' : "") +
      "</div>" +
      '<div class="card-sub">' + ind.name + " · " + ind.group + "</div>" +
      '<div class="summary-grid">' +
      '<div class="sum-box"><div class="lb">사업체 수 (' + DATA.year + ")</div><div class=\"vl\">" + SBI.fmtInt(ind.establishments) + "<small>개</small></div><div>" + SBI.deltaSpan(ind.est_growth) + ' <span class="muted">전년 대비</span></div></div>' +
      '<div class="sum-box"><div class="lb">종사자 수 (' + DATA.year + ")</div><div class=\"vl\">" + SBI.fmtInt(ind.workers) + "<small>명</small></div><div>" + SBI.deltaSpan(ind.wrk_growth) + ' <span class="muted">전년 대비</span></div></div>' +
      '<div class="sum-box"><div class="lb">3년 CAGR (사업체)</div><div class="vl">' + SBI.pct(ind.cagr3_est) + '</div><div class="muted">2021 → 2024 연평균</div></div>' +
      '<div class="sum-box"><div class="lb">2027E 전망 (' + (metric === "establishments" ? "사업체" : "종사자") + ')</div><div class="vl">' + SBI.man(fcLast[fcKey]) + "<small>" + levelUnit(metric) + '</small></div><div>' + SBI.deltaSpan(fcGrowth) + ' <span class="muted">2024 대비</span></div></div>' +
      "</div>" +
      '<div class="sum-note"><b>4분면</b> ' + (ind.quadrant_desc || "—") + "<br>" +
      '<b>분면 기준</b> X 사업체 증감률 ' + SBI.pct(ind.est_growth) + " · Y 종사자 증감률 " + SBI.pct(ind.wrk_growth) + "<br>" +
      '<b>전망</b> 2021~2024 실측치 단순 선형 추세 외삽(참고용 추정, 인과 예측 아님) · 평균 종사자 규모 ' +
      (ind.avg_workers_per_estab ? ind.avg_workers_per_estab.toFixed(1) : "—") + "명/사업체</div>";
  }

  // ---------------- 4분면 산점도 ----------------
  function renderQuadrant() {
    const W = 580, H = 270, m = { top: 12, right: 16, bottom: 26, left: 42 };
    const svg = d3.select("#quadrant-chart");
    svg.selectAll("*").remove();
    const wrap = document.getElementById("quad-tip").parentElement;

    // 초소규모 업종(종사자 5천 명 미만: 농림어업·광업) 제외 — 표에는 포함
    const all = DATA.industries.filter(function (d) { return d.est_growth !== null && d.wrk_growth !== null; });
    const rows = all.filter(function (d) { return d.workers >= 5000; });
    const excluded = all.length - rows.length;

    const xext = d3.extent(rows, function (d) { return d.est_growth; });
    const yext = d3.extent(rows, function (d) { return d.wrk_growth; });
    const xpad = (xext[1] - xext[0]) * 0.12 || 1, ypad = (yext[1] - yext[0]) * 0.16 || 1;
    const x = d3.scaleLinear().domain([Math.min(xext[0] - xpad, -1), Math.max(xext[1] + xpad, 1)]).range([m.left, W - m.right]);
    const y = d3.scaleLinear().domain([Math.min(yext[0] - ypad, -1), Math.max(yext[1] + ypad, 1)]).range([H - m.bottom, m.top]);

    // 분면 배경
    svg.append("rect").attr("x", x(0)).attr("y", y(0)).attr("width", Math.max(0, W - m.right - x(0))).attr("height", Math.max(0, y(0) - m.top))
      .attr("fill", "#eef4fb");
    svg.append("rect").attr("x", m.left).attr("y", y(0)).attr("width", Math.max(0, x(0) - m.left)).attr("height", Math.max(0, H - m.bottom - y(0)))
      .attr("fill", "#fdf1f4");
    svg.append("rect").attr("x", m.left).attr("y", m.top).attr("width", Math.max(0, x(0) - m.left)).attr("height", Math.max(0, y(0) - m.top))
      .attr("fill", "#f6f9fd");
    svg.append("rect").attr("x", x(0)).attr("y", y(0)).attr("width", Math.max(0, W - m.right - x(0))).attr("height", Math.max(0, H - m.bottom - y(0)))
      .attr("fill", "#fff8f1");

    // 0 기준선
    svg.append("line").attr("x1", m.left).attr("x2", W - m.right).attr("y1", y(0)).attr("y2", y(0)).attr("stroke", "#98a7bb").attr("stroke-dasharray", "3 3");
    svg.append("line").attr("x1", x(0)).attr("x2", x(0)).attr("y1", m.top).attr("y2", H - m.bottom).attr("stroke", "#98a7bb").attr("stroke-dasharray", "3 3");

    // 축
    svg.append("g").attr("class", "axis").attr("transform", "translate(0," + (H - m.bottom) + ")")
      .call(d3.axisBottom(x).ticks(5).tickFormat(function (d) { return (d > 0 ? "+" : "") + d + "%"; }).tickSize(0).tickPadding(5));
    svg.selectAll(".axis .domain").remove();
    svg.append("g").attr("class", "axis").attr("transform", "translate(" + (m.left - 4) + ",0)")
      .call(d3.axisLeft(y).ticks(5).tickFormat(function (d) { return (d > 0 ? "+" : "") + d + "%"; }).tickSize(0).tickPadding(4));
    svg.selectAll(".axis .domain").remove();
    svg.append("text").attr("x", W - m.right).attr("y", H - 3).attr("text-anchor", "end").attr("font-size", 10).attr("fill", "#64748b")
      .text("→ 사업체 증감률(%)");
    svg.append("text").attr("transform", "translate(11," + (H / 2 - 10) + ") rotate(-90)").attr("text-anchor", "middle")
      .attr("font-size", 10).attr("fill", "#64748b").text("종사자 증감률(%)");

    // 분면 라벨
    const qs = DATA.quadrants;
    svg.append("text").attr("class", "quad-label").attr("x", W - m.right - 5).attr("y", m.top + 12).attr("text-anchor", "end").attr("fill", SBI.NAVY)
      .text("동반성장 " + qs["동반성장"].count + "개");
    svg.append("text").attr("class", "quad-label").attr("x", m.left + 4).attr("y", m.top + 12).attr("fill", "#2f7ab8")
      .text("규모화 " + qs["규모화"].count + "개");
    svg.append("text").attr("class", "quad-label").attr("x", W - m.right - 5).attr("y", H - m.bottom - 18).attr("text-anchor", "end").attr("fill", "#c37a1e")
      .text("과밀경쟁 " + qs["과밀경쟁"].count + "개");
    svg.append("text").attr("class", "quad-label").attr("x", m.left + 4).attr("y", H - m.bottom - 18).attr("fill", SBI.CRIMSON)
      .text("위기주의 " + qs["위기주의"].count + "개");

    // 버블
    const rScale = d3.scaleSqrt().domain([0, d3.max(rows, function (d) { return d.workers; })]).range([3.5, 13.5]);
    const rOf = function (d) { return Math.max(3.5, rScale(d.workers)); };
    const g = svg.append("g");
    const bubbles = g.selectAll("circle").data(rows).join("circle")
      .attr("cx", function (d) { return x(d.est_growth); })
      .attr("cy", function (d) { return y(d.wrk_growth); })
      .attr("r", rOf)
      .attr("fill", function (d) { return SBI.QUAD_COLORS[d.quadrant] || SBI.NAVY; })
      .attr("fill-opacity", 0.72)
      .attr("stroke", function (d) { return d.code === state.industry ? "#0b2c52" : "#ffffff"; })
      .attr("stroke-width", function (d) { return d.code === state.industry ? 2.6 : 1.2; })
      .style("cursor", "pointer")
      .on("mousemove", function (event, d) {
        const tip = document.getElementById("quad-tip");
        const p = d3.pointer(event, wrap);
        SBI.showTip(tip, "<b>" + d.short + " <span class='muted'>" + d.code + "</span></b>" +
          '<div class="ct-row"><span>사업체 수</span><span>' + SBI.fmtInt(d.establishments) + "개</span></div>" +
          '<div class="ct-row"><span>사업체 증감률</span><span style="font-weight:800;color:' + (d.est_growth >= 0 ? "#1b6fd1" : "#d02b3f") + '">' + SBI.pct(d.est_growth) + "</span></div>" +
          '<div class="ct-row"><span>종사자 수</span><span>' + SBI.fmtInt(d.workers) + "명</span></div>" +
          '<div class="ct-row"><span>종사자 증감률</span><span style="font-weight:800;color:' + (d.wrk_growth >= 0 ? "#1b6fd1" : "#d02b3f") + '">' + SBI.pct(d.wrk_growth) + "</span></div>" +
          '<div class="ct-row"><span>분면</span><span>' + d.quadrant + "</span></div>", p[0], p[1], wrap);
      })
      .on("mouseleave", function () { SBI.hideTip(document.getElementById("quad-tip")); })
      .on("click", function (event, d) { selectIndustry(d.code); });

    // 라벨 (충돌 회피: 버블·기배치 라벨 장애물을 피해 후보 위치 중 최적 선택 + 필요 시 리더선)
    const placed = [];
    const obstacles = rows.map(function (d) {
      const r = rOf(d) * 0.92;
      return { x: x(d.est_growth) - r, y: y(d.wrk_growth) - r, w: 2 * r, h: 2 * r, own: d.code };
    });
    function hitArea(box, list) {
      let area = 0;
      list.forEach(function (p) {
        const ix = Math.min(box.x + box.w, p.x + p.w) - Math.max(box.x, p.x);
        const iy = Math.min(box.y + box.h, p.y + p.h) - Math.max(box.y, p.y);
        if (ix > 0 && iy > 0) area += ix * iy;
      });
      return area;
    }
    rows.slice().sort(function (a, b) { return b.workers - a.workers; }).forEach(function (d) {
      const cx = x(d.est_growth), cy = y(d.wrk_growth), r = rOf(d);
      const w = d.short.length * 8.8 + 4, h = 11;
      const cands = [];
      [r + 3, r + 11, r + 21, r + 33].forEach(function (dist, di) {
        for (let a = 0; a < 12; a++) {
          const ang = (a * 30 - 90) * Math.PI / 180; // -90°(위)부터 30° 간격
          const cos = Math.cos(ang), sin = Math.sin(ang);
          const px = cx + dist * cos, py = cy + dist * sin;
          const anchor = cos > 0.35 ? "start" : (cos < -0.35 ? "end" : "middle");
          cands.push({ px: px, py: py, anchor: anchor, dist: dist, di: di });
        }
      });
      let best = null, bestScore = 1e9;
      for (let ci = 0; ci < cands.length; ci++) {
        const c = cands[ci];
        const dyOff = c.anchor === "middle" ? (c.py < cy ? 0 : 9) : 3;
        const left = c.anchor === "start" ? c.px : (c.anchor === "end" ? c.px - w : c.px - w / 2);
        const box = { x: left, y: c.py + dyOff - h + 1, w: w, h: h };
        const inBounds = box.x >= 2 && box.x + box.w <= W - m.right && box.y >= 2 && box.y + box.h <= H - m.bottom - 4;
        const otherObs = obstacles.filter(function (o) { return o.own !== d.code; });
        const score = hitArea(box, otherObs) * 3 + hitArea(box, placed) * 2.4 + c.di * 7 + (inBounds ? 0 : 8000);
        if (score < bestScore) { bestScore = score; best = { c: c, box: box, dy: dyOff }; }
        if (score < 1) break;
      }
      placed.push(best.box);
      const bc = best.c;
      // 리더선: 가까운 후보가 아니면 버블 가장자리 → 라벨 앵커로 얇은 선
      if (bc.di >= 1) {
        const vx = bc.px - cx, vy = bc.py - cy;
        const len = Math.sqrt(vx * vx + vy * vy) || 1;
        svg.append("line")
          .attr("x1", cx + vx / len * (r + 1)).attr("y1", cy + vy / len * (r + 1))
          .attr("x2", bc.px).attr("y2", bc.py + (bc.anchor === "middle" ? (bc.py < cy ? -1 : 7) : 0))
          .attr("stroke", d.code === state.industry ? "#0b2c52" : "#9aa9bb").attr("stroke-width", d.code === state.industry ? 1 : 0.7)
          .attr("stroke-dasharray", "1.5 1.5");
      }
      svg.append("text").attr("class", "bubble-label").attr("x", bc.px).attr("y", bc.py + best.dy).attr("text-anchor", bc.anchor)
        .attr("font-weight", d.code === state.industry ? 800 : 600)
        .attr("fill", d.code === state.industry ? "#0b2c52" : "#33445a")
        .text(d.short);
    });

    svg.append("text").attr("x", m.left + 4).attr("y", H - 3).attr("font-size", 9).attr("fill", "#8a98ab")
      .text("종사자 5천 명 미만 " + excluded + "개 업종(농림어업·광업)은 표시 제외");
  }

  // ---------------- 업종 표 ----------------
  function renderTable() {
    const tbl = document.getElementById("ind-table");
    const rows = DATA.industries.filter(function (d) {
      if (!state.q) return true;
      const q = state.q.toLowerCase();
      return d.short.toLowerCase().indexOf(q) >= 0 || d.name.toLowerCase().indexOf(q) >= 0 || d.code.toLowerCase() === q;
    }).slice();
    const key = state.sort;
    rows.sort(function (a, b) {
      if (key === "name") return a.short.localeCompare(b.short, "ko");
      const av = a[key], bv = b[key];
      if (av === null || av === undefined) return 1;
      if (bv === null || bv === undefined) return -1;
      return bv - av;
    });
    const isCur = state.year === 2024;
    let html = "<thead><tr><th>업종</th><th>사업체 수</th><th>증감률</th><th>종사자 수</th><th>증감률</th><th>3년 CAGR</th><th>분면</th></tr></thead><tbody>";
    rows.forEach(function (d) {
      const caution = isCur && ["J", "H", "K", "O"].indexOf(d.code) >= 0;
      html += '<tr data-code="' + d.code + '" class="' + (d.code === state.industry ? "sel" : "") + '">' +
        "<td><b>" + d.code + "</b> " + d.short + (caution ? ' <span class="tag-caution" title="분류 개편 영향 업종">⚠</span>' : "") + "</td>" +
        "<td>" + SBI.fmtInt(d.establishments) + "</td>" +
        '<td class="' + (d.est_growth >= 0 ? "pos-t" : "neg-t") + '">' + SBI.pct(d.est_growth) + "</td>" +
        "<td>" + SBI.fmtInt(d.workers) + "</td>" +
        '<td class="' + (d.wrk_growth >= 0 ? "pos-t" : "neg-t") + '">' + SBI.pct(d.wrk_growth) + "</td>" +
        "<td>" + SBI.pct(d.cagr3_est) + "</td>" +
        '<td><span class="quad-chip q-' + d.quadrant + '">' + (d.quadrant || "—") + "</span></td></tr>";
    });
    html += "</tbody>";
    tbl.innerHTML = html;
    tbl.querySelectorAll("tbody tr").forEach(function (tr) {
      tr.addEventListener("click", function () { selectIndustry(tr.dataset.code); });
    });
  }

  init();
})();
