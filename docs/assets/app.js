(() => {
  "use strict";

  document.documentElement.classList.add("js");

  const DATA = window.SSLE_DATA || {};
  const TASKS = window.SSLE_TASKS || [];
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const clamp = (value, min = 0, max = 1) => Math.max(min, Math.min(max, value));
  const fmt = new Intl.NumberFormat("en-US");

  const stageColors = {};
  (DATA.stages || []).forEach((stage) => {
    stage.letters.forEach((letter) => { stageColors[letter] = stage.color; });
  });

  /* ---------- Leaderboard bars ---------- */

  const leaderboardBars = $("#leaderboard-bars");
  if (leaderboardBars && DATA.leaderboard) {
    DATA.leaderboard.forEach((model) => {
      const row = document.createElement("div");
      row.className = "bar-row";

      const label = document.createElement("div");
      label.className = "bar-label";
      label.textContent = model.model;

      const pair = document.createElement("div");
      pair.className = "bar-pair";
      const rvTrack = document.createElement("div");
      rvTrack.className = "bar-track";
      const rvFill = document.createElement("div");
      rvFill.className = "bar-fill";
      rvTrack.appendChild(rvFill);
      const ccTrack = document.createElement("div");
      ccTrack.className = "bar-track";
      const ccFill = document.createElement("div");
      ccFill.className = "bar-fill normal";
      ccTrack.appendChild(ccFill);
      pair.append(rvTrack, ccTrack);

      const rvValue = document.createElement("div");
      rvValue.className = "bar-value";
      rvValue.textContent = model.rv.toFixed(1);
      const ccValue = document.createElement("div");
      ccValue.className = "bar-value";
      ccValue.textContent = model.cc.toFixed(1);

      row.append(label, pair, rvValue, ccValue);
      leaderboardBars.appendChild(row);

      requestAnimationFrame(() => {
        rvFill.style.width = `${model.rv}%`;
        ccFill.style.width = `${model.cc}%`;
      });
    });
  }

  /* ---------- Resource vs. validity scatter ---------- */

  const resourcePlot = $("#resource-plot");
  if (resourcePlot && DATA.leaderboard) {
    const NS = "http://www.w3.org/2000/svg";
    const W = 640;
    const H = 370;
    const margin = { top: 24, right: 26, bottom: 58, left: 58 };
    const plotW = W - margin.left - margin.right;
    const plotH = H - margin.top - margin.bottom;
    const rows = DATA.leaderboard;
    const xMax = 160;
    const yMax = 55;
    const x = (v) => margin.left + (v / xMax) * plotW;
    const y = (v) => margin.top + plotH - (v / yMax) * plotH;
    const maxTokens = Math.max(...rows.map((d) => d.promptTokens || 1));

    const el = (tag, attrs = {}, text = "") => {
      const node = document.createElementNS(NS, tag);
      Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, String(v)));
      if (text) node.textContent = text;
      return node;
    };

    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "presentation", "aria-hidden": "true" });

    // Grid and y ticks
    [0, 10, 20, 30, 40, 50].forEach((tick) => {
      svg.appendChild(el("line", { x1: margin.left, y1: y(tick), x2: W - margin.right, y2: y(tick), class: tick === 0 ? "plot-axis" : "plot-grid" }));
      svg.appendChild(el("text", { x: margin.left - 10, y: y(tick) + 4, class: "plot-tick plot-tick-y" }, tick));
    });
    // X ticks
    [0, 25, 50, 75, 100, 125, 150].forEach((tick) => {
      svg.appendChild(el("line", { x1: x(tick), y1: margin.top, x2: x(tick), y2: margin.top + plotH, class: tick === 0 ? "plot-axis" : "plot-grid" }));
      svg.appendChild(el("text", { x: x(tick), y: margin.top + plotH + 22, class: "plot-tick plot-tick-x" }, tick));
    });

    svg.appendChild(el("text", { x: margin.left + plotW / 2, y: H - 12, class: "plot-label", "text-anchor": "middle" }, "Median agent turns per task"));
    svg.appendChild(el("text", { x: 18, y: margin.top + plotH / 2, class: "plot-label", "text-anchor": "middle", transform: `rotate(-90 18 ${margin.top + plotH / 2})` }, "Mean Research Validity"));

    const points = rows.map((d) => {
      const cx = x(d.turns);
      const cy = y(d.rv);
      const r = 5 + 10 * Math.sqrt((d.promptTokens || 1) / maxTokens);
      return { d, cx, cy, r };
    });
    const offsets = {
      "Claude Fable 5.2": [0, -18, "middle"],
      "GPT-6.2 Astra": [0, -14, "middle"],
      "GPT-6 Astra": [10, 4, "start"],
      "Qwen4-Max": [10, 4, "start"],
      "Gemini 4 Neon": [10, -5, "start"],
      "deepseek-v4.1-flash-1017": [-10, 4, "end"],
      "Claude Opus 5.5": [10, 0, "start"],
      "Gemini 4 Hydrogen": [10, 17, "start"],
      "HY-4": [10, 12, "start"],
      "GLM-5.3": [10, 8, "start"],
    };
    const shortNames = { "deepseek-v4.1-flash-1017": "DeepSeek v4.1" };
    points.forEach((p) => {
      svg.appendChild(el("circle", { cx: p.cx, cy: p.cy, r: p.r, class: "plot-dot" }));
    });
    points.forEach((p) => {
      const [dx, dy, anchor] = offsets[p.d.model] || [10, 4, "start"];
      const label = shortNames[p.d.model] || p.d.model;
      svg.appendChild(el("text", { x: p.cx + dx, y: p.cy + dy, class: "plot-model", "text-anchor": anchor }, label));
    });
    resourcePlot.appendChild(svg);
  }

  /* ---------- Leaderboard table ---------- */

  const resultsBody = $("#results-tbody");
  if (resultsBody && DATA.leaderboard) {
    DATA.leaderboard.forEach((row, index) => {
      const tr = document.createElement("tr");
      const attrs = {
        model: row.model,
        rv: row.rv.toFixed(1),
        rvCi: row.rvCi.map((v) => v.toFixed(1)).join(", "),
        cc: row.cc.toFixed(1),
        ccCi: row.ccCi.map((v) => v.toFixed(1)).join(", "),
        fp: row.fp.toFixed(1),
        positive: `${row.positive}/${DATA.stats.tasks}`,
        turns: row.turns.toFixed(1),
        tokens: fmt.format(row.promptTokens),
      };
      tr.innerHTML = `
        <td>${index + 1}</td>
        <td><span class="model-name">${attrs.model}</span></td>
        <td><strong>${attrs.rv}</strong><span class="ci">[${attrs.rvCi}]</span></td>
        <td>${attrs.cc}<span class="ci">[${attrs.ccCi}]</span></td>
        <td>${attrs.fp}%</td>
        <td>${attrs.positive}</td>
        <td>${attrs.turns}</td>
        <td>${attrs.tokens}</td>
      `;
      resultsBody.appendChild(tr);
    });
  }

  /* ---------- Task briefs ---------- */

  const grid = $("#task-grid");
  const filters = $("#task-filters");
  const search = $("#task-search");
  const count = $("#task-count");
  const moreWrap = $("#task-more");
  const moreBtn = $("#task-more-btn");

  if (grid && filters && TASKS.length) {
    let activeDomain = "all";
    let query = "";
    let limit = 18;

    const allButton = document.createElement("button");
    allButton.type = "button";
    allButton.className = "filter-chip active";
    allButton.dataset.domain = "all";
    allButton.innerHTML = `All <span class="count">${TASKS.length}</span>`;
    filters.appendChild(allButton);

    (DATA.domains || []).forEach((domain) => {
      const n = TASKS.filter((task) => task.domain === domain.letter).length;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "filter-chip";
      button.dataset.domain = domain.letter;
      button.innerHTML = `${domain.letter} · ${domain.name} <span class="count">${n}</span>`;
      filters.appendChild(button);
    });

    const renderTasks = () => {
      grid.innerHTML = "";
      const q = query.trim().toLowerCase();
      const filtered = TASKS.filter((task) => {
        const domainOk = activeDomain === "all" || task.domain === activeDomain;
        if (!domainOk) return false;
        if (!q) return true;
        return [task.title, task.topic, task.brief, task.id, task.name, task.domain_label, task.stage]
          .filter(Boolean)
          .some((value) => value.toLowerCase().includes(q));
      });

      if (count) count.textContent = `${filtered.length} of ${TASKS.length} commissions`;
      const visible = filtered.slice(0, limit);

      visible.forEach((task) => {
        const card = document.createElement("a");
        card.className = "task-card";
        card.href = `https://github.com/Entropyorder/SSLE/tree/main/${task.path}`;
        card.target = "_blank";
        card.rel = "noreferrer";
        card.style.setProperty("--tab", stageColors[task.domain] || "#8c2d2d");

        const top = document.createElement("div");
        top.className = "task-top";
        const domain = document.createElement("span");
        domain.className = "task-domain";
        const badge = document.createElement("b");
        badge.style.background = stageColors[task.domain] || "#8c2d2d";
        badge.textContent = task.domain;
        domain.append(badge, `${task.domain_label} · ${task.stage}`);
        const arrow = document.createElement("span");
        arrow.className = "task-arrow";
        arrow.textContent = "↗";
        top.append(domain, arrow);

        const title = document.createElement("h3");
        title.textContent = task.title || task.slug;

        const brief = document.createElement("p");
        brief.className = "task-brief";
        brief.textContent = task.brief || "Open the task to read the full brief.";

        const slug = document.createElement("div");
        slug.className = "task-slug";
        const name = document.createElement("span");
        name.textContent = task.name;
        slug.append(name, task.id);

        card.append(top, title, brief, slug);
        grid.appendChild(card);
      });

      if (!filtered.length) {
        const empty = document.createElement("div");
        empty.className = "task-empty";
        empty.textContent = "No commissions match this filter.";
        grid.appendChild(empty);
      }

      if (moreWrap && moreBtn) {
        moreWrap.hidden = filtered.length <= limit;
        moreBtn.textContent = `Open more cards (${Math.max(0, filtered.length - limit)} remaining)`;
      }
    };

    filters.addEventListener("click", (event) => {
      const button = event.target.closest(".filter-chip");
      if (!button) return;
      activeDomain = button.dataset.domain;
      limit = 18;
      $$(".filter-chip", filters).forEach((chip) => chip.classList.toggle("active", chip === button));
      renderTasks();
    });

    if (search) {
      search.addEventListener("input", () => {
        query = search.value;
        limit = 18;
        renderTasks();
      });
    }

    if (moreBtn) {
      moreBtn.addEventListener("click", () => {
        limit += 18;
        renderTasks();
      });
    }

    renderTasks();
  }

  /* ---------- Reveal + scroll progress ---------- */

  const revealItems = $$(".reveal");
  if ("IntersectionObserver" in window && revealItems.length) {
    const revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("in");
          revealObserver.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -10% 0px", threshold: 0.08 }
    );
    revealItems.forEach((item) => revealObserver.observe(item));
  } else {
    revealItems.forEach((item) => item.classList.add("in"));
  }

  const progress = $("#progress-line");
  let rafPending = false;
  const updateScroll = () => {
    rafPending = false;
    if (!progress) return;
    const scrollY = window.scrollY || window.pageYOffset;
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    progress.style.width = `${clamp(scrollY / Math.max(docHeight, 1)) * 100}%`;
  };
  window.addEventListener("scroll", () => {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(updateScroll);
  }, { passive: true });
  window.addEventListener("resize", updateScroll);
  updateScroll();
})();
