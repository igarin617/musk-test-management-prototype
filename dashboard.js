"use strict";

const dayMs = 86400000;
const dayNumber = (day) => Date.parse(day + "T00:00:00Z") / dayMs;
const dayString = (number) => new Date(number * dayMs).toISOString().slice(0, 10);
const percentage = (part, total) => total ? (100 * part / total).toFixed(1) + "%" : "—";
const major = (defect) => ["重大", "Critical", "critical", "S1"].includes(defect.severity);
const key = (item) => JSON.stringify([item.team, item.phase]);

function summarize(data, from, to, team, phase) {
  const inRange = (date) => Boolean(date && from <= date && date <= to);
  const match = (item) => (!team || item.team === team) && (!phase || item.phase === phase);
  const tests = data.tests.filter(match);
  const plans = (data.plans || []).filter(match);
  const faults = data.defects.filter(match);
  const planned = tests.filter((test) => inRange(test.planned));
  const executed = tests.filter((test) => inRange(test.actual));
  const achieved = planned.filter((test) => test.actual && test.actual <= to);
  const opened = faults.filter((fault) => inRange(fault.opened));
  const unresolved = faults.filter((fault) => fault.opened <= to && (!fault.closed || fault.closed > to));
  const attention = unresolved.filter((fault) => major(fault) || (fault.due && fault.due < to));
  attention.sort((a, b) => Number(major(b)) - Number(major(a)) || (a.due || "9999").localeCompare(b.due || "9999"));
  const groups = new Map();
  for (const item of [...tests, ...plans, ...faults]) {
    if (!groups.has(key(item))) {
      groups.set(key(item), { team: item.team, phase: item.phase, plan: 0, actual: 0, met: 0, failed: 0, major: 0 });
    }
  }
  for (const test of planned) groups.get(key(test)).plan++;
  for (const test of achieved) groups.get(key(test)).met++;
  for (const test of executed) {
    groups.get(key(test)).actual++;
    if (test.result === "NG") groups.get(key(test)).failed++;
  }
  const majorOpen = unresolved.filter(major);
  for (const fault of majorOpen) groups.get(key(fault)).major++;
  const assessments = new Map((data.assessments || []).filter((row) => row.date === to).map((row) => [key(row), row]));
  const rows = [...groups.values()].sort((a, b) => key(a).localeCompare(key(b), "ja"));
  for (const row of rows) row.assessment = assessments.get(key(row)) || null;

  const start = dayNumber(from);
  const end = dayNumber(to);
  const buckets = new Map();
  function add(day, series, value = 1) {
    if (!buckets.has(day)) buckets.set(day, [0, 0, 0]);
    buckets.get(day)[series] += value;
  }
  if (!data.planMode) for (const test of planned) add(test.planned, 1);
  for (const test of executed) add(test.actual, 2);
  if (data.planMode) {
    for (const row of plans.filter((item) => inRange(item.date))) {
      add(row.date, 0, row.baseline);
      add(row.date, 1, row.current);
    }
  }
  const totals = [0, 0, 0];
  const trend = [];
  for (let i = start; i <= end; i++) {
    const date = dayString(i);
    const increments = buckets.get(date) || [0, 0, 0];
    increments.forEach((value, index) => { totals[index] += value; });
    trend.push({ date, baseline: totals[0], target: totals[1], actual: totals[2] });
  }
  return {
    from, to, team, phase, planned: planned.length, executed: executed.length,
    achieved: achieved.length, opened: opened.length, unresolved: unresolved.length,
    majorOpen: majorOpen.length, rows, attention, trend
  };
}

function element(tag, value) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  return node;
}

function fillTable(id, rows, columns, empty) {
  const body = document.getElementById(id);
  body.replaceChildren();
  if (!rows.length) {
    const cell = element("td", empty);
    cell.colSpan = columns.length;
    const row = element("tr");
    row.append(cell);
    body.append(row);
    return;
  }
  for (const record of rows) {
    const row = element("tr");
    for (const column of columns) {
      const value = column(record);
      const cell = element("td");
      if (typeof value === "object") cell.append(value);
      else cell.textContent = value;
      row.append(cell);
    }
    body.append(row);
  }
}

