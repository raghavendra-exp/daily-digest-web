const state = {
  archive: null,
  selectedDate: null,
  selectedNewspaperIdx: 0,
  selectedPibCategory: "all",
  searchQuery: "",
};

const els = {
  dateSelect: document.getElementById("date-select"),
  lastUpdatedText: document.getElementById("last-updated-text"),
  searchInput: document.getElementById("search-input"),
  themeToggle: document.getElementById("theme-toggle"),
  tabBtns: document.querySelectorAll(".tab-btn"),
  tabPanels: document.querySelectorAll(".tab-panel"),
  wpNewspaperTabs: document.getElementById("wp-newspaper-tabs"),
  wpEditorialBanner: document.getElementById("wp-editorial-banner"),
  wpGrid: document.getElementById("wp-grid"),
  pibCategoryFilters: document.getElementById("pib-category-filters"),
  pibList: document.getElementById("pib-list"),
  bankingContent: document.getElementById("banking-content"),
  countWp: document.getElementById("count-wp"),
  countPib: document.getElementById("count-pib"),
  countBank: document.getElementById("count-bank"),
};

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function initTheme() {
  const saved = localStorage.getItem("digest-theme") || "dark";
  document.documentElement.setAttribute("data-theme", saved);
  els.themeToggle.textContent = saved === "dark" ? "☀️" : "🌙";
  els.themeToggle.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("digest-theme", next);
    els.themeToggle.textContent = next === "dark" ? "☀️" : "🌙";
  });
}

function speakWord(word) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(word);
  utter.lang = "en-IN";
  utter.rate = 0.9;
  window.speechSynthesis.speak(utter);
}

function getCurrentDay() {
  if (!state.archive || !Array.isArray(state.archive.days)) return null;
  return state.archive.days.find((d) => d.date === state.selectedDate) || state.archive.days[0] || null;
}

function matchesQuery(text) {
  if (!state.searchQuery) return true;
  return String(text || "").toLowerCase().includes(state.searchQuery);
}

function renderDateOptions() {
  const days = (state.archive && state.archive.days) || [];
  els.dateSelect.innerHTML = "";
  if (!days.length) {
    const opt = document.createElement("option");
    opt.textContent = "No archive data yet";
    els.dateSelect.appendChild(opt);
    return;
  }
  days.forEach((d) => {
    const opt = document.createElement("option");
    opt.value = d.date;
    opt.textContent = d.display_date || d.date;
    if (d.date === state.selectedDate) opt.selected = true;
    els.dateSelect.appendChild(opt);
  });
}

function renderWordPower(day) {
  const sections = (day && day.word_power) || [];
  const totalWords = sections.reduce((sum, s) => sum + ((s.words && s.words.length) || 0), 0);
  els.countWp.textContent = totalWords;

  if (!sections.length) {
    els.wpNewspaperTabs.innerHTML = "";
    els.wpEditorialBanner.innerHTML = "";
    els.wpGrid.innerHTML = `<div class="empty-state">No Word Power data stored for this date yet.</div>`;
    return;
  }

  if (state.selectedNewspaperIdx >= sections.length) {
    state.selectedNewspaperIdx = 0;
  }

  els.wpNewspaperTabs.innerHTML = sections
    .map(
      (sec, idx) =>
        `<button class="pill-btn ${idx === state.selectedNewspaperIdx ? "active" : ""}" data-np-idx="${idx}">${escapeHtml(
          sec.newspaper
        )} (${(sec.words || []).length})</button>`
    )
    .join("");

  els.wpNewspaperTabs.querySelectorAll(".pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedNewspaperIdx = Number(btn.dataset.npIdx);
      renderWordPower(day);
    });
  });

  const activeSec = sections[state.selectedNewspaperIdx];
  els.wpEditorialBanner.innerHTML = `
    <div class="editorial-banner">
      <div>
        <div class="meta-label">${escapeHtml(activeSec.newspaper)} &bull; Latest Editorial</div>
        <h2>${escapeHtml(activeSec.editorial_title || "Editorial Vocabulary")}</h2>
      </div>
      ${
        activeSec.editorial_url
          ? `<a class="btn btn-outline" href="${escapeHtml(activeSec.editorial_url)}" target="_blank" rel="noopener noreferrer">Read Full Editorial ↗</a>`
          : ""
      }
    </div>
  `;

  const words = (activeSec.words || []).filter((w) =>
    matchesQuery(`${w.word} ${w.meaning} ${(w.synonyms || []).join(" ")} ${w.sentence}`)
  );

  if (!words.length) {
    els.wpGrid.innerHTML = `<div class="empty-state">No vocabulary words match your search.</div>`;
    return;
  }

  els.wpGrid.innerHTML = words
    .map((w, idx) => {
      const syns = Array.isArray(w.synonyms) ? w.synonyms : [];
      return `
        <article class="vocab-card">
          <div class="vocab-head">
            <div>
              <div class="vocab-word">${idx + 1}. ${escapeHtml((w.word || "").toUpperCase())}</div>
              <div class="vocab-ipa">/${escapeHtml(String(w.ipa || "").replace(/^\/|\/$/g, ""))}/</div>
            </div>
            <button class="speak-btn" data-word="${escapeHtml(w.word)}" title="Listen to pronunciation">🔊 Listen</button>
          </div>
          <p class="vocab-meaning"><strong>Meaning:</strong> ${escapeHtml(w.meaning)}</p>
          <div class="synonym-row">
            ${syns.map((s) => `<span class="syn-chip">${escapeHtml(s)}</span>`).join("")}
          </div>
          <p class="vocab-sentence">"${escapeHtml(w.sentence)}"</p>
        </article>
      `;
    })
    .join("");

  els.wpGrid.querySelectorAll(".speak-btn").forEach((btn) => {
    btn.addEventListener("click", () => speakWord(btn.dataset.word));
  });
}

