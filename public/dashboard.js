"use strict";

const svgNS = "http://www.w3.org/2000/svg";
const colors = { Day: "#387cf6", Night: "#e65d66", accent: "#7656df" };
const citySelect = document.querySelector("#city");
const hourSelect = document.querySelector("#hour");
const weekSelect = document.querySelector("#week");
const dataStatus = document.querySelector("#dataStatus");
let dashboardData;

const money = value => new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2
}).format(Number(value) || 0);

const percent = value => `${(Number(value) || 0).toFixed(2)}%`;
const signed = value => `${value > 0 ? "+" : ""}${Number(value).toFixed(3)}`;

function sumRows(rows) {
  return rows.reduce((total, row) => {
    total.orders += Number(row.orders) || 0;
    total.gmv += Number(row.gmv) || 0;
    total.cm += Number(row.cm) || 0;
    total.varcm += Number(row.varcm) || 0;
    total.ontime += Number(row.ontime) || 0;
    total.refund += Number(row.refund) || 0;
    return total;
  }, { orders: 0, gmv: 0, cm: 0, varcm: 0, ontime: 0, refund: 0 });
}

function scopedRows(ignoreHour) {
  return dashboardData.aggregate.filter(row =>
    (citySelect.value === "All cities" || row.city === citySelect.value) &&
    (ignoreHour || hourSelect.value === "All hours" || row.hour === hourSelect.value) &&
    (weekSelect.value === "All weeks" || String(row.week) === weekSelect.value)
  );
}

function svgElement(name, attributes, text) {
  const element = document.createElementNS(svgNS, name);
  Object.entries(attributes || {}).forEach(([key, value]) => element.setAttribute(key, value));
  if (text !== undefined) element.textContent = text;
  return element;
}

function svgText(svg, x, y, text, className, anchor) {
  const attributes = { x, y, class: className || "svg-label" };
  if (anchor) attributes["text-anchor"] = anchor;
  const node = svgElement("text", attributes, text);
  svg.appendChild(node);
  return node;
}

function startChart(id, label) {
  const svg = document.querySelector(`#${id}`);
  svg.replaceChildren();
  svg.setAttribute("aria-label", label);
  return svg;
}

function showEmpty(svg, message) {
  svgText(svg, 380, 150, message, "svg-label", "middle");
}

function initializeFilters() {
  dashboardData.cities.forEach(value => {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    citySelect.appendChild(option);
  });
  dashboardData.weeks.forEach(value => {
    const option = document.createElement("option");
    option.value = String(value);
    option.textContent = `Week ${value}`;
    weekSelect.appendChild(option);
  });
}

function renderAnswers() {
  const body = document.querySelector("#answers tbody");
  body.replaceChildren();
  dashboardData.answers.forEach(answer => {
    const row = document.createElement("tr");
    const value = typeof answer.answer === "string" ? answer.answer : JSON.stringify(answer.answer);
    [answer.q_no, value, answer.verification].forEach(text => {
      const cell = document.createElement("td");
      cell.textContent = text;
      row.appendChild(cell);
    });
    body.appendChild(row);
  });
}

function renderKpis(rows, comparisonRows) {
  const total = sumRows(rows);
  const comparisonTotal = sumRows(comparisonRows);
  const nightOrders = sumRows(comparisonRows.filter(row => row.hour === "Night")).orders;
  const cmPerOrder = total.orders ? total.cm / total.orders : 0;

  document.querySelector("#orders").textContent = total.orders.toLocaleString("en-IN");
  document.querySelector("#gmv").textContent = money(total.gmv);
  document.querySelector("#aov").textContent = money(total.orders ? total.gmv / total.orders : 0);
  const cmValue = document.querySelector("#cm");
  cmValue.textContent = money(cmPerOrder);
  cmValue.classList.toggle("negative", cmPerOrder < 0);
  cmValue.classList.toggle("positive", cmPerOrder >= 0);
  document.querySelector("#ontime").textContent = percent(total.orders ? total.ontime / total.orders * 100 : 0);
  document.querySelector("#refund").textContent = percent(total.gmv ? total.refund / total.gmv * 100 : 0);
  document.querySelector("#nightShare").textContent = percent(comparisonTotal.orders ? nightOrders / comparisonTotal.orders * 100 : 0);
  document.querySelector("#repeat").textContent = percent(dashboardData.repeat_rate);

  const scope = [
    citySelect.value,
    hourSelect.value,
    weekSelect.value === "All weeks" ? "All weeks" : `Week ${weekSelect.value}`,
    `${total.orders.toLocaleString("en-IN")} orders`
  ];
  document.querySelector("#filterScope").textContent = scope.join("  ·  ");
}

