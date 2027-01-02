(() => {
  "use strict";

  const { leaderboard, stats, domains, stages } = window.SSLE_DATA;
  const tasks = window.SSLE_TASKS;
  const models = leaderboard.map((row, index) => ({ ...row, rank: index + 1 }));
  const select = (selector, root = document) => root.querySelector(selector);
  const format = new Intl.NumberFormat("en-US");
  const interval = (values) => `[${values.map(value => value.toFixed(1)).join(", ")}]`;
  const clamp = (value, lower, upper) => Math.min(upper, Math.max(lower, value));
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const progress = select(".reading-progress");

  const menuButton = select("#menu-toggle");
  const resources = select("#resources");
  const toggle = button => button.setAttribute("aria-expanded", button.getAttribute("aria-expanded") !== "true");
  const closeMenu = () => menuButton.setAttribute("aria-expanded", "false");

  menuButton.addEventListener("click", () => toggle(menuButton));
  document.addEventListener("click", event => {
    if (!menuButton.contains(event.target)) closeMenu();
  });
  document.addEventListener("focusin", event => {
    if (event.target !== menuButton && !resources.contains(event.target)) closeMenu();
  });

  const sections = [...document.querySelectorAll(".nav a[href^='#']")].map(link => ({
    link, section: select(link.hash),
  }));
  function updateNavigation() {
    const distance = document.documentElement.scrollHeight - window.innerHeight;
    const atEnd = window.scrollY >= distance - 1;
    progress.style.transform = `scaleX(${clamp(window.scrollY / Math.max(1, distance), 0, 1)})`;
    for (const { link, section } of sections) {
      const bounds = section.getBoundingClientRect();
      const current = atEnd ? section === sections.at(-1).section : bounds.top <= 100 && bounds.bottom > 100;
      if (current) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
  }
  window.addEventListener("scroll", updateNavigation, { passive: true });
  window.addEventListener("resize", updateNavigation);
  if ("ResizeObserver" in window) new ResizeObserver(updateNavigation).observe(select("main"));

  const bars = select("#leaderboard-bars");
  const scatter = select("#resource-plot");
  const tip = document.createElement("div");
  tip.className = "plot-tip";
  tip.setAttribute("aria-hidden", "true");

  function clearHighlight() {
    document.querySelectorAll(".highlight").forEach(node => node.classList.remove("highlight"));
    tip.remove();
  }

  function highlight(rank) {
    clearHighlight();
    document.querySelectorAll(`[data-rank="${rank}"]`).forEach(node => node.classList.add("highlight"));
  }

  document.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    clearHighlight();
    if (menuButton.getAttribute("aria-expanded") === "true") {
      closeMenu();
      menuButton.focus();
    }
  });

  function svgElement(tag, attributes, text) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function chart(width, height, description) {
    return svgElement("svg", {
      viewBox: `0 0 ${width} ${height}`, role: "group", "aria-label": description,
    });
  }

  function label(text, left, top, className, anchor = "middle") {
    return svgElement("text", {
      x: left, y: top, class: className, "text-anchor": anchor, "aria-hidden": true,
    }, text);
  }

  function gridLine(x1, y1, x2, y2, axis = false) {
    return svgElement("line", { x1, y1, x2, y2, class: axis ? "axis" : "grid-line" });
  }

  function chartMark(container, row, left, top, details) {
    const group = svgElement("g", {
      tabindex: 0, role: "img", "aria-label": `${row.model}: ${details}`, "data-rank": row.rank,
    });
    group.style.setProperty("--delay", `${(row.rank - 1) * 34}ms`);
    function showDetails() {
      highlight(row.rank);
      tip.textContent = `${row.model}\n${details}`;
      container.append(tip);
      tip.style.left = `${clamp(left - tip.offsetWidth / 2, 0, container.clientWidth - tip.offsetWidth)}px`;
      tip.style.top = `${top > tip.offsetHeight + 24 ? top - tip.offsetHeight - 24 : top + 24}px`;
    }
    group.addEventListener("pointerenter", showDetails);
    group.addEventListener("pointerleave", clearHighlight);
    group.addEventListener("focus", showDetails);
    group.addEventListener("blur", clearHighlight);
    return group;
  }

  function drawBars(width) {
    const compact = width < 450;
    const left = compact ? 1 : 182;
    const right = width - (compact ? 7 : 85);
    const position = value => left + (right - left) * value / 100;
    const rowHeight = compact ? 56 : 40;
    const top = compact ? 4 : 22;
    const bottom = top + models.length * rowHeight;
    const svg = chart(width, bottom + 32, "Research Validity and Capability Coverage by model with 95% confidence intervals");
    const scores = [
      { key: "rv", heading: "RV", column: width - 43, offset: -11 },
      { key: "cc", heading: "CC", column: width - 1, offset: 2 },
    ];
    if (!compact) {
      for (const { key, heading, column } of scores) svg.append(label(heading, column, 12, `score ${key}`, "end"));
    }
    for (let tick = 0; tick <= 100; tick += 20) {
      const anchor = compact && !tick ? "start" : compact && tick === 100 ? "end" : "middle";
      const verticalLine = gridLine(position(tick), top, position(tick), bottom, !tick);
      if (compact) verticalLine.setAttribute("class", "bar-guides");
      svg.append(verticalLine, label(tick, position(tick), bottom + 21, "tick", anchor));
    }
    svg.append(gridLine(left, bottom, right, bottom, true));
    for (const row of models) {
      const center = top + (row.rank - .5) * rowHeight;
      const baseline = center + (compact ? -12 : 4);
      const details = `RV ${row.rv.toFixed(1)} ${interval(row.rvCi)}\nCC ${row.cc.toFixed(1)} ${interval(row.ccCi)}`;
      const group = chartMark(bars, row, position(50), center, details);
      group.append(svgElement("rect", { class: "row-hit", x: 0, y: center - rowHeight / 2, width, height: rowHeight }),
        label(row.model, 0, baseline, "model", "start"));
      const pair = svgElement("g", { class: "bar-pair" });
      group.append(pair);
      for (const { key, column, offset } of scores) {
        const barTop = center + offset + (compact ? 7 : 0);
        const [low, high] = row[`${key}Ci`].map(position);
        pair.append(
          svgElement("rect", { class: key, x: left, y: barTop, width: position(row[key]) - left, height: 9, rx: 1 }),
          svgElement("path", { class: "interval", d: `M${low},${barTop + 4.5}H${high}m0,-3.5v7M${low},${barTop + 1}v7` }),
        );
        group.append(label(row[key].toFixed(1), column, baseline, `score ${key}`, "end"));
      }
      svg.append(group);
    }
    bars.replaceChildren(svg);
  }

  function drawScatter(width) {
    const compact = width < 390;
    const height = compact ? 468 : 486;
    const left = compact ? 46 : 58;
    const right = width - (compact ? 10 : 18);
    const top = 18;
    const bottom = height - 56;
    const costMin = 0.15;
    const costMax = 8;
    const costPosition = cost => left + (right - left) * (Math.log10(cost) - Math.log10(costMin)) / (Math.log10(costMax) - Math.log10(costMin));
    const scorePosition = score => bottom - (bottom - top) * (score - 15) / 40;
    const maxTurns = Math.max(...models.map(row => row.turns));
    const bubbleRadius = turns => (compact ? 10.5 : 13) * Math.sqrt(turns / maxTurns) + 3.5;
    const svg = chart(width, height, "Estimated cost per task versus mean Research Validity, with Pareto frontier. Bubble area represents median agent turns.");

    const defs = svgElement("defs", {});
    const wash = svgElement("linearGradient", { id: "frontier-wash", x1: "0", y1: "0", x2: "1", y2: "1" });
    wash.append(
      svgElement("stop", { offset: "0%", "stop-color": "#8c2d2d", "stop-opacity": ".11" }),
      svgElement("stop", { offset: "100%", "stop-color": "#8c2d2d", "stop-opacity": ".02" }),
    );
    defs.append(wash);
    svg.append(defs);
    svg.append(svgElement("rect", { class: "scatter-field", x: left, y: top, width: right - left, height: bottom - top, rx: 4 }));

    for (let tick = 15; tick <= 55; tick += 5) {
      const vertical = scorePosition(tick);
      svg.append(gridLine(left, vertical, right, vertical, tick === 15), label(tick, left - 9, vertical + 4, "tick", "end"));
    }
    for (const tick of [0.2, 0.5, 1, 2, 5]) {
      const horizontal = costPosition(tick);
      svg.append(gridLine(horizontal, top, horizontal, bottom, false), label(tick < 1 ? `$${tick.toFixed(2)}` : `$${tick}`, horizontal, bottom + 20, "tick"));
    }
    const verticalTitle = label("Mean Research Validity", 0, 0, "axis-label");
    verticalTitle.setAttribute("transform", `translate(11 ${(top + bottom) / 2}) rotate(-90)`);
    svg.append(verticalTitle, label("Estimated cost per task (USD, log scale)", (left + right) / 2, height - 8, "axis-label"));

    const frontier = [];
    let bestValidity = -Infinity;
    for (const row of [...models].sort((a, b) => a.cost - b.cost)) {
      if (row.rv > bestValidity) { frontier.push(row); bestValidity = row.rv; }
    }
    const frontierNames = new Set(frontier.map(row => row.model));
    const segmentBoxes = [];
    for (let index = 0; index < frontier.length - 1; index += 1) {
      const here = frontier[index];
      const next = frontier[index + 1];
      segmentBoxes.push({
        x1: costPosition(here.cost) - 2, x2: costPosition(next.cost) + 2,
        y1: scorePosition(here.rv) - 2.5, y2: scorePosition(here.rv) + 2.5,
      });
      segmentBoxes.push({
        x1: costPosition(next.cost) - 2.5, x2: costPosition(next.cost) + 2.5,
        y1: scorePosition(next.rv) - 2, y2: scorePosition(here.rv) + 2,
      });
    }
    const lastFrontier = frontier[frontier.length - 1];
    segmentBoxes.push({
      x1: costPosition(lastFrontier.cost) - 2, x2: right + 2,
      y1: scorePosition(lastFrontier.rv) - 2.5, y2: scorePosition(lastFrontier.rv) + 2.5,
    });
    const stepX = row => costPosition(row.cost).toFixed(1);
    const stepY = row => scorePosition(row.rv).toFixed(1);
    let frontierPath = `M${stepX(frontier[0])},${stepY(frontier[0])}`;
    for (const row of frontier.slice(1)) frontierPath += ` H${stepX(row)} V${stepY(row)}`;
    frontierPath += ` H${right.toFixed(1)}`;
    svg.append(svgElement("path", {
      class: "dominated-wash",
      d: `${frontierPath} V${bottom.toFixed(1)} H${stepX(frontier[0])} Z`,
    }));

    const frontierLayer = svgElement("g", { class: "pareto-overlay" });
    frontierLayer.append(
      svgElement("path", { class: "pareto-casing", d: frontierPath }),
      svgElement("path", { class: "pareto-line", d: frontierPath }),
    );
    svg.append(frontierLayer);

    const modelLogos = [
      ["Claude", "claude-color.svg"],
      ["GPT", "openai.svg"],
      ["Gemini", "gemini-color.svg"],
      ["deepseek", "deepseek-color.svg"],
      ["Qwen", "qwen-color.svg"],
      ["HY-", "hunyuan-color.svg"],
      ["GLM", "zai.svg"],
    ];
    const logoFor = model => {
      const hit = modelLogos.find(([prefix]) => model.startsWith(prefix));
      return hit ? `assets/logos/models/${hit[1]}` : null;
    };
    const shortNames = {
      "Claude Fable 5.2": "Fable 5.2",
      "Claude Opus 5.5": "Opus 5.5",
      "GPT-6.3 Astra": "GPT-6.3",
      "GPT-6.2 Astra": "GPT-6.2",
      "GPT-6 Astra": "GPT-6",
      "Gemini 4 Neon": "Gemini Neon",
      "Gemini 4 Hydrogen": "Gemini Hydrogen",
      "deepseek-v4.1-flash-1017": "deepseek-v4.1",
    };
    const ordered = [...models].sort((a, b) => {
      const fa = frontierNames.has(a.model) ? 1 : 0;
      const fb = frontierNames.has(b.model) ? 1 : 0;
      if (fa !== fb) return fa - fb;
      return a.rv - b.rv;
    });
    const points = [];
    for (const row of ordered) {
      const horizontal = costPosition(row.cost);
      const vertical = scorePosition(row.rv);
      const radius = bubbleRadius(row.turns);
      const isFrontier = frontierNames.has(row.model);
      const details = `RV ${row.rv.toFixed(1)} · $${row.cost.toFixed(2)} median cost per task ($${row.totalCost.toFixed(0)} total over ${stats.tasks} tasks)\n${row.turns.toFixed(1)} median agent turns${isFrontier ? " · Pareto-optimal" : ""}`;
      const group = chartMark(scatter, row, horizontal, vertical, details);
      const bubble = svgElement("g", { class: "bubble" });
      if (isFrontier) bubble.append(svgElement("circle", { class: "frontier-ring", cx: horizontal, cy: vertical, r: radius + 4.5 }));
      bubble.append(svgElement("circle", {
        class: isFrontier ? "point frontier-point" : "point", cx: horizontal, cy: vertical, r: radius,
      }));
      const logo = logoFor(row.model);
      if (logo) {
        const size = radius * 1.5;
        bubble.append(svgElement("image", {
          class: "point-logo", href: logo, x: horizontal - size / 2, y: vertical - size / 2, width: size, height: size,
          preserveAspectRatio: "xMidYMid meet",
        }));
      }
      const text = label(compact ? (shortNames[row.model] || row.model) : row.model, horizontal, vertical, "point-label");
      group.append(bubble);
      svg.append(group);
      points.push({ text, group, horizontal, vertical, radius });
    }
    const labelLayer = svgElement("g", { class: "labels" });
    svg.append(labelLayer);
    for (const point of points) labelLayer.append(point.text);
    scatter.replaceChildren(svg);

    const boxes = [];
    const circles = points.map(p => ({
      x1: p.horizontal - p.radius - 3, y1: p.vertical - p.radius - 3,
      x2: p.horizontal + p.radius + 3, y2: p.vertical + p.radius + 3,
    }));
    const area = (a, b) => Math.max(0, Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1))
      * Math.max(0, Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1));
    const directions = [[0, -1], [0, 1], [1, 0], [-1, 0], [1, -1], [-1, -1], [1, 1], [-1, 1]];
    const distances = [6, 14, 24, 36, 50, 66, 84];
    for (const p of points) {
      let best = null;
      for (const extra of distances) {
        const distance = p.radius + extra;
        for (const [ux, uy] of directions) {
          const dx = ux * distance;
          const dy = uy * distance + (uy === 0 ? 4 : 0);
          const anchor = ux > 0 ? "start" : ux < 0 ? "end" : "middle";
          let textX = p.horizontal + dx;
          p.text.setAttribute("x", textX);
          p.text.setAttribute("y", p.vertical + dy);
          p.text.setAttribute("text-anchor", anchor);
          let bounds = p.text.getBBox();
          if (bounds.x < left + 1 || bounds.x + bounds.width > right - 1) {
            const shift = clamp(bounds.x, left + 1, Math.max(left + 1, right - 1 - bounds.width)) - bounds.x;
            textX += shift;
            p.text.setAttribute("x", textX);
            bounds = p.text.getBBox();
          }
          const box = { x1: bounds.x - 3, y1: bounds.y - 2, x2: bounds.x + bounds.width + 3, y2: bounds.y + bounds.height + 2 };
          if (box.x1 < left + 1 || box.x2 > right - 1 || box.y1 < top - 8 || box.y2 > bottom - 1) continue;
          let score = extra * .8;
          for (const circle of circles) score += 4 * area(box, circle);
          for (const placed of boxes) score += 7 * area(box, placed);
          let crossing = 0;
          for (const segment of segmentBoxes) crossing += area(box, segment);
          score += crossing * 50;
          if (!best || score < best.score) best = { score, x: textX, y: p.vertical + dy, anchor, box, distance };
        }
      }
      if (best) {
        p.text.setAttribute("x", best.x);
        p.text.setAttribute("y", best.y);
        p.text.setAttribute("text-anchor", best.anchor);
        boxes.push(best.box);
        if (best.distance > p.radius + 14) {
          const cx = p.horizontal;
          const cy = p.vertical;
          const tx = clamp(cx, best.box.x1 + 4, best.box.x2 - 4);
          const ty = clamp(cy, best.box.y1 + 4, best.box.y2 - 4);
          const vx = tx - cx;
          const vy = ty - cy;
          const length = Math.hypot(vx, vy) || 1;
          const leader = svgElement("line", {
            x1: cx + vx / length * (p.radius + 4),
            y1: cy + vy / length * (p.radius + 4),
            x2: tx - vx / length * 3,
            y2: ty - vy / length * 3,
            class: "leader",
          });
          labelLayer.insertBefore(leader, p.text);
        }
      } else {
        p.text.setAttribute("x", p.horizontal);
        p.text.setAttribute("y", p.vertical - p.radius - 7);
        p.text.setAttribute("text-anchor", "middle");
        boxes.push(p.text.getBBox());
      }
    }
  }

  function resizePlots() {
    for (const plot of [bars, scatter]) {
      const width = plot.clientWidth;
      if (!width || plot.dataset.width === String(width)) continue;
      plot.dataset.width = width;
      if (plot === bars) drawBars(width);
      else drawScatter(width);
    }
  }
  resizePlots();
  if ("ResizeObserver" in window) {
    const chartObserver = new ResizeObserver(resizePlots);
    chartObserver.observe(bars);
    chartObserver.observe(scatter);
  } else window.addEventListener("resize", resizePlots);

  const tableBody = select("#results-tbody");
  const modelSearch = select("#model-search");
  let sortKey = "rv";
  let ascending = false;

  function renderTable() {
    const query = modelSearch.value.trim().toLowerCase();
    const rows = models.filter(row => row.model.toLowerCase().includes(query));
    rows.sort((first, second) => {
      const difference = sortKey === "model" ? first.model.localeCompare(second.model, "en") : first[sortKey] - second[sortKey];
      return ascending ? difference : -difference;
    });
    tableBody.replaceChildren();
    for (const row of rows) {
      const line = tableBody.insertRow();
      line.dataset.rank = row.rank;
      line.insertCell().textContent = row.rank;
      const name = document.createElement("th");
      name.scope = "row";
      name.textContent = row.model;
      line.append(name);
      for (const key of ["rv", "cc"]) {
        const value = document.createElement("strong");
        value.className = key;
        value.textContent = row[key].toFixed(1);
        const range = document.createElement("span");
        range.className = "ci";
        range.textContent = interval(row[`${key}Ci`]);
        line.insertCell().append(value, range);
      }
      line.insertCell().textContent = `${row.fp.toFixed(1)}%`;
      line.insertCell().textContent = `${row.positive}/${stats.tasks}`;
      line.insertCell().textContent = `$${row.cost.toFixed(2)}`;
      line.insertCell().textContent = row.turns.toFixed(1);
      line.addEventListener("pointerenter", () => highlight(row.rank));
      line.addEventListener("pointerleave", clearHighlight);
    }
    if (!rows.length) {
      const empty = tableBody.insertRow().insertCell();
      empty.colSpan = 8;
      empty.textContent = "No models match this search.";
    }
    select("#model-count").textContent = `${rows.length} of ${models.length} models`;
    select(".table-scroll").scrollTop = 0;
  }

  for (const button of document.querySelectorAll("thead button")) {
    button.addEventListener("click", () => {
      const key = button.dataset.key;
      ascending = key === sortKey ? !ascending : key === "model" || key === "rank";
      sortKey = key;
      select("th[aria-sort]").removeAttribute("aria-sort");
      button.parentElement.setAttribute("aria-sort", ascending ? "ascending" : "descending");
      renderTable();
    });
  }
  modelSearch.addEventListener("input", renderTable);
  renderTable();

  const heatHead = select("#heatmap-head");
  const heatBody = select("#heatmap-body");
  function heatColor(value) {
    const weight = clamp(value / 100, 0, 1);
    const low = [250, 248, 241];
    const high = [140, 45, 45];
    return `rgb(${low.map((channel, index) => Math.round(channel + (high[index] - channel) * weight)).join(",")})`;
  }
  function renderHeatmap() {
    const matrix = window.SSLE_DATA.domainMatrix || {};
    heatHead.replaceChildren();
    const corner = document.createElement("th");
    corner.scope = "col";
    corner.textContent = "Model";
    heatHead.append(corner);
    for (const domain of domains) {
      const cell = document.createElement("th");
      cell.scope = "col";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "heat-domain";
      button.title = `Filter tasks in ${domain.name}`;
      button.innerHTML = `<b>${domain.letter}</b><span>${domain.name}</span>`;
      button.addEventListener("click", () => {
        taskSearch.value = "";
        filterByDomain(domain);
        select("#tasks").scrollIntoView({ behavior: reducedMotion.matches ? "auto" : "smooth", block: "start" });
      });
      cell.append(button);
      heatHead.append(cell);
    }
    heatBody.replaceChildren();
    for (const row of models) {
      const tr = document.createElement("tr");
      tr.dataset.rank = row.rank;
      const name = document.createElement("th");
      name.scope = "row";
      name.textContent = row.model;
      tr.append(name);
      const values = matrix[row.model] || {};
      for (const domain of domains) {
        const value = values[domain.letter];
        const cell = document.createElement("td");
        cell.textContent = value == null ? "–" : value.toFixed(1);
        if (value != null) {
          cell.style.backgroundColor = heatColor(value);
          cell.style.color = value >= 55 ? "#fff" : "var(--ink)";
        }
        cell.title = `${row.model} · ${domain.name}: ${value == null ? "no data" : `${value.toFixed(1)} mean RV`}`;
        tr.append(cell);
      }
      tr.addEventListener("pointerenter", () => highlight(row.rank));
      tr.addEventListener("pointerleave", clearHighlight);
      heatBody.append(tr);
    }
  }
  renderHeatmap();

  const taskDialog = select("#task-dialog");
  function openTask(task) {
    const domain = domains.find(item => item.letter === task.domain);
    select("#task-dialog-id").textContent = task.slug.split("-")[0].toUpperCase();
    select("#task-dialog-domain").textContent = `${task.domain_label} · ${task.stage}`;
    select("#task-dialog-title").textContent = task.title;
    select("#task-dialog-topic").textContent = task.topic || "";
    select("#task-dialog-brief").textContent = task.brief;
    select("#task-dialog-stage").textContent = task.stage;
    select("#task-dialog-items").textContent = task.items ?? "–";
    select("#task-dialog-hard").textContent = task.hardFails ?? "–";
    select("#task-dialog-count").textContent = domain ? `${domain.tasks} tasks` : "–";
    select("#task-dialog-link").href = `https://github.com/Entropyorder/SSLE/tree/main/${task.path}`;
    if (typeof taskDialog.showModal === "function") taskDialog.showModal();
    else taskDialog.setAttribute("open", "");
  }
  select("#task-dialog-close").addEventListener("click", () => taskDialog.close());
  taskDialog.addEventListener("click", event => {
    if (event.target === taskDialog) taskDialog.close();
  });

  const taskGrid = select("#task-grid");
  const taskTemplate = select("#task-template");
  const taskSearch = select("#task-search");
  const taskSort = select("#task-sort");
  const filters = select("#task-filters");
  const filterButton = select("#filter-toggle");
  const reset = select("#reset-tasks");
  const previous = select("#prev-page");
  const next = select("#next-page");
  const perPage = 12;
  let activeDomain = "all";

  function taskCard(task, index) {
    const card = taskTemplate.content.firstElementChild.cloneNode(true);
    card.dataset.domain = task.domain;
    card.style.setProperty("--delay", `${index % 3 * 55}ms`);
    card.href = `https://github.com/Entropyorder/SSLE/tree/main/${task.path}`;
    select("b", card).textContent = task.slug.split("-")[0].toUpperCase();
    select("span", card).textContent = task.domain_label;
    select("h3", card).textContent = task.title;
    select("p", card).textContent = task.brief;
    select("code", card).textContent = task.id;
    const rubric = select(".task-rubric", card);
    if (rubric && task.items != null) rubric.textContent = `${task.items} items · ${task.hardFails} hard-fail`;
    card.addEventListener("click", event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      openTask(task);
    });
    return card;
  }

  function renderTasks(page = 1) {
    const query = taskSearch.value.toLowerCase().trim();
    const results = tasks.filter(task => {
      if (activeDomain !== "all" && task.domain !== activeDomain) return false;
      return !query || [task.title, task.topic, task.brief, task.id, task.name, task.domain_label, task.stage]
        .some(value => value?.toLowerCase().includes(query));
    });
    const order = taskSort.value;
    if (order === "mixed") results.sort((first, second) => first.slug.slice(1, 3).localeCompare(second.slug.slice(1, 3)));
    else results.sort((first, second) => first[order].localeCompare(second[order], "en"));

    const start = (page - 1) * perPage;
    const visible = results.slice(start, start + perPage);
    for (const card of taskGrid.children) revealObserver?.unobserve(card);
    taskGrid.replaceChildren(...visible.map(taskCard));
    for (const card of taskGrid.children) revealObserver?.observe(card);
    if (!results.length) {
      const message = document.createElement("p");
      message.className = "empty";
      message.textContent = "No tasks match your filters. Try another topic or domain.";
      taskGrid.append(message);
    }
    const pages = Math.ceil(results.length / perPage);
    const range = pages > 1 ? `${start + 1}–${start + visible.length} of ` : "";
    select("#task-count").textContent = `${range}${results.length} ${results.length === 1 ? "task" : "tasks"}`;
    reset.hidden = !query && activeDomain === "all";
    select(".pagination").hidden = pages <= 1;
    select("#page-count").textContent = `Page ${page} of ${pages}`;
    previous.disabled = page === 1;
    next.disabled = page === pages;
    previous.onclick = () => changePage(page - 1);
    next.onclick = () => changePage(page + 1);
  }

  function changePage(page) {
    renderTasks(page);
    const top = select("#catalog-tools");
    top.focus({ preventScroll: true });
    top.scrollIntoView();
  }

  function filterByDomain(domain) {
    activeDomain = domain.letter;
    for (const chip of filters.children) chip.setAttribute("aria-pressed", chip.dataset.domain === activeDomain);
    select("span", filterButton).textContent = domain.name;
    if (filterButton.getAttribute("aria-expanded") === "true") {
      toggle(filterButton);
      filterButton.focus({ preventScroll: true });
    }
    renderTasks();
  }

  const all = { letter: "all", name: "All domains", tasks: tasks.length };
  for (const domain of [all, ...domains]) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.dataset.domain = domain.letter;
    chip.setAttribute("aria-pressed", domain === all);
    const count = document.createElement("span");
    count.textContent = domain.tasks;
    chip.append(domain === all ? "All" : domain.name, count);
    chip.addEventListener("click", () => filterByDomain(domain));
    filters.append(chip);
  }
  filterButton.addEventListener("click", () => toggle(filterButton));
  taskSearch.addEventListener("input", () => renderTasks());
  taskSort.addEventListener("change", () => renderTasks());
  reset.addEventListener("click", () => {
    taskSearch.value = "";
    filterByDomain(all);
    taskSearch.focus({ preventScroll: true });
  });

  const artwork = {
    A: ["records", "dossier"], B: ["web", "audit"], C: ["scans", "index"],
    D: ["portal", "panel"], E: ["survey", "form"], F: ["data", "estimates"],
    G: ["data", "note"], H: ["scripts", "audit"], I: ["draft", "writing"], J: ["template", "journal"],
  };
  const explorer = select("#explorer");
  const stageOptions = select("#stage-options");
  const domainOptions = select("#domain-options");
  const domainTasks = select("#domain-tasks");
  const tour = select("#tour");
  const diagram = select(".transformation");
  let selectedDomain;
  let tourTimer;

  function announceDomain() {
    const { name, raw, deliverable, items } = selectedDomain;
    select("#artifact-status").textContent = `${name}. Input: ${raw}. Deliverable: ${deliverable}. ${items} rubric items.`;
  }

  function setTour(playing) {
    if (playing === Boolean(tourTimer)) return;
    clearInterval(tourTimer);
    tourTimer = null;
    if (playing) {
      const start = selectedDomain;
      tourTimer = setInterval(() => {
        const nextIndex = (domains.indexOf(selectedDomain) + 1) % domains.length;
        showDomain(domains[nextIndex]);
        if (selectedDomain === start) setTour(false);
      }, 4500);
    } else announceDomain();
    select("span", tour).textContent = playing ? "Pause tour" : "Play tour";
    select("path", tour).setAttribute("d", playing ? "M10 8v8m4-8v8" : "M10 8l6 4-6 4z");
  }

  function showDomain(domain) {
    const stage = stages.find(item => item.name === domain.stage);
    selectedDomain = domain;
    explorer.style.setProperty("--stage", stage.color);
    for (const button of stageOptions.children) {
      button.setAttribute("aria-pressed", button.dataset.stage === stage.id);
    }
    for (const button of domainOptions.children) {
      button.hidden = !stage.letters.includes(button.dataset.domain);
      button.setAttribute("aria-pressed", button.dataset.domain === domain.letter);
    }
    const [input, output] = artwork[domain.letter];
    select("#input-art").setAttribute("href", `assets/art/artifacts.svg#${input}`);
    select("#output-art").setAttribute("href", `assets/art/artifacts.svg#${output}`);
    select("#raw").textContent = domain.raw;
    select("#deliverable").textContent = domain.deliverable;
    select("#domain-name").textContent = domain.name;
    select("#rubric-count").textContent = `${format.format(domain.items)} rubric items`;
    select("span", domainTasks).textContent = `View ${domain.tasks} tasks`;
    domainTasks.setAttribute("aria-label", `View ${domain.tasks} tasks in ${domain.name}`);
    if (!tourTimer) announceDomain();
    diagram.getAnimations?.({ subtree: true }).forEach(animation => {
      animation.currentTime = 0;
      animation.play();
    });
  }

  function option(parent, code, name, total, domain) {
    const button = document.createElement("button");
    button.type = "button";
    const marker = document.createElement("b");
    marker.textContent = code;
    const title = document.createElement("span");
    title.textContent = name;
    const count = document.createElement("small");
    count.textContent = `${total} tasks`;
    button.append(marker, title, count);
    button.addEventListener("click", () => {
      setTour(false);
      showDomain(domain);
    });
    parent.append(button);
    return button;
  }

  stages.forEach((stage, index) => {
    const first = domains.find(domain => domain.letter === stage.letters[0]);
    const button = option(stageOptions, ["I", "II", "III", "IV"][index], stage.name, stage.count, first);
    button.dataset.stage = stage.id;
    button.style.setProperty("--stage", stage.color);
  });
  for (const domain of domains) {
    option(domainOptions, domain.letter, domain.name, domain.tasks, domain).dataset.domain = domain.letter;
  }
  tour.addEventListener("click", () => setTour(!tourTimer));
  explorer.addEventListener("focusin", () => setTour(false));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) setTour(false);
  });
  domainTasks.addEventListener("click", event => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    setTour(false);
    taskSearch.value = "";
    filterByDomain(selectedDomain);
  });
  showDomain(domains[0]);
  select("#inside").hidden = false;
  select('.nav a[href="#inside"]').hidden = false;

  function countStats() {
    const counters = [...document.querySelectorAll(".stats dd")].map(node => {
      const total = Number(node.textContent.replaceAll(",", ""));
      node.setAttribute("aria-label", node.textContent);
      return { node, total };
    });
    const start = performance.now();
    function tick() {
      const fraction = reducedMotion.matches ? 1 : Math.min((performance.now() - start) / 750, 1);
      for (const { node, total } of counters) {
        node.textContent = format.format(Math.round(total * (1 - (1 - fraction) ** 3)));
      }
      if (fraction < 1) setTimeout(tick, 25);
    }
    tick();
  }

  let revealObserver;
  if ("IntersectionObserver" in window) {
    revealObserver = new IntersectionObserver(entries => {
      for (const { target, isIntersecting } of entries) {
        if (!isIntersecting) continue;
        revealObserver.unobserve(target);
        if (reducedMotion.matches) continue;
        target.classList.add("entered");
        if (target.matches(".stats")) countStats();
      }
    }, { rootMargin: "0px 0px -4%" });
    document.querySelectorAll(".stats, h2, figure, .plot, .metrics, .plate, .catalog-intro img, .heatmap-scroll")
      .forEach(node => revealObserver.observe(node));
    new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) setTour(false);
    }).observe(explorer);
  }
  renderTasks();
  updateNavigation();
})();
