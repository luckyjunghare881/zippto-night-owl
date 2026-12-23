"use strict";

const svgNS = "http://www.w3.org/2000/svg";
const colors = { Day: "#387cf6", Night: "#e65d66", accent: "#7656df" };
const citySelect = document.querySelector("#city");
const hourSelect = document.querySelector("#hour");
const weekSelect = document.querySelector("#week");
const dataStatus = document.querySelector("#dataStatus");
const themeToggle = document.querySelector("#themeToggle");
const auditDrawer = document.querySelector("#auditDrawer");
const cityPalette = {
  Bengaluru: "#387cf6",
  Gurugram: "#8b5cf6",
  Hyderabad: "#159b72",
  Mumbai: "#e5a331"
};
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

function renderMarginPie(rows) {
  const svg = startChart("marginPieChart", "City share of absolute net contribution margin for the selected filters");
  const legend = document.querySelector("#marginPieLegend");
  legend.replaceChildren();
  const cities = dashboardData.cities.filter(city => rows.some(row => row.city === city));
  const entries = cities.map(city => {
    const total = sumRows(rows.filter(row => row.city === city));
    return { city, cm: total.cm, magnitude: Math.abs(total.cm) };
  }).filter(entry => entry.magnitude > 0);
  const totalMagnitude = entries.reduce((sum, entry) => sum + entry.magnitude, 0);
  if (!entries.length || !totalMagnitude) return showEmpty(svg, "No contribution margin for these filters.");

  const center = { x: 165, y: 162 };
  const radius = 120;
  let angle = -Math.PI / 2;
  if (entries.length === 1) {
    svg.appendChild(svgElement("circle", {
      cx: center.x, cy: center.y, r: radius, fill: cityPalette[entries[0].city] || colors.accent,
      stroke: "var(--card)", "stroke-width": 3
    }));
    svgText(svg, center.x, center.y + 4, "100%", "svg-pie-label", "middle");
  }

  entries.forEach(entry => {
    const share = entry.magnitude / totalMagnitude;
    const nextAngle = angle + share * Math.PI * 2;
    const color = cityPalette[entry.city] || colors.accent;
    if (entries.length > 1) {
      const start = { x: center.x + radius * Math.cos(angle), y: center.y + radius * Math.sin(angle) };
      const end = { x: center.x + radius * Math.cos(nextAngle), y: center.y + radius * Math.sin(nextAngle) };
      const largeArc = nextAngle - angle > Math.PI ? 1 : 0;
      const path = `M ${center.x} ${center.y} L ${start.x} ${start.y} A ${radius} ${radius} 0 ${largeArc} 1 ${end.x} ${end.y} Z`;
      const slice = svgElement("path", {
        d: path,
        fill: color,
        stroke: "var(--card)",
        "stroke-width": 3
      });
      slice.appendChild(svgElement("title", {}, `${entry.city}: ${money(entry.cm)} net CM, ${(share * 100).toFixed(1)}% of absolute CM`));
      svg.appendChild(slice);
      if (share >= .08) {
        const labelAngle = angle + (nextAngle - angle) / 2;
        svgText(
          svg,
          center.x + radius * .62 * Math.cos(labelAngle),
          center.y + radius * .62 * Math.sin(labelAngle) + 4,
          `${(share * 100).toFixed(0)}%`,
          "svg-pie-label",
          "middle"
        );
      }
    }

    const item = document.createElement("div");
    item.className = "pie-legend-item";
    const swatch = document.createElement("i");
    swatch.className = "pie-swatch";
    swatch.style.backgroundColor = color;

    const cityInfo = document.createElement("span");
    cityInfo.className = "pie-city";
    const cityName = document.createElement("strong");
    cityName.textContent = entry.city;
    const signedTotal = document.createElement("small");
    signedTotal.textContent = `Net CM ${money(entry.cm)}`;
    const sign = document.createElement("span");
    sign.className = `pie-sign ${entry.cm < 0 ? "negative" : "positive"}`;
    sign.textContent = entry.cm < 0 ? "LOSS" : "POSITIVE";
    cityName.appendChild(sign);
    cityInfo.append(cityName, signedTotal);

    const shareInfo = document.createElement("span");
    shareInfo.className = "pie-share";
    const shareValue = document.createElement("strong");
    shareValue.textContent = percent(share * 100);
    const shareCaption = document.createElement("small");
    shareCaption.textContent = "of absolute CM";
    shareInfo.append(shareValue, shareCaption);
    item.append(swatch, cityInfo, shareInfo);
    legend.appendChild(item);
    angle = nextAngle;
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
  renderMarginPie(rows);
  renderServiceChart(rows);
  renderQualitySummary(comparisonRows);
  renderCityTable(rows);
}

function setTheme(theme, persist) {
  const selectedTheme = theme === "dark" ? "dark" : "light";
  document.documentElement.dataset.theme = selectedTheme;
  themeToggle.textContent = selectedTheme === "dark" ? "Light mode" : "Dark mode";
  themeToggle.setAttribute("aria-pressed", String(selectedTheme === "dark"));
  themeToggle.setAttribute("aria-label", `Switch to ${selectedTheme === "dark" ? "light" : "dark"} theme`);
  document.querySelector('meta[name="theme-color"]').content = selectedTheme === "dark" ? "#070d19" : "#101a31";
  if (persist) {
    try {
      localStorage.setItem("zippto-theme", selectedTheme);
    } catch (error) {
      console.warn("Theme preference could not be saved in this browser.", error);
    }
  }
}

function initializeTheme() {
  let theme = "light";
  try {
    const savedTheme = localStorage.getItem("zippto-theme");
    if (savedTheme === "dark" || savedTheme === "light") theme = savedTheme;
  } catch (error) {
    console.warn("Saved theme preference is unavailable; using light mode.", error);
  }
  setTheme(theme, false);
}

initializeTheme();
themeToggle.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
});

document.querySelector("#openAuditTrail").addEventListener("click", () => auditDrawer.showModal());
document.querySelector("#closeAuditTrail").addEventListener("click", () => auditDrawer.close());
auditDrawer.addEventListener("click", event => {
  if (event.target === auditDrawer) auditDrawer.close();
});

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
