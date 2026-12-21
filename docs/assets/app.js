(() => {
  "use strict";

  const DATA = window.SSLE_DATA || {};
  const TASKS = window.SSLE_TASKS || [];

  const stageColors = {};
  (DATA.stages || []).forEach((stage) => {
    stage.letters.forEach((letter) => { stageColors[letter] = stage.color; });
  });

  const domainByLetter = {};
  (DATA.domains || []).forEach((domain) => { domainByLetter[domain.letter] = domain; });

  /* ---------- Composition overview ---------- */

  const stageBar = document.getElementById("stage-bar");
  const stageLegend = document.getElementById("stage-legend");
  if (stageBar && DATA.stages) {
    DATA.stages.forEach((stage) => {
      const segment = document.createElement("span");
      segment.style.width = `${(stage.count / DATA.stats.tasks) * 100}%`;
      segment.style.background = stage.color;
      segment.title = `${stage.name}: ${stage.count} tasks`;
      stageBar.appendChild(segment);

      const item = document.createElement("span");
      item.className = "legend-item";
      const dot = document.createElement("i");
      dot.className = "legend-dot";
      dot.style.background = stage.color;
      item.append(dot, `${stage.name} · ${stage.count}`);
      stageLegend.appendChild(item);
    });
  }

  const compositionBody = document.getElementById("composition-tbody");
  if (compositionBody && DATA.stages) {
    DATA.stages.forEach((stage) => {
      const stageRow = document.createElement("tr");
      stageRow.className = "stage-row";
      const stageCell = document.createElement("td");
      stageCell.colSpan = 6;
      stageCell.textContent = `${stage.name} — ${stage.letters.join(" · ")}`;
      stageRow.appendChild(stageCell);
      compositionBody.appendChild(stageRow);

      DATA.domains
        .filter((domain) => stage.letters.includes(domain.letter))
        .forEach((domain) => {
          const row = document.createElement("tr");
          const letterCell = document.createElement("td");
          const badge = document.createElement("span");
          badge.className = "domain-letter";
          badge.style.background = stage.color;
          badge.textContent = domain.letter;
          letterCell.appendChild(badge);

          const nameCell = document.createElement("td");
          nameCell.className = "domain-name";
          nameCell.textContent = domain.name;

          const rawCell = document.createElement("td");
          rawCell.className = "domain-detail";
          rawCell.textContent = domain.raw;

          const deliverableCell = document.createElement("td");
          deliverableCell.className = "domain-detail";
          deliverableCell.textContent = domain.deliverable;

          const tasksCell = document.createElement("td");
          tasksCell.className = "num";
          tasksCell.textContent = domain.tasks;

          const itemsCell = document.createElement("td");
          itemsCell.className = "num";
          itemsCell.textContent = domain.items;

          row.append(letterCell, nameCell, rawCell, deliverableCell, tasksCell, itemsCell);
          compositionBody.appendChild(row);
        });
    });

    const totalRow = document.createElement("tr");
    totalRow.className = "table-total";
    totalRow.innerHTML = `<td></td><td>Total</td><td colspan="2">Ten domains across four stages</td><td class="num">${DATA.stats.tasks}</td><td class="num">${DATA.stats.rubricItems.toLocaleString()} items</td>`;
    compositionBody.appendChild(totalRow);
  }

  /* ---------- Leaderboard bars ---------- */

  const leaderboardBars = document.getElementById("leaderboard-bars");
  if (leaderboardBars && DATA.leaderboard) {
    DATA.leaderboard.forEach((model) => {
      const row = document.createElement("div");
      row.className = "bar-row";

      const label = document.createElement("div");
      label.className = "bar-label";
      label.textContent = model.model;

      const pair = document.createElement("div");
      pair.className = "bar-pair";
      const hardTrack = document.createElement("div");
      hardTrack.className = "bar-track";
      const hardFill = document.createElement("div");
      hardFill.className = "bar-fill";
      hardTrack.appendChild(hardFill);
      const normalTrack = document.createElement("div");
      normalTrack.className = "bar-track";
      const normalFill = document.createElement("div");
      normalFill.className = "bar-fill normal";
      normalTrack.appendChild(normalFill);
      pair.append(hardTrack, normalTrack);

      const hardValue = document.createElement("div");
      hardValue.className = "bar-value";
      hardValue.textContent = model.rv.toFixed(1);
      const normalValue = document.createElement("div");
      normalValue.className = "bar-value";
      normalValue.textContent = model.cc.toFixed(1);

      row.append(label, pair, hardValue, normalValue);
      leaderboardBars.appendChild(row);

      requestAnimationFrame(() => {
        hardFill.style.width = `${model.rv}%`;
        normalFill.style.width = `${model.cc}%`;
      });
    });
  }

  /* ---------- Main results table ---------- */

  const resultsBody = document.getElementById("results-tbody");
  if (resultsBody && DATA.leaderboard) {
    DATA.leaderboard.forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><span class="model-name">${row.model}</span></td>
        <td class="score-cell"><strong>${row.rv.toFixed(1)}</strong><span class="ci">[${row.rvCi[0].toFixed(1)}, ${row.rvCi[1].toFixed(1)}]</span></td>
        <td class="score-cell">${row.cc.toFixed(1)}<span class="ci">[${row.ccCi[0].toFixed(1)}, ${row.ccCi[1].toFixed(1)}]</span></td>
        <td class="score-cell">${row.fp.toFixed(1)}%</td>
        <td class="score-cell">${row.positive}/${DATA.stats.tasks}</td>
      `;
      resultsBody.appendChild(tr);
    });
  }

  /* ---------- Task explorer ---------- */

  const grid = document.getElementById("task-grid");
  const filters = document.getElementById("task-filters");
  const search = document.getElementById("task-search");
  const count = document.getElementById("task-count");
  const moreWrap = document.getElementById("task-more");
  const moreBtn = document.getElementById("task-more-btn");

  if (grid && filters && TASKS.length) {
    let activeDomain = "all";
    let query = "";
    let limit = 18;

    const allButton = document.createElement("button");
    allButton.className = "filter-chip active";
    allButton.dataset.domain = "all";
    allButton.innerHTML = `All <span class="count">${TASKS.length}</span>`;
    filters.appendChild(allButton);

    (DATA.domains || []).forEach((domain) => {
      const n = TASKS.filter((task) => task.domain === domain.letter).length;
      const button = document.createElement("button");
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
        return [task.title, task.id, task.name, task.domain_label, task.stage]
          .filter(Boolean)
          .some((value) => value.toLowerCase().includes(q));
      });

      count.textContent = `${filtered.length} of ${TASKS.length} tasks`;
      const visible = filtered.slice(0, limit);

      visible.forEach((task) => {
        const card = document.createElement("a");
        card.className = "task-card";
        card.href = `https://github.com/Entropyorder/SSLE/tree/main/${task.path}`;
        card.target = "_blank";
        card.rel = "noreferrer";

        const top = document.createElement("div");
        top.className = "task-top";
        const domain = document.createElement("span");
        domain.className = "task-domain";
        const badge = document.createElement("b");
        badge.style.background = stageColors[task.domain] || "#1f3a5f";
        badge.textContent = task.domain;
        domain.append(badge, `${task.domain_label} · ${task.stage}`);
        const arrow = document.createElement("span");
        arrow.className = "task-arrow";
        arrow.textContent = "↗";
        top.append(domain, arrow);

        const title = document.createElement("h3");
        title.textContent = task.title || task.slug;

        const slug = document.createElement("div");
        slug.className = "task-slug";
        const name = document.createElement("span");
        name.textContent = task.name;
        slug.append(name, task.id);

        card.append(top, title, slug);
        grid.appendChild(card);
      });

      if (!filtered.length) {
        const empty = document.createElement("div");
        empty.className = "task-empty";
        empty.textContent = "No tasks match this filter.";
        grid.appendChild(empty);
      }

      if (moreWrap && moreBtn) {
        moreWrap.hidden = filtered.length <= limit;
        moreBtn.textContent = `Show more (${Math.max(0, filtered.length - limit)} remaining)`;
      }
    };

    filters.addEventListener("click", (event) => {
      const button = event.target.closest(".filter-chip");
      if (!button) return;
      activeDomain = button.dataset.domain;
      limit = 18;
      filters.querySelectorAll(".filter-chip").forEach((chip) => chip.classList.toggle("active", chip === button));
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

  /* ---------- Active section in sidebar ---------- */

  const navLinks = Array.from(document.querySelectorAll(".nav-link"));
  const sections = navLinks
    .map((link) => document.querySelector(link.getAttribute("href")))
    .filter(Boolean);

  if ("IntersectionObserver" in window && sections.length) {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          navLinks.forEach((link) => {
            link.classList.toggle("active", link.getAttribute("href") === `#${entry.target.id}`);
          });
        });
      },
      { rootMargin: "-18% 0px -70% 0px", threshold: 0 }
    );
    sections.forEach((section) => observer.observe(section));
  }
})();
