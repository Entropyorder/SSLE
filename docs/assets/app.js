(() => {
  "use strict";

  document.documentElement.classList.add("js");

  const DATA = window.SSLE_DATA || {};
  const TASKS = window.SSLE_TASKS || [];
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const clamp = (value, min = 0, max = 1) => Math.max(min, Math.min(max, value));

  const stageColors = {};
  (DATA.stages || []).forEach((stage) => {
    stage.letters.forEach((letter) => { stageColors[letter] = stage.color; });
  });

  /* ---------- Menu overlay ---------- */

  const menuBtn = $("#menu-toggle");
  const overlay = $("#menu-overlay");
  const setMenu = (open) => {
    if (!menuBtn || !overlay) return;
    overlay.classList.toggle("open", open);
    overlay.setAttribute("aria-hidden", String(!open));
    menuBtn.setAttribute("aria-expanded", String(open));
    menuBtn.innerHTML = open ? `Close <span class="menu-plus">+</span>` : `Index <span class="menu-plus">+</span>`;
    document.body.classList.toggle("menu-open", open);
  };
  if (menuBtn && overlay) {
    menuBtn.addEventListener("click", () => setMenu(!overlay.classList.contains("open")));
    $$("a", overlay).forEach((link) => link.addEventListener("click", () => setMenu(false)));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") setMenu(false);
    });
  }

  /* ---------- Leaderboard ledger + results table ---------- */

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

      const rvValue = document.createElement("div");
      rvValue.className = "bar-value";
      rvValue.textContent = model.rv.toFixed(1);
      const ccValue = document.createElement("div");
      ccValue.className = "bar-value";
      ccValue.textContent = model.cc.toFixed(1);

      row.append(label, pair, rvValue, ccValue);
      leaderboardBars.appendChild(row);

      requestAnimationFrame(() => {
        hardFill.style.width = `${model.rv}%`;
        normalFill.style.width = `${model.cc}%`;
      });
    });
  }

  const resultsBody = $("#results-tbody");
  if (resultsBody && DATA.leaderboard) {
    DATA.leaderboard.forEach((row) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><span class="model-name">${row.model}</span></td>
        <td><strong>${row.rv.toFixed(1)}</strong><span class="ci">[${row.rvCi[0].toFixed(1)}, ${row.rvCi[1].toFixed(1)}]</span></td>
        <td>${row.cc.toFixed(1)}<span class="ci">[${row.ccCi[0].toFixed(1)}, ${row.ccCi[1].toFixed(1)}]</span></td>
        <td>${row.fp.toFixed(1)}%</td>
        <td>${row.positive}/${DATA.stats.tasks}</td>
      `;
      resultsBody.appendChild(tr);
    });
  }

  /* ---------- Task archive ---------- */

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
        return [task.title, task.id, task.name, task.domain_label, task.stage]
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

  /* ---------- Reveal on scroll ---------- */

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

  /* ---------- Scroll-driven layers ---------- */

  const progress = $("#progress-line");
  const hero = $("#overview");
  const heroArt = $(".hero-art");
  const horizontalScene = $("#benchmark");
  const horizontalTrack = $("#horizontal-track");
  const horizontalBg = $(".horizontal-bg");
  const horizontalCount = $("#horizontal-count");
  const vetoWrap = $(".veto-sticky-wrap");
  const vetoPin = $(".veto-pin");
  const vetoArt = $(".veto-art");
  const vetoCopy = $(".veto-copy");
  const vetoTags = $(".veto-tags");
  const diagHero = $(".diag-hero");
  const diagBg = $(".diag-bg");
  const desktopQuery = window.matchMedia("(min-width: 801px)");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  let rafPending = false;
  const updateScroll = () => {
    rafPending = false;
    const scrollY = window.scrollY || window.pageYOffset;
    const vh = window.innerHeight;
    const docHeight = document.documentElement.scrollHeight - vh;

    if (progress) {
      progress.style.width = `${clamp(scrollY / Math.max(docHeight, 1)) * 100}%`;
    }

    if (hero && heroArt && !reduceMotion.matches) {
      const heroProgress = clamp(scrollY / Math.max(hero.offsetHeight, 1));
      heroArt.style.setProperty("--hero-y", `${heroProgress * 130}px`);
    }

    const isDesktop = desktopQuery.matches;
    if (horizontalScene && horizontalTrack) {
      if (isDesktop) {
        const top = horizontalScene.offsetTop;
        const range = Math.max(horizontalScene.offsetHeight - vh, 1);
        const p = clamp((scrollY - top) / range);
        const max = Math.max(horizontalTrack.scrollWidth - window.innerWidth, 0);
        horizontalTrack.style.transform = `translate3d(${-p * max}px, 0, 0)`;
        if (horizontalBg) horizontalBg.style.setProperty("--h-bg-y", `${(p - 0.5) * -42}px`);
        if (horizontalCount) {
          const index = Math.min(4, Math.floor(p * 4.999));
          horizontalCount.textContent = `0${index + 1} — 05`;
        }
      } else {
        horizontalTrack.style.transform = "";
        if (horizontalBg) horizontalBg.style.setProperty("--h-bg-y", "0px");
        if (horizontalCount) horizontalCount.textContent = "01 — 05";
      }
    }

    if (vetoWrap && vetoPin && isDesktop && !reduceMotion.matches) {
      const top = vetoWrap.offsetTop;
      const range = Math.max(vetoWrap.offsetHeight - vh, 1);
      const p = clamp((scrollY - top) / range);
      if (vetoArt) {
        vetoArt.style.setProperty("--veto-x", `${(p - 0.5) * -48}px`);
        vetoArt.style.setProperty("--veto-y", `${(p - 0.5) * -26}px`);
      }
      if (vetoCopy) vetoCopy.style.setProperty("--veto-copy-y", `${(p - 0.5) * -18}px`);
      if (vetoTags) vetoTags.style.setProperty("--tag-y", `${(p - 0.5) * 24}px`);
    }

    if (diagHero && diagBg && !reduceMotion.matches) {
      const rect = diagHero.getBoundingClientRect();
      const p = clamp((vh - rect.top) / (vh + rect.height));
      diagBg.style.setProperty("--diag-y", `${(p - 0.5) * -38}px`);
    }
  };

  const onScroll = () => {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(updateScroll);
  };

  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  if (desktopQuery.addEventListener) desktopQuery.addEventListener("change", onScroll);
  updateScroll();
})();