function renderPibFeeds(day) {
  const pib = (day && day.pib_feeds) || {};
  const rawItems = (pib.highlights && pib.highlights.length ? pib.highlights : pib.items) || [];
  els.countPib.textContent = rawItems.length;

  if (!rawItems.length) {
    els.pibCategoryFilters.innerHTML = "";
    els.pibList.innerHTML = `<div class="empty-state">No PIB Official Feeds recorded for this date.</div>`;
    return;
  }

  const categories = ["all", ...new Set(rawItems.map((it) => it.category || "National Affairs"))];
  if (!categories.includes(state.selectedPibCategory)) {
    state.selectedPibCategory = "all";
  }

  els.pibCategoryFilters.innerHTML = categories
    .map(
      (cat) =>
        `<button class="pill-btn ${cat === state.selectedPibCategory ? "active" : ""}" data-cat="${escapeHtml(
          cat
        )}">${cat === "all" ? "All Ministries & Categories" : escapeHtml(cat)}</button>`
    )
    .join("");

  els.pibCategoryFilters.querySelectorAll(".pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedPibCategory = btn.dataset.cat;
      renderPibFeeds(day);
    });
  });

  const filtered = rawItems.filter((it) => {
    const catOk = state.selectedPibCategory === "all" || (it.category || "National Affairs") === state.selectedPibCategory;
    const queryOk = matchesQuery(`${it.title} ${it.category} ${it.ministry} ${it.summary}`);
    return catOk && queryOk;
  });

  if (!filtered.length) {
    els.pibList.innerHTML = `<div class="empty-state">No PIB releases match your filter or search.</div>`;
    return;
  }

  els.pibList.innerHTML = filtered
    .map(
      (it) => `
      <article class="news-card">
        <div class="news-card-top">
          <span class="badge">${escapeHtml(it.category || "National Affairs")}</span>
          <span class="ministry-tag">${escapeHtml(it.ministry || "Press Information Bureau")}</span>
        </div>
        <h3>${escapeHtml(it.title)}</h3>
        <p>${escapeHtml(it.summary)}</p>
        ${
          it.url
            ? `<a class="news-link" href="${escapeHtml(it.url)}" target="_blank" rel="noopener noreferrer">Open Official PIB Release ↗</a>`
            : ""
        }
      </article>
    `
    )
    .join("");
}