function drawTrend(points, planMode) {
  const pane = document.getElementById("trend");
  const canvas = element("canvas");
  canvas.className = "chart";
  canvas.width = 1000;
  canvas.height = 240;
  const series = [
    { field: "target", label: planMode ? "最新目標" : "予定", color: "#37578e", dash: [9, 5] },
    { field: "actual", label: "実績", color: "#16716a", dash: [] }
  ];
  if (planMode) series.push({ field: "baseline", label: "当初目標", color: "#747b88", dash: [2, 5] });
  canvas.setAttribute("role", "img");
  const last = points.at(-1);
  canvas.setAttribute("aria-label", series.map((item) => item.label + last[item.field] + "件").join("、"));
  const legend = element("p");
  for (const item of series) {
    const label = element("span", item.label + " " + last[item.field] + "件");
    label.style.setProperty("--series-color", item.color);
    label.style.setProperty("--series-line", item.dash.length ? "dashed" : "solid");
    legend.append(label);
  }
  legend.className = "legend";
  pane.replaceChildren(canvas, legend);

  const ctx = canvas.getContext("2d");
  const left = 52, right = 970, top = 15, bottom = 205;
  const step = Math.max(1, Math.ceil(Math.max(...series.map((item) => last[item.field])) / 4));
  const y = (value) => bottom - value / (step * 4) * (bottom - top);
  const x = (i) => points.length === 1 ? (left + right) / 2 : left + i / (points.length - 1) * (right - left);
  ctx.font = "14px sans-serif";
  ctx.fillStyle = "#4c5d6b";
  for (let i = 0; i <= 4; i++) {
    ctx.strokeStyle = "#dfe7ea";
    ctx.beginPath();
    ctx.moveTo(left, y(i * step));
    ctx.lineTo(right, y(i * step));
    ctx.stroke();
    ctx.fillText(String(i * step), 5, y(i * step) + 5);
  }
  const ticks = new Set(Array.from({ length: 5 }, (_, i) => Math.round((points.length - 1) * i / 4)));
  for (const i of ticks) ctx.fillText(points[i].date.slice(5), x(i) - 16, 229);
  for (const item of series) {
    ctx.beginPath();
    ctx.strokeStyle = item.color;
    ctx.lineWidth = 3;
    ctx.setLineDash(item.dash);
    points.forEach((point, i) => {
      if (i === 0) ctx.moveTo(x(i), y(point[item.field]));
      else ctx.lineTo(x(i), y(point[item.field]));
    });
    if (points.length === 1) {
      ctx.fillStyle = item.color;
      ctx.fillRect(x(0) - 4, y(last[item.field]) - 4, 8, 8);
    } else ctx.stroke();
  }
}

function startDashboard(data) {
  const byId = (id) => document.getElementById(id);
  byId("source").textContent = data.source + " ｜ データ基準日 " + data.asOf;
  byId("to").value = data.asOf;
  byId("from").value = dayString(dayNumber(data.asOf) - 6);
  byId("to").max = data.asOf;
  byId("from").max = data.asOf;
  const items = [...data.tests, ...data.defects, ...(data.plans || [])];
  for (const field of ["team", "phase"]) {
    byId(field).append(new Option("すべて", ""));
    const values = [...new Set(items.map((item) => item[field]))].sort((a, b) => a.localeCompare(b, "ja"));
    for (const value of values) byId(field).append(new Option(value, value));
  }
  let report = null;
  function render() {
    const from = byId("from").value;
    const to = byId("to").value;
    const span = dayNumber(to) - dayNumber(from);
    const valid = span >= 0 && span < 366 && to <= data.asOf;
    byId("results").hidden = !valid;
    byId("download").disabled = !valid;
    const warnings = data.warnings || [];
    byId("notice").textContent = valid ? warnings.join("　") : "データ基準日までの期間を366日以内で指定してください。";
    if (!valid) return;
    report = summarize(data, from, to, byId("team").value, byId("phase").value);
    const cards = [
      ["期間内の予定", report.planned], ["期間内の実施", report.executed],
      ["計画達成率", percentage(report.achieved, report.planned)],
      ["期間内に起票", report.opened], ["期末の未解決", report.unresolved], ["期末の重大未解決", report.majorOpen]
    ];
    const elements = cards.map(([label, value]) => {
      const card = element("div");
      card.className = "metric";
      card.append(element("span", label), element("strong", value));
      return card;
    });
    byId("metrics").replaceChildren(...elements);
    drawTrend(report.trend, data.planMode);
    fillTable("groups", report.rows, [
      (r) => r.team, (r) => r.phase, (r) => r.plan, (r) => r.actual, (r) => percentage(r.met, r.plan),
      (r) => r.failed, (r) => r.major,
      (r) => {
        const badge = element("span", r.assessment?.status || "未判定");
        if (r.assessment) badge.className = r.assessment.status.toLowerCase();
        return badge;
      },
      (r) => r.assessment?.note || "—"
    ], "該当するチーム・工程はありません。");
    fillTable("defects", report.attention, [
      (r) => {
        const label = (r.number ? "#" + r.number + " " : "") + r.title;
        if (!/^https:\/\/github\.com\//.test(r.url || "")) return label;
        const link = element("a", label);
        link.href = r.url;
        return link;
      },
      (r) => r.team, (r) => r.phase, (r) => r.severity, (r) => r.due || "—"
    ], "該当する故障はありません。");
  }
  byId("filters").addEventListener("change", render);
  byId("filters").addEventListener("submit", (event) => event.preventDefault());
  byId("download").addEventListener("click", () => {
    const record = { source: data.source, asOf: data.asOf, warnings: data.warnings || [], ...report };
    const url = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2)], { type: "application/json" }));
    const link = element("a");
    link.href = url;
    link.download = "quality-" + report.from + "_" + report.to + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  render();
}

if (typeof document !== "undefined") startDashboard(window.DASHBOARD_DATA);
if (typeof module !== "undefined") module.exports = { summarize };
