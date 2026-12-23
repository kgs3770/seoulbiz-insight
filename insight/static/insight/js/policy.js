/* SeoulBiz Insight — ④ 기업지원 정책 제안 (성장 vs 지원 필요 비교 + 복합 지표 + 정책 방향 카드) */
(function () {
  const state = { year: 2024, view: "chart" };
  let OPTIONS = null, DATA = null;

  function init() {
    SBI.getJSON("/api/filters/").then(function (f) {
      OPTIONS = f;
      const ys = document.getElementById("p-year");
      f.years.filter(function (y) { return y >= 2022; }).forEach(function (y) {
        const o = document.createElement("option"); o.value = y; o.textContent = y + "년";
        if (y === f.latest_year) o.selected = true;
        ys.appendChild(o);
      });
      const p = new URLSearchParams(location.search);
      if (p.get("year")) state.year = Number(p.get("year"));
      ys.value = String(state.year);
      bindEvents();
      load();
    });
  }

  function bindEvents() {
    document.getElementById("p-year").addEventListener("change", function (e) {
      state.year = Number(e.target.value);
      history.replaceState(null, "", "?year=" + state.year);
      load();
    });
    document.querySelectorAll("#p-view button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.view = b.dataset.view;
        document.querySelectorAll("#p-view button").forEach(function (x) { x.classList.toggle("on", x === b); });
        document.getElementById("p-bars").style.display = state.view === "chart" ? "" : "none";
        document.getElementById("p-bars-table").style.display = state.view === "table" ? "" : "none";
      });
    });
  }

  function load() {
    SBI.getJSON("/api/policy/?year=" + state.year).then(function (data) {
      DATA = data;
      renderAll();
    });
  }

  function renderAll() {
    document.getElementById("p-flagged").innerHTML =
      " · " + DATA.year + "년 <b>" + DATA.flagged_count + "</b>개 셀 / 전체 " + DATA.total_cells + "개 셀";
    renderBars();
    renderBarsTable();
    renderWeights();
    renderRiskTable();
    renderDirections();
  }

  function renderBars() {
    const host = document.getElementById("p-bars");
    const g = DATA.growth_bars, s = DATA.support_bars;
    const gMax = d3.max(g, function (d) { return Math.abs(d.value); }) || 1;
    const leftRows = g.map(function (d) {
      const w = Math.max(2, Math.abs(d.value) / gMax * 100);
      return '<div class="pbar-row" title="' + d.label + " — " + d.sub + (d.caution ? " · ⚠ 제11차 분류 개편 영향 업종" : "") + '">' +
        '<span class="pbar-name">' + d.label + (d.caution ? ' <span class="tag-caution">⚠</span>' : "") + '</span>' +
        '<span class="pbar-track"><span class="pbar-bar" style="width:' + w.toFixed(1) + '%"></span></span>' +
        '<span class="pbar-val">' + SBI.pct(d.value) + '</span>' +
        '<span class="pbar-sub">' + d.sub + "</span></div>";
    }).join("");
    const rightRows = s.map(function (d) {
      const w = Math.max(2, d.value);
      return '<div class="pbar-row" title="' + d.label + " — " + d.sub + '">' +
        '<span class="pbar-name">' + d.label + '</span>' +
        '<span class="pbar-track"><span class="pbar-bar" style="width:' + w.toFixed(1) + '%"></span></span>' +
        '<span class="pbar-val">' + d.value.toFixed(1) + '점</span>' +
        '<span class="pbar-sub">' + d.sub + "</span></div>";
    }).join("");
    host.innerHTML =
      '<div class="pbar-col navy"><div class="pbar-title navy">서울 성장 상위 업종 <span class="unit">사업체 증감률(%) · 전년 대비</span></div><div class="pbar-rows">' + leftRows + "</div></div>" +
      '<div class="pbar-col crimson"><div class="pbar-title crimson">지원 필요 상위 구×업종 <span class="unit">복합 지원 필요 지수(0~100점)</span></div><div class="pbar-rows">' + rightRows + "</div></div>";
  }

  function renderBarsTable() {
    const tbl = document.getElementById("p-table");
    let html = "<thead><tr><th>구분</th><th>대상</th><th>값</th><th>보조 지표</th><th>지원 방향</th></tr></thead><tbody>";
    DATA.growth_bars.forEach(function (d) {
      html += "<tr><td>성장 상위 업종</td><td><b>" + d.label + "</b></td><td class=\"pos-t\">" + SBI.pct(d.value) + "</td><td>" + d.sub + "</td><td>성장 지원</td></tr>";
    });
    DATA.support_bars.forEach(function (d) {
      html += "<tr><td>지원 필요 상위</td><td><b>" + d.label + "</b></td><td class=\"neg-t\">" + d.value.toFixed(1) + "점</td><td>" + d.sub + "</td><td>" + d.direction + "</td></tr>";
    });
    html += "</tbody>";
    tbl.innerHTML = html;
  }

  function renderWeights() {
    const host = document.getElementById("p-weights");
    const maxW = d3.max(DATA.weights, function (w) { return w.weight; }) || 1;
    host.innerHTML = DATA.weights.map(function (w) {
      return '<div class="weight-row"><span class="weight-name">' + w.key + '</span>' +
        '<span class="weight-track"><span class="weight-bar" style="width:' + (w.weight / maxW * 100).toFixed(0) + '%"></span></span>' +
        '<span class="weight-val">' + w.weight.toFixed(2) + '</span></div>' +
        '<div class="weight-desc" style="margin:-2px 0 5px 0">' + w.direction + " — " + w.desc + "</div>";
    }).join("");
    document.getElementById("p-method").innerHTML =
      "<b>고위험 모니터링</b> = 사업체·종사자 <b>모두 감소</b> AND 지수 ≥ " + DATA.flag_threshold +
      " AND 종사자 1,000명 이상. 작은 셀은 서울 동일 업종 성장률로 축소 보정. " +
      "사업체 감소만으로는 플래그가 켜지지 않습니다.";
  }

  function renderRiskTable() {
    const tbl = document.getElementById("p-risk-table");
    const rows = DATA.flagged_cells.slice(0, 18);
    document.getElementById("p-flag-sub").textContent = "· 상위 " + rows.length + "개 / " + DATA.flagged_count + "개";
    let html = "<thead><tr><th>#</th><th>자치구 · 업종</th><th>사업체</th><th>종사자</th><th>LQ</th><th>종사자 수</th><th>지원 필요 지수</th><th>방향</th></tr></thead><tbody>";
    rows.forEach(function (c) {
      const caution = DATA.year === 2024 && ["J", "H", "K", "O"].indexOf(c.industry_code) >= 0;
      html += '<tr title="' + c.reason + '">' +
        "<td>" + c.rank + "</td>" +
        "<td><b>" + c.district + "</b> " + c.short + (caution ? ' <span class="tag-caution">⚠</span>' : "") + "</td>" +
        '<td class="' + (c.est_growth >= 0 ? "pos-t" : "neg-t") + '">' + SBI.pct(c.est_growth) + "</td>" +
        '<td class="' + (c.wrk_growth >= 0 ? "pos-t" : "neg-t") + '">' + SBI.pct(c.wrk_growth) + "</td>" +
        "<td>" + c.lq_wrk.toFixed(2) + "</td>" +
        "<td>" + SBI.fmtInt(Math.round(c.workers)) + "</td>" +
        '<td><span style="display:inline-block;width:54px;height:8px;background:#eef2f7;border-radius:2px;vertical-align:middle;margin-right:4px;overflow:hidden"><span style="display:block;height:100%;width:' + c.support_index.toFixed(0) + '%;background:#b51d4c"></span></span><b>' + c.support_index.toFixed(1) + "</b></td>" +
        '<td>' + c.direction + "</td></tr>";
    });
    html += "</tbody>";
    tbl.innerHTML = html;
  }

  function renderDirections() {
    const host = document.getElementById("p-dirs");
    host.innerHTML = DATA.direction_cards.map(function (d) {
      const targets = d.targets.slice(0, 2).map(function (t) {
        return "<b>" + t.district + " " + t.short + "</b> (" + t.support_index.toFixed(0) + ")";
      }).join(", ");
      return '<div class="dir-card">' +
        '<div class="dc-head"><span>' + d.icon + "</span><span>" + d.title + '</span><span class="dc-count">' + d.count + "개 셀</span></div>" +
        '<div class="dc-desc">' + d.desc + "</div>" +
        '<div class="dc-target">대상: ' + targets + "</div></div>";
    }).join("");
  }

  init();
})();