function renderBankingNews(day) {
  const bank = day && day.banking_news;
  if (!bank) {
    els.countBank.textContent = "0";
    els.bankingContent.innerHTML = `<div class="empty-state">India Banking News runs Monday–Friday (weekdays only). Select a weekday date or check back Monday at 8:00 AM IST.</div>`;
    return;
  }

  const stories = (bank.top_stories || []).filter((s) => matchesQuery(`${s.headline} ${s.two_line_summary}`));
  els.countBank.textContent = (bank.top_stories || []).length;
  const kdp = bank.key_data_points || {};
  const terms = (bank.banking_terms || []).filter((t) => matchesQuery(`${t.term} ${t.definition}`));

  els.bankingContent.innerHTML = `
    <div class="banking-grid">
      <div class="panel-box">
        <h2>📊 Key Data Points</h2>
        <div class="metrics-grid">
          <div class="metric-card"><div class="metric-label">Repo Rate</div><div class="metric-value">${escapeHtml(kdp.repo_rate || "Not available")}</div></div>
          <div class="metric-card"><div class="metric-label">CRR</div><div class="metric-value">${escapeHtml(kdp.crr || "Not available")}</div></div>
          <div class="metric-card"><div class="metric-label">SLR</div><div class="metric-value">${escapeHtml(kdp.slr || "Not available")}</div></div>
          <div class="metric-card"><div class="metric-label">CPI Inflation</div><div class="metric-value">${escapeHtml(kdp.cpi_inflation || "Not available")}</div></div>
          <div class="metric-card"><div class="metric-label">Banking Gross NPA</div><div class="metric-value">${escapeHtml(kdp.gross_npa || "Not available")}</div></div>
        </div>
      </div>

      <div class="panel-box">
        <h2>🏛️ RBI &amp; Policy Updates</h2>
        <p style="white-space: pre-line; color: var(--text-muted);">${escapeHtml(bank.rbi_policy_updates || "No updates found.")}</p>
      </div>

      <div class="panel-box">
        <h2>📰 Top Banking Stories</h2>
        <div class="card-list">
          ${
            stories.length
              ? stories
                  .map(
                    (s, idx) => `
                  <article class="news-card" style="box-shadow:none; background: var(--surface-2);">
                    <h3>${idx + 1}. ${escapeHtml(s.headline)}</h3>
                    <p style="white-space: pre-line;">${escapeHtml(s.two_line_summary)}</p>
                  </article>
                `
                  )
                  .join("")
              : `<div class="empty-state">No stories match your search.</div>`
          }
        </div>
      </div>

      <div class="panel-box">
        <h2>💡 Banking Terms of the Day</h2>
        <div class="card-list">
          ${
            terms.length
              ? terms
                  .map(
                    (t, idx) => `
                  <div class="metric-card">
                    <div class="metric-label">${idx + 1}. ${escapeHtml(t.term)}</div>
                    <p style="margin-top:4px; font-size:14px;">${escapeHtml(t.definition)}</p>
                  </div>
                `
                  )
                  .join("")
              : `<div class="empty-state">No banking terms match your search.</div>`
          }
        </div>
      </div>
    </div>
  `;
}

function renderAll() {
  const day = getCurrentDay();
  renderWordPower(day);
  renderPibFeeds(day);
  renderBankingNews(day);
}

function initTabs() {
  els.tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      els.tabBtns.forEach((b) => {
        b.classList.toggle("active", b === btn);
        b.setAttribute("aria-selected", b === btn ? "true" : "false");
      });
      els.tabPanels.forEach((panel) => {
        panel.classList.toggle("active", panel.id === `tab-${target}`);
      });
    });
  });
}

async function loadArchive() {
  try {
    const resp = await fetch("./data/digest.json", { cache: "no-store" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    state.archive = await resp.json();
    state.selectedDate = state.archive.latest_date || (state.archive.days[0] && state.archive.days[0].date) || null;

    if (state.archive.updated_at) {
      const dt = new Date(state.archive.updated_at);
      els.lastUpdatedText.textContent = `Synced: ${dt.toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST`;
    } else {
      els.lastUpdatedText.textContent = "Archive Ready";
    }
    renderDateOptions();
    renderAll();
  } catch (err) {
    els.lastUpdatedText.textContent = "Archive not found";
    els.wpGrid.innerHTML = `<div class="empty-state">Could not load digest archive (${escapeHtml(err.message)}).</div>`;
  }
}

els.dateSelect.addEventListener("change", (e) => {
  state.selectedDate = e.target.value;
  state.selectedNewspaperIdx = 0;
  renderAll();
});

els.searchInput.addEventListener("input", (e) => {
  state.searchQuery = e.target.value.trim().toLowerCase();
  renderAll();
});

initTheme();
initTabs();
loadArchive();
