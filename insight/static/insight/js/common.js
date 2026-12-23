/* SeoulBiz Insight 공통 유틸리티 */
window.SBI = (function () {
  const NAVY = "#0b2c52";
  const NAVY_2 = "#1c4a7e";
  const NAVY_3 = "#3f6c9e";
  const CRIMSON = "#b51d4c";
  const ORANGE = "#d9762b";
  const WARM5 = ["#fdf2e9", "#fadfc6", "#f4bc8c", "#dd7f33", "#7a3408"];
  const QUAD_COLORS = { "동반성장": NAVY, "규모화": "#2f7ab8", "과밀경쟁": "#d98a2b", "위기주의": CRIMSON };
  const GROUP_COLORS = ["#0b2c52", "#1f4e79", "#3a78b5", "#f2a35e", "#b51d4c", "#8d7560"];

  // 한강 중심선(개략) — 서해 방향 → 강동 방향
  const RIVER = [
    [126.826, 37.598], [126.852, 37.580], [126.876, 37.561], [126.905, 37.542],
    [126.922, 37.535], [126.938, 37.529], [126.946, 37.520], [126.960, 37.515],
    [126.982, 37.510], [127.000, 37.512], [127.010, 37.527], [127.030, 37.530],
    [127.052, 37.522], [127.075, 37.517], [127.095, 37.527], [127.112, 37.540],
    [127.132, 37.553], [127.148, 37.562]
  ];

  const fmtInt = d3.format(",");
  const fmt1 = d3.format(",.1f");

  function pct(v, nd) {
    nd = nd === undefined ? 1 : nd;
    if (v === null || v === undefined || isNaN(v)) return "—";
    return (v >= 0 ? "+" : "") + Number(v).toFixed(nd) + "%";
  }
  function pctClass(v) {
    if (v === null || v === undefined || isNaN(v)) return "flat";
    return v > 0 ? "pos" : (v < 0 ? "neg" : "flat");
  }
  function man(v, nd) {
    nd = nd === undefined ? 1 : nd;
    if (v === null || v === undefined || isNaN(v)) return "—";
    const a = Math.abs(v);
    if (a >= 10000) {
      const s = (v / 10000).toFixed(nd).replace(/\.0+$/, "");
      return s + "만";
    }
    return fmtInt(Math.round(v));
  }
  function deltaSpan(v, nd) {
    return '<span class="delta ' + pctClass(v) + '">' + pct(v, nd) + "</span>";
  }
  async function getJSON(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error("HTTP " + r.status + " " + url);
    return r.json();
  }
  function debounce(fn, ms) {
    let t;
    return function () {
      const args = arguments;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(null, args); }, ms || 150);
    };
  }
  function showTip(tipEl, html, x, y, wrapEl) {
    const wrap = wrapEl || tipEl.parentElement;
    tipEl.innerHTML = html;
    tipEl.style.opacity = 1;
    const w = tipEl.offsetWidth || 160, h = tipEl.offsetHeight || 60;
    const W = wrap.clientWidth, H = wrap.clientHeight;
    let nx = x + 14, ny = y + 12;
    if (nx + w > W - 4) nx = x - w - 12;
    if (ny + h > H - 4) ny = y - h - 10;
    tipEl.style.left = Math.max(2, nx) + "px";
    tipEl.style.top = Math.max(2, ny) + "px";
  }
  function hideTip(tipEl) { tipEl.style.opacity = 0; }

  // 5단계 단계구분 색상 — 값 배열과 기준값(breaks 4개)을 받아 배정
  function quantileBreaks(values, n) {
    const clean = values.filter(function (v) { return v !== null && v !== undefined && !isNaN(v); }).slice().sort(function (a, b) { return a - b; });
    const breaks = [];
    for (let i = 1; i < n; i++) {
      breaks.push(d3.quantile(clean, i / n));
    }
    return breaks;
  }
  function classIndex(v, breaks) {
    if (v === null || v === undefined || isNaN(v)) return 0;
    for (let i = 0; i < breaks.length; i++) {
      if (v < breaks[i]) return i;
    }
    return breaks.length;
  }
  function legendLabels(breaks, fmt) {
    const out = [];
    for (let i = 0; i <= breaks.length; i++) {
      if (i === 0) out.push(fmt(breaks[0]) + " 미만");
      else if (i === breaks.length) out.push(fmt(breaks[breaks.length - 1]) + " 이상");
      else out.push(fmt(breaks[i - 1]) + " ~ " + fmt(breaks[i]) + " 미만");
    }
    return out;
  }
  // SVG 계급 범례 (좌상단 테두리 박스)
  function drawLegend(parent, opt) {
    // opt: x, y, title, breaks, colors, fmt
    const g = parent.append("g").attr("class", "map-legend");
    const rowH = 15, padTop = 24, wBox = opt.width || 190;
    const hBox = padTop + opt.breaks.length * rowH + opt.breaks.length * rowH + 12;
    const n = opt.breaks.length + 1;
    const boxH = padTop + n * rowH + 8;
    g.append("rect").attr("x", opt.x).attr("y", opt.y).attr("width", wBox).attr("height", boxH)
      .attr("fill", "rgba(255,255,255,.96)").attr("stroke", "#1d2a3a").attr("stroke-width", 1.6).attr("rx", 2);
    g.append("text").attr("x", opt.x + 8).attr("y", opt.y + 16).attr("font-size", 11).attr("font-weight", 800)
      .attr("fill", "#1d2a3a").text(opt.title);
    const labels = legendLabels(opt.breaks, opt.fmt);
    for (let i = 0; i < n; i++) {
      const yy = opt.y + padTop + i * rowH;
      g.append("rect").attr("x", opt.x + 8).attr("y", yy).attr("width", 22).attr("height", 12)
        .attr("fill", opt.colors[i]).attr("stroke", "#8a98ab").attr("stroke-width", 0.7);
      g.append("text").attr("x", opt.x + 36).attr("y", yy + 10).attr("font-size", 9.5).attr("fill", "#1d2a3a")
        .text(labels[i]);
    }
    return g;
  }

  // 단계구분도 그리기 (overview 지도와 상권 탭에서 공용)
  function drawChoropleth(svgSel, geo, opt) {
    const W = opt.width || 980, H = opt.height || 540;
    const svg = d3.select(svgSel);
    svg.selectAll("*").remove();
    const projection = d3.geoMercator().fitExtent([[26, 18], [W - 24, H - 14]], geo);
    const path = d3.geoPath(projection);

    // 1) 지역 폴리곤
    const regions = svg.append("g").attr("class", "regions");
    const regionPaths = regions.selectAll("path").data(geo.features).join("path")
      .attr("class", "district-path")
      .attr("d", path)
      .attr("stroke", "#ffffff").attr("stroke-width", 1.2)
      .attr("fill", function (f) { return opt.fill(f); })
      .style("cursor", opt.onClick ? "pointer" : "default");
    if (opt.onOver) {
      regionPaths.on("mousemove", opt.onOver).on("mouseleave", opt.onOut).on("click", opt.onClick);
    }
    // 2) 한강 밴드 (지역 위에 반투명으로)
    if (opt.river !== false) {
      const line = d3.line().curve(d3.curveCatmullRom.alpha(0.5))(RIVER.map(function (c) { return projection(c); }));
      svg.append("path").attr("d", line).attr("fill", "none").attr("stroke", "#bfe0f5")
        .attr("stroke-width", 21).attr("stroke-linecap", "round").attr("stroke-linejoin", "round").attr("opacity", 0.9);
      svg.append("path").attr("d", line).attr("fill", "none").attr("stroke", "#8cc0e6")
        .attr("stroke-width", 13).attr("stroke-linecap", "round").attr("stroke-linejoin", "round").attr("opacity", 0.92);
    }
    // 3) 라벨 그룹
    const labels = svg.append("g").attr("class", "map-labels");
    return { svg: svg, projection: projection, path: path, regions: regionPaths, labels: labels };
  }

  return {
    NAVY: NAVY, NAVY_2: NAVY_2, NAVY_3: NAVY_3, CRIMSON: CRIMSON, ORANGE: ORANGE,
    WARM5: WARM5, QUAD_COLORS: QUAD_COLORS, GROUP_COLORS: GROUP_COLORS, RIVER: RIVER,
    fmtInt: fmtInt, fmt1: fmt1, pct: pct, pctClass: pctClass, man: man, deltaSpan: deltaSpan,
    getJSON: getJSON, debounce: debounce, showTip: showTip, hideTip: hideTip,
    quantileBreaks: quantileBreaks, classIndex: classIndex, legendLabels: legendLabels,
    drawLegend: drawLegend, drawChoropleth: drawChoropleth
  };
})();