function renderInsight(rows) {
  const day = sumRows(rows.filter(row => row.hour === "Day"));
  const night = sumRows(rows.filter(row => row.hour === "Night"));
  const message = day.orders && night.orders
    ? `Within the selected city and week scope, Night CM is ${money(night.cm / night.orders)} per order versus ${money(day.cm / day.orders)} for Day. Night refunds are ${percent(night.gmv ? night.refund / night.gmv * 100 : 0)} versus ${percent(day.gmv ? day.refund / day.gmv * 100 : 0)} for Day.`
    : "Select a scope containing both Day and Night orders to compare their unit economics and refund rates.";
  document.querySelector("#insightText").textContent = message;
}

function renderWeeklyChart(rows) {
  const svg = startChart("weeklyChart", "Weekly gross merchandise value for Day and Night orders");
  const weeks = [...new Set(rows.map(row => Number(row.week)))].sort((a, b) => a - b);
  const series = ["Day", "Night"].filter(hour => rows.some(row => row.hour === hour));
  renderWeeklyLegend(series);
  if (!weeks.length || !series.length) return showEmpty(svg, "No weekly data for these filters.");

  const values = weeks.flatMap(week => series.map(hour =>
    sumRows(rows.filter(row => Number(row.week) === week && row.hour === hour)).gmv
  ));
  const maxValue = Math.max(...values, 1);
  const plot = { left: 64, right: 735, top: 20, bottom: 238 };
  const plotHeight = plot.bottom - plot.top;
  const plotWidth = plot.right - plot.left;

  for (let tick = 0; tick <= 4; tick += 1) {
    const value = maxValue * tick / 4;
    const y = plot.bottom - plotHeight * tick / 4;
    svg.appendChild(svgElement("line", { x1: plot.left, x2: plot.right, y1: y, y2: y, class: "svg-grid" }));
    svgText(svg, plot.left - 10, y + 4, `₹${(value / 100000).toFixed(0)}L`, "svg-small", "end");
  }

  weeks.forEach((week, index) => {
    const x = weeks.length === 1 ? plot.left + plotWidth / 2 : plot.left + plotWidth * index / (weeks.length - 1);
    svgText(svg, x, plot.bottom + 25, `W${week}`, "svg-small", "middle");
  });
  svg.appendChild(svgElement("line", { x1: plot.left, x2: plot.right, y1: plot.bottom, y2: plot.bottom, class: "svg-axis" }));

  series.forEach(hour => {
    const points = weeks.map((week, index) => {
      const total = sumRows(rows.filter(row => Number(row.week) === week && row.hour === hour));
      const x = weeks.length === 1 ? plot.left + plotWidth / 2 : plot.left + plotWidth * index / (weeks.length - 1);
      return { x, y: plot.bottom - total.gmv / maxValue * plotHeight, week, gmv: total.gmv };
    });
    const path = points.map((point, index) => `${index ? "L" : "M"}${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ");
    svg.appendChild(svgElement("path", {
      d: path,
      fill: "none",
      stroke: colors[hour],
      "stroke-width": 3,
      "stroke-linecap": "round",
      "stroke-linejoin": "round"
    }));
    points.forEach(point => {
      const circle = svgElement("circle", {
        cx: point.x,
        cy: point.y,
        r: 4.5,
        fill: "#fff",
        stroke: colors[hour],
        "stroke-width": 2.5
      });
      circle.appendChild(svgElement("title", {}, `${hour}, week ${point.week}: ${money(point.gmv)}`));
      svg.appendChild(circle);
    });
  });
}

function renderWeeklyLegend(series) {
  const legend = document.querySelector("#weeklyLegend");
  legend.replaceChildren();
  series.forEach(hour => {
    const item = document.createElement("span");
    const dot = document.createElement("i");
    dot.className = `legend-dot ${hour.toLowerCase()}`;
    item.append(dot, document.createTextNode(hour));
    legend.appendChild(item);
  });
}

function renderMarginChart(rows) {
  const svg = startChart("marginChart", "Fully loaded contribution margin per order by city and hour band");
  const cities = dashboardData.cities.filter(city => rows.some(row => row.city === city));
  const series = ["Day", "Night"].filter(hour => rows.some(row => row.hour === hour));
  if (!cities.length || !series.length) return showEmpty(svg, "No city data for these filters.");

  const values = cities.flatMap(city => series.map(hour => {
    const selected = rows.filter(row => row.city === city && row.hour === hour);
    const total = sumRows(selected);
    return total.orders ? total.cm / total.orders : 0;
  }));
  const minValue = Math.min(0, ...values);
  const maxValue = Math.max(0, ...values);
  const padding = Math.max(8, (maxValue - minValue) * .08);
  const min = Math.floor((minValue - padding) / 10) * 10;
  const max = Math.ceil((maxValue + padding) / 10) * 10 || 10;
  const plot = { left: 145, right: 730, top: 25, row: 69 };
  const scale = value => plot.left + (value - min) / (max - min) * (plot.right - plot.left);
  const zeroX = scale(0);

  for (let tick = 0; tick <= 4; tick += 1) {
    const value = min + (max - min) * tick / 4;
    const x = scale(value);
    svg.appendChild(svgElement("line", {
      x1: x, x2: x, y1: 18, y2: plot.top + cities.length * plot.row - 10,
      class: value === 0 ? "svg-axis" : "svg-grid",
      "stroke-width": value === 0 ? 2 : 1
    }));
    svgText(svg, x, 15, money(value), "svg-small", "middle");
  }

  cities.forEach((city, cityIndex) => {
    const rowTop = plot.top + cityIndex * plot.row;
    svgText(svg, 8, rowTop + 29, city, "svg-city");
    series.forEach((hour, seriesIndex) => {
      const total = sumRows(rows.filter(row => row.city === city && row.hour === hour));
      if (!total.orders) return;
      const value = total.cm / total.orders;
      const start = scale(Math.min(0, value));
      const end = scale(Math.max(0, value));
      const y = rowTop + 10 + seriesIndex * 21;
      svg.appendChild(svgElement("rect", {
        x: start,
        y,
        width: Math.max(1, end - start),
        height: 13,
        rx: 4,
        fill: colors[hour],
        opacity: .9
      }));
      const labelX = value < 0 ? Math.max(plot.left + 4, start - 7) : Math.min(plot.right - 2, end + 7);
      svgText(svg, labelX, y + 10, money(value), "svg-value", value < 0 ? "end" : "start");
    });
  });
}

function renderServiceChart(rows) {
  const svg = startChart("serviceChart", "On-time delivery rate by city and hour band");
  const cities = dashboardData.cities.filter(city => rows.some(row => row.city === city));
  const series = ["Day", "Night"].filter(hour => rows.some(row => row.hour === hour));
  if (!cities.length || !series.length) return showEmpty(svg, "No service data for these filters.");

  const plot = { left: 145, right: 714, top: 27, row: 69 };
  const width = plot.right - plot.left;
  [0, 25, 50, 75, 100].forEach(value => {
    const x = plot.left + width * value / 100;
    svg.appendChild(svgElement("line", {
      x1: x, x2: x, y1: 18, y2: plot.top + cities.length * plot.row - 10, class: "svg-grid"
    }));
    svgText(svg, x, 15, `${value}%`, "svg-small", "middle");
  });

  cities.forEach((city, cityIndex) => {
    const rowTop = plot.top + cityIndex * plot.row;
    svgText(svg, 8, rowTop + 29, city, "svg-city");
    series.forEach((hour, seriesIndex) => {
      const total = sumRows(rows.filter(row => row.city === city && row.hour === hour));
      if (!total.orders) return;
      const value = total.ontime / total.orders * 100;
      const y = rowTop + 10 + seriesIndex * 21;
      const barWidth = width * value / 100;
      svg.appendChild(svgElement("rect", {
        x: plot.left,
        y,
        width: barWidth,
        height: 13,
        rx: 4,
        fill: colors[hour],
        opacity: .88
      }));
      svgText(svg, Math.min(plot.right - 2, plot.left + barWidth + 7), y + 10, percent(value), "svg-value", value > 94 ? "end" : "start");
    });
  });
}

function renderQualitySummary(rows) {
  const summary = document.querySelector("#qualitySummary");
  summary.replaceChildren();
  ["Day", "Night"].forEach(hour => {
    const total = sumRows(rows.filter(row => row.hour === hour));
    if (!total.orders || !total.gmv) return;
    const chip = document.createElement("span");
    chip.className = `quality-chip ${hour === "Night" ? "night" : ""}`;
    chip.append(document.createTextNode(`${hour} refund rate`));
    const value = document.createElement("strong");
    value.textContent = percent(total.refund / total.gmv * 100);
    chip.appendChild(value);
    summary.appendChild(chip);
  });
}

function renderExperiment() {
  const experiment = dashboardData.experiment;
  const difference = experiment.free - experiment.control;
  const stats = document.querySelector("#experimentStats");
  stats.replaceChildren();
  [
    { label: "Free delivery", value: experiment.free.toFixed(3), emphasis: false },
    { label: "Control", value: experiment.control.toFixed(3), emphasis: false },
    { label: "Relative lift", value: `${experiment.lift.toFixed(2)}%`, emphasis: true }
  ].forEach(item => {
    const card = document.createElement("div");
    card.className = `experiment-stat${item.emphasis ? " emphasis" : ""}`;
    const label = document.createElement("span");
    label.textContent = item.label;
    const value = document.createElement("strong");
    value.textContent = item.value;
    card.append(label, value);
    stats.appendChild(card);
  });

  const svg = startChart("experimentChart", "Absolute experiment lift and 95 percent confidence interval");
  const max = Math.max(experiment.ci_hi, difference, .08) * 1.18;
  const plot = { left: 58, right: 710, y: 82 };
  const scale = value => plot.left + value / max * (plot.right - plot.left);
  for (let tick = 0; tick <= 4; tick += 1) {
    const value = max * tick / 4;
    const x = scale(value);
    svg.appendChild(svgElement("line", { x1: x, x2: x, y1: 40, y2: 118, class: "svg-grid" }));
    svgText(svg, x, 139, value.toFixed(2), "svg-small", "middle");
  }
  svg.appendChild(svgElement("line", { x1: plot.left, x2: plot.right, y1: plot.y, y2: plot.y, class: "svg-axis" }));
  const lowX = scale(experiment.ci_low);
  const highX = scale(experiment.ci_hi);
  svg.appendChild(svgElement("line", {
    x1: lowX, x2: highX, y1: plot.y, y2: plot.y, stroke: colors.accent, "stroke-width": 8, "stroke-linecap": "round"
  }));
  [lowX, highX].forEach(x => svg.appendChild(svgElement("line", {
    x1: x, x2: x, y1: plot.y - 10, y2: plot.y + 10, stroke: colors.accent, "stroke-width": 2
  })));
  const point = svgElement("circle", {
    cx: scale(difference), cy: plot.y, r: 8, fill: "#fff", stroke: colors.accent, "stroke-width": 4
  });
  point.appendChild(svgElement("title", {}, `Absolute lift ${signed(difference)} night orders per assigned user`));
  svg.appendChild(point);
  svgText(svg, plot.left, 29, `Absolute lift: ${signed(difference)} night orders per assigned user`, "svg-value");
  svgText(svg, plot.left, 168, `95% CI  [${signed(experiment.ci_low)}, ${signed(experiment.ci_hi)}]`, "svg-label");
}

function renderCityTable(rows) {
  const body = document.querySelector("#citytable tbody");
  body.replaceChildren();
  dashboardData.cities.filter(city => rows.some(row => row.city === city)).forEach(city => {
    const total = sumRows(rows.filter(row => row.city === city));
    if (!total.orders) return;
    const cm = total.cm / total.orders;
    const row = document.createElement("tr");
    const values = [
      city,
      total.orders.toLocaleString("en-IN"),
      money(total.gmv),
      money(total.gmv / total.orders),
      money(cm),
      percent(total.ontime / total.orders * 100),
      percent(total.gmv ? total.refund / total.gmv * 100 : 0)
    ];
    values.forEach((value, index) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      if (index === 4) cell.className = cm < 0 ? "negative" : "positive";
      row.appendChild(cell);
    });
    body.appendChild(row);
  });
}

function render() {
  if (!dashboardData) return;
  const rows = scopedRows(false);
  const comparisonRows = scopedRows(true);
  renderKpis(rows, comparisonRows);
  renderInsight(comparisonRows);
  renderWeeklyChart(rows);
  renderMarginChart(rows);
  renderServiceChart(rows);
  renderQualitySummary(comparisonRows);
  renderCityTable(rows);
}

fetch("./data.json")
  .then(response => {
    if (!response.ok) throw new Error(`data.json returned HTTP ${response.status}`);
    return response.json();
  })
  .then(payload => {
    if (!Array.isArray(payload.aggregate) || !Array.isArray(payload.cities) || !payload.experiment) {
      throw new Error("The dashboard data file is missing required fields.");
    }
    dashboardData = payload;
    initializeFilters();
    renderAnswers();
    renderExperiment();
    render();
    dataStatus.textContent = `Loaded ${payload.aggregate.length} city / hour / week summaries.`;
    [citySelect, hourSelect, weekSelect].forEach(select => select.addEventListener("change", render));
    document.querySelector("#resetFilters").addEventListener("click", () => {
      citySelect.value = "All cities";
      hourSelect.value = "All hours";
      weekSelect.value = "All weeks";
      render();
    });
  })
  .catch(error => {
    dataStatus.textContent = `Dashboard data could not be loaded: ${error.message}`;
    dataStatus.classList.add("error");
    document.querySelector("#filterScope").textContent = "Metrics unavailable";
    console.error(error);
  });
