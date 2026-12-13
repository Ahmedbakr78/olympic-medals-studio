/* Olympic Medals Studio - single-page app (no framework, no reloads). */
(() => {
  "use strict";

  // ------------------------------------------------------------------ helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const icon = (name, cls = "icon") => `<svg class="${cls}" aria-hidden="true"><use href="#i-${name}"/></svg>`;
  const clamp = (n, min, max) => Math.min(max, Math.max(min, n));
  const uniq = (values) => Array.from(new Set(values));
  const sum = (values) => values.reduce((a, b) => a + (Number(b) || 0), 0);
  const sortBy = (rows, key, dir = "asc", valueOf = (r) => r[key]) => [...rows].sort((a, b) => {
    const av = valueOf(a), bv = valueOf(b);
    if (typeof av === "number" && typeof bv === "number") return dir === "asc" ? av - bv : bv - av;
    return dir === "asc" ? String(av ?? "").localeCompare(String(bv ?? "")) : String(bv ?? "").localeCompare(String(av ?? ""));
  });

  function normText(value) {
    return String(value ?? "").toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "");
  }
  function arNorm(value) {
    return String(value ?? "")
      .replace(/[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]/g, "")
      .replace(/\u0640/g, "")
      .replace(/[أإآٱ]/g, "ا")
      .replace(/ى/g, "ي").replace(/ؤ/g, "و").replace(/ئ/g, "ي").replace(/ة/g, "ه")
      .replace(/[٠-٩]/g, (d) => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
  }
  const searchNorm = (value) => arNorm(normText(value));

  function debounce(fn, wait = 160) {
    let timer = null;
    return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), wait); };
  }

  // ------------------------------------------------------------------ settings
  const SETTINGS_KEY = "oms.settings.v1";
  const FILTERS_KEY = "oms.filters.v1";
  const WORKSPACE_KEY = "oms.workspace.v1";
  const ACCENTS = {
    amber: { light: "#b45309", dark: "#f0b45b" },
    emerald: { light: "#0f6b53", dark: "#3ddc97" },
    ocean: { light: "#1d4ed8", dark: "#7aa2ff" },
    violet: { light: "#6d28d9", dark: "#b79cff" },
    rose: { light: "#be185d", dark: "#ff8fbf" },
    slate: { light: "#475569", dark: "#a8b7c7" },
  };
  const DEFAULT_SETTINGS = {
    theme: "light", accent: "amber", density: "comfortable", fontScale: 1,
    reduceMotion: false, hideScrollbars: true, chartGrid: true,
    numberFormat: "standard", countryLanguage: "en", showFlags: true,
    defaultGames: "2024", defaultMetric: "medals_per_million", pageSize: 25,
    includeHistorical: true, rememberFilters: true, paletteHints: true, confirmReset: true,
    sidebarCollapsed: false,
  };

  function loadSettings() {
    try {
      const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}");
      return { ...DEFAULT_SETTINGS, ...saved };
    } catch { return { ...DEFAULT_SETTINGS }; }
  }
  function saveSettings() {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(state.settings)); } catch { /* private mode */ }
  }
  function systemDark() { return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches; }
  function effectiveTheme() {
    const t = state.settings.theme;
    return t === "system" ? (systemDark() ? "dark" : "light") : t;
  }
  function applySettings() {
    const s = state.settings;
    const theme = effectiveTheme();
    document.documentElement.dataset.theme = theme;
    document.documentElement.dataset.density = s.density;
    document.documentElement.dataset.motion = s.reduceMotion ? "reduce" : "full";
    document.documentElement.dataset.scrollbars = s.hideScrollbars ? "hide" : "show";
    document.documentElement.dataset.grid = s.chartGrid ? "on" : "off";
    document.documentElement.dataset.sidebar = s.sidebarCollapsed ? "collapsed" : "expanded";
    document.documentElement.style.setProperty("--font-scale", s.fontScale);
    const accent = ACCENTS[s.accent] || ACCENTS.amber;
    document.documentElement.style.setProperty("--accent", theme === "dark" ? accent.dark : accent.light);
    const meta = $('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", theme === "dark" ? "#0a110e" : "#f7f6f2");
    const themeBtn = $("#theme-btn");
    if (themeBtn) {
      themeBtn.querySelector("use").setAttribute("href", theme === "dark" ? "#i-moon" : s.theme === "system" ? "#i-monitor" : "#i-sun");
      themeBtn.title = `Theme: ${theme}${s.theme === "system" ? " (system)" : ""} - press T to toggle`;
    }
    const collapseBtn = $("#sidebar-collapse");
    if (collapseBtn) {
      const collapsed = !!s.sidebarCollapsed;
      collapseBtn.querySelector("use").setAttribute("href", collapsed ? "#i-chevron-right" : "#i-chevron-left");
      collapseBtn.title = collapsed ? "Expand sidebar ([)" : "Collapse sidebar ([)";
      collapseBtn.setAttribute("aria-label", collapsed ? "Expand sidebar" : "Collapse sidebar");
    }
  }
  function toggleTheme() {
    const next = effectiveTheme() === "dark" ? "light" : "dark";
    state.settings.theme = next;
    saveSettings();
    applySettings();
    renderSettings();
    toast(`Theme: ${next}`);
  }

  // ------------------------------------------------------------------ table helpers
  function nf(value, digits = 0) {
    if (value === null || value === undefined || value === "" || Number.isNaN(Number(value))) return "–";
    const n = Number(value);
    return state.settings.numberFormat === "compact"
      ? Charts.compact(n)
      : n.toLocaleString(undefined, { maximumFractionDigits: digits });
  }
  const money = (value, digits = 0) => value === null || value === undefined || Number.isNaN(Number(value)) ? "–" : "$" + nf(value, digits);
  const pct = (value, digits = 1) => value === null || value === undefined || Number.isNaN(Number(value)) ? "–" : (Number(value) * 100).toFixed(digits) + "%";
  const medalCell = (value, color) => `<span style="color:var(${color});font-weight:700">${nf(value)}</span>`;

  function pagerHTML(view, page, pages, total) {
    return `<div class="pagination">
      <span><strong>${nf(total)}</strong> rows</span><span class="grow"></span>
      <button class="btn btn--sm" data-action="page" data-view="${view}" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>${icon("chevron-left", "icon")} Prev</button>
      <span>Page <strong>${page}</strong> / ${pages}</span>
      <button class="btn btn--sm" data-action="page" data-view="${view}" data-page="${page + 1}" ${page >= pages ? "disabled" : ""}>Next ${icon("chevron-right", "icon")}</button>
    </div>`;
  }

  function buildTable(view, columns, rows, opts = {}) {
    const f = state.F[view] || {};
    const sortKey = opts.sortKey ?? f.sort;
    const dir = opts.dir ?? f.dir ?? "desc";
    let sorted = [...rows];
    if (sortKey) {
      const col = columns.find((c) => c.key === sortKey);
      const valueOf = col && col.sortValue ? col.sortValue : (r) => r[sortKey];
      sorted = sortBy(sorted, sortKey, dir, valueOf);
    }
    const size = opts.pageSize || state.settings.pageSize;
    const pages = Math.max(1, Math.ceil(sorted.length / size));
    const page = clamp(Number(f.page) || 1, 1, pages);
    f.page = page;
    const slice = sorted.slice((page - 1) * size, page * size);
    const head = columns.map((c) => `<th class="${c.align === "num" ? "num" : ""} ${c.sortable === false ? "" : "sortable"}" ${c.sortable === false ? "" : `data-action="sort" data-view="${view}" data-key="${c.key}"`}>${esc(c.label)}${sortKey === c.key ? icon(dir === "asc" ? "arrow-up" : "arrow-down") : ""}</th>`).join("");
    const body = slice.length ? slice.map((row) => `<tr>${columns.map((c) => `<td class="${c.align === "num" ? "num" : ""} ${c.wrap ? "wrap" : ""}">${c.render ? c.render(row) : esc(row[c.key] ?? "–")}</td>`).join("")}</tr>`).join("")
      : `<tr><td colspan="${columns.length}" class="table-empty">No rows match these filters.</td></tr>`;
    return {
      html: `<div class="table-wrap"><table class="data-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>${pagerHTML(view, page, pages, sorted.length)}`,
      rows: sorted, page, pages,
    };
  }

  function csvEscape(value) {
    const s = String(value ?? "");
    return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function downloadCSV(filename, columns, rows) {
    const head = columns.map((c) => csvEscape(c.label || c.key)).join(",");
    const body = rows.map((r) => columns.map((c) => csvEscape(c.value ? c.value(r) : r[c.key])).join(",")).join("\n");
    const blob = new Blob([head + "\n" + body], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    toast(`Exported ${filename}`);
  }
  function downloadJSON(filename, payload) {
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  }

  // ------------------------------------------------------------------ app state
  const state = {
    settings: loadSettings(),
    F: {},
    route: "overview",
    palette: { index: 0, items: [] },
    reports: { loaded: null },
  };

  function defaultFilters() {
    const g = state.settings.defaultGames || "2024";
    return {
      medals: { q: "", year: "all", region: "all", type: "all", mapped: "all", host: false, sort: "total", dir: "desc", page: 1 },
      efficiency: { year: g, metric: state.settings.defaultMetric, region: "all", minMedals: 1, topN: 15, historical: state.settings.includeHistorical, sort: state.settings.defaultMetric, dir: "desc", page: 1 },
      compare: { selected: ["EGY", "USA", "CHN", "GBR"], metric: "total", picker: "" },
      egypt: { sort: "games_year", dir: "asc", page: 1 },
      mapping: { q: "", type: "all", mapped: "all", sort: "team_name", dir: "asc", page: 1 },
      indicators: { country: "EGY", metric: "population", from: 1960, to: 2025, page: 1 },
      explorer: { dataset: "medals", q: "", columns: [], page: 1, pageSize: 25 },
      dictionary: { q: "", dataset: "all", page: 1 },
      validation: { filter: "all" },
      figures: {},
      reports: { file: "source_evaluation.md" },
    };
  }
  function loadFilters() {
    try {
      const saved = JSON.parse(localStorage.getItem(FILTERS_KEY) || "{}");
      return saved && typeof saved === "object" ? saved : {};
    } catch { return {}; }
  }
  function persistFilters() {
    if (!state.settings.rememberFilters) return;
    try { localStorage.setItem(FILTERS_KEY, JSON.stringify(state.F)); } catch { /* ignore */ }
  }
  function initFilters() {
    const saved = loadFilters();
    state.F = defaultFilters();
    if (state.settings.rememberFilters && saved && typeof saved === "object") {
      for (const [view, filters] of Object.entries(saved)) {
        if (state.F[view] && filters && typeof filters === "object") state.F[view] = { ...state.F[view], ...filters };
      }
    }
  }
  function resetFilters(view) {
    const defaults = defaultFilters();
    state.F[view] = defaults[view];
    persistFilters();
    renderRoute();
    toast("Filters reset");
  }

  // ------------------------------------------------------------------ data access
  const DB = {};
  const DATA_FILES = ["summary", "medals", "countries", "efficiency", "mapping", "egypt", "validation", "figures", "reports", "dictionary", "indicators"];
  let DATA_LOADED = false;

  async function loadAllData() {
    const results = await Promise.all(DATA_FILES.map(async (name) => {
      const res = await fetch(`/api/data/${name}.json`, { cache: "no-store" });
      if (!res.ok) throw new Error(`Could not load ${name}.json (${res.status})`);
      return [name, await res.json()];
    }));
    for (const [name, payload] of results) DB[name] = payload;
    DATA_LOADED = true;
  }

  function countryMap() {
    const map = new Map();
    for (const c of DB.countries || []) map.set(c.cca3, c);
    return map;
  }
  let COUNTRY_INDEX = null;
  const countryByCode = (code) => (COUNTRY_INDEX || (COUNTRY_INDEX = countryMap())).get(code);
  const countryAr = (code) => countryByCode(code)?.name_ar || "";

  // ------------------------------------------------------------------ modern select
  // Upgrades every native <select class="select"> to a searchable, grouped listbox.
  // The native select stays in the DOM (hidden) so all existing filter/setting
  // logic keeps working through a normal bubbling "change" event.
  let OPEN_SELECT = null;

  function closeModernSelect() {
    if (!OPEN_SELECT) return;
    const { wrap, btn } = OPEN_SELECT;
    if (wrap && wrap.isConnected) {
      wrap.classList.remove("open", "up");
      btn.setAttribute("aria-expanded", "false");
      wrap.querySelector(".mselect-pop")?.remove();
    }
    OPEN_SELECT = null;
  }

  function optionFlag(value) {
    const c = countryByCode(value);
    return c?.flag_emoji ? `<span class="mo-flag">${esc(c.flag_emoji)}</span>` : "";
  }

  function enhanceSelects(root = document) {
    root.querySelectorAll("select.select:not([data-enhanced])").forEach((sel) => {
      if (sel.multiple) return;
      sel.dataset.enhanced = "1";
      sel.classList.add("mselect-native");
      sel.tabIndex = -1;
      sel.setAttribute("aria-hidden", "true");
      const wrap = document.createElement("div");
      wrap.className = "mselect";
      sel.parentNode.insertBefore(wrap, sel);
      wrap.appendChild(sel);
      const label = sel.id ? document.querySelector(`label[for="${sel.id}"]`) : null;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mselect-btn";
      btn.setAttribute("aria-haspopup", "listbox");
      btn.setAttribute("aria-expanded", "false");
      if (label) btn.setAttribute("aria-label", label.textContent.trim());
      btn.innerHTML = `<span class="mselect-value"></span>${icon("chevron-down")}`;
      wrap.appendChild(btn);
      const update = () => {
        const opt = sel.selectedOptions[0];
        btn.querySelector(".mselect-value").innerHTML =
          opt ? `${optionFlag(opt.value)}<span class="mo-text">${esc(opt.textContent.trim())}</span>` : "–";
      };
      update();
      sel._mselectUpdate = update;
      btn.addEventListener("click", () => {
        if (wrap.classList.contains("open")) closeModernSelect();
        else openModernSelect(sel, btn, wrap);
      });
      btn.addEventListener("keydown", (event) => {
        if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
          event.preventDefault();
          openModernSelect(sel, btn, wrap);
        }
      });
    });
  }

  function openModernSelect(sel, btn, wrap) {
    closeModernSelect();
    wrap.classList.add("open");
    btn.setAttribute("aria-expanded", "true");
    const pop = document.createElement("div");
    pop.className = "mselect-pop";
    const showSearch = sel.options.length > 8;
    pop.innerHTML = `${showSearch ? `<div class="mselect-search">${icon("search")}<input type="search" placeholder="Search ${sel.options.length} options…" aria-label="Search options" autocomplete="off"></div>` : ""}<div class="mselect-list" role="listbox"></div>`;
    const list = pop.querySelector(".mselect-list");

    const choose = (value) => {
      sel.value = value;
      closeModernSelect();
      sel.dispatchEvent(new Event("change", { bubbles: true }));
      btn.focus();
    };

    const build = (query = "") => {
      list.innerHTML = "";
      const q = searchNorm(query);
      let visible = 0;
      const addOption = (opt) => {
        const text = opt.textContent.trim();
        const hay = `${text} ${countryAr(opt.value)} ${opt.value}`;
        if (q && !searchNorm(hay).includes(q)) return;
        visible++;
        const item = document.createElement("button");
        item.type = "button";
        item.className = "mselect-option" + (opt.selected ? " selected" : "");
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", String(opt.selected));
        item.dataset.value = opt.value;
        item.innerHTML = `${optionFlag(opt.value)}<span class="mo-text"></span>${opt.selected ? icon("check") : ""}`;
        item.querySelector(".mo-text").textContent = text;
        item.addEventListener("click", () => choose(opt.value));
        list.appendChild(item);
      };
      for (const child of sel.children) {
        if (child.tagName === "OPTGROUP") {
          const groupOptions = [...child.children];
          const matches = groupOptions.filter((o) => !q || searchNorm(`${o.textContent} ${countryAr(o.value)} ${o.value}`).includes(q));
          if (!matches.length) continue;
          const head = document.createElement("div");
          head.className = "mselect-group";
          head.textContent = child.label;
          list.appendChild(head);
          groupOptions.forEach(addOption);
        } else if (child.tagName === "OPTION") {
          addOption(child);
        }
      }
      if (!visible) list.innerHTML = `<div class="mselect-empty">No matches for “${esc(query)}”</div>`;
    };
    build();

    const search = pop.querySelector("input");
    if (search) {
      search.addEventListener("input", () => build(search.value));
      search.addEventListener("keydown", (event) => {
        if (event.key === "Escape") { event.stopPropagation(); closeModernSelect(); btn.focus(); }
        else if (event.key === "Enter") { event.preventDefault(); list.querySelector(".mselect-option")?.click(); }
        else if (event.key === "ArrowDown") { event.preventDefault(); list.querySelector(".mselect-option")?.focus(); }
      });
    }
    list.addEventListener("keydown", (event) => {
      const items = [...list.querySelectorAll(".mselect-option")];
      const index = items.indexOf(document.activeElement);
      if (event.key === "ArrowDown") { event.preventDefault(); (items[index + 1] || items[0])?.focus(); }
      else if (event.key === "ArrowUp") { event.preventDefault(); (items[index - 1] || items[items.length - 1])?.focus(); }
      else if (event.key === "Escape") { event.preventDefault(); closeModernSelect(); btn.focus(); }
      else if (event.key === "Tab") closeModernSelect();
    });

    wrap.appendChild(pop);
    const rect = btn.getBoundingClientRect();
    const popRect = pop.getBoundingClientRect();
    if (rect.bottom + popRect.height > window.innerHeight - 8 && rect.top > popRect.height) wrap.classList.add("up");
    if (rect.left + popRect.width > window.innerWidth - 8) { pop.style.left = "auto"; pop.style.right = "0"; }
    OPEN_SELECT = { wrap, btn };
    if (search) search.focus();
    else (list.querySelector(".mselect-option.selected") || list.querySelector(".mselect-option"))?.focus();
  }

  function countryLabel(row) {
    const code = row.mapped_cca3 || row.cca3;
    if (state.settings.countryLanguage === "ar") {
      const ar = countryAr(code);
      if (ar) return ar;
    }
    return row.mapped_country || row.country_name || row.name_common || row.team_name || "–";
  }
  function flag(row) {
    if (!state.settings.showFlags) return "";
    const code = row.mapped_cca3 || row.cca3;
    return `<span class="flag">${esc(row.flag_emoji || countryByCode(code)?.flag_emoji || "")}</span>`;
  }

  // ------------------------------------------------------------------ shared filters
  function filteredMedals() {
    const f = state.F.medals;
    const q = searchNorm(f.q);
    return (DB.medals || []).filter((r) => {
      if (f.year !== "all" && String(r.games_year) !== String(f.year)) return false;
      if (f.region !== "all" && r.region !== f.region) return false;
      if (f.type !== "all" && !(Number(r[f.type]) > 0)) return false;
      if (f.mapped === "mapped" && !r.mapped_cca3) return false;
      if (f.mapped === "unmapped" && r.mapped_cca3) return false;
      if (f.host && !r.host_marker) return false;
      if (q) {
        const haystack = [r.team_name, r.team_raw, r.mapped_country, r.country_name, r.region, r.subregion, r.games_label, r.mapped_cca3, countryAr(r.mapped_cca3)];
        if (!haystack.some((v) => searchNorm(v).includes(q))) return false;
      }
      return true;
    });
  }
  function filteredEfficiency() {
    const f = state.F.efficiency;
    return (DB.efficiency || []).filter((r) => {
      if (f.year !== "all" && String(r.games_year) !== String(f.year)) return false;
      if (f.region !== "all" && r.region !== f.region) return false;
      if (Number(r.total) < Number(f.minMedals || 0)) return false;
      if (!f.historical && Number(r.historical_team_rows) > 0) return false;
      if ((f.metric === "medals_per_million" || f.metric === "medals_per_billion_gdp") && (r[f.metric] === null || r[f.metric] === undefined || Number.isNaN(Number(r[f.metric])))) return false;
      return true;
    });
  }
  function filteredMapping() {
    const f = state.F.mapping;
    const q = searchNorm(f.q);
    return (DB.mapping || []).filter((r) => {
      if (f.type !== "all" && r.mapping_type !== f.type) return false;
      if (f.mapped === "mapped" && !r.mapped_cca3) return false;
      if (f.mapped === "unmapped" && r.mapped_cca3) return false;
      if (q && !searchNorm([r.team_name, r.mapped_country, r.mapped_cca3, r.mapping_type, r.note].join(" ")).includes(q)) return false;
      return true;
    });
  }

  const GAMES = () => (DB.summary?.games || []).slice().sort((a, b) => a - b);
  const REGIONS = () => uniq((DB.medals || []).map((r) => r.region).filter(Boolean)).sort();

  // ------------------------------------------------------------------ small UI pieces
  const pageHead = (title, sub, actions = "") => `<div class="page-head"><div><h2>${title}</h2><p>${sub}</p></div><div class="page-actions">${actions}</div></div>`;

  function kpi(label, value, sub, iconName, accent = false) {
    return `<div class="kpi ${accent ? "kpi--accent" : ""}"><div class="kpi-top"><span class="kpi-label">${esc(label)}</span><span class="kpi-icon">${icon(iconName)}</span></div><div class="kpi-value">${value}</div><div class="kpi-sub">${sub || ""}</div></div>`;
  }

  function selectFilter(view, key, options, value, label, cls = "") {
    return `<div class="field ${cls}"><label for="f-${view}-${key}">${esc(label)}</label><select class="select" id="f-${view}-${key}" data-filter="${view}.${key}">${options.map((o) => {
      const v = typeof o === "object" ? o.value : o;
      const t = typeof o === "object" ? o.label : o;
      return `<option value="${esc(v)}" ${String(v) === String(value) ? "selected" : ""}>${esc(t)}</option>`;
    }).join("")}</select></div>`;
  }
  function searchFilter(view, key, value, placeholder, wide = true) {
    return `<div class="field ${wide ? "field--wide" : ""}"><label for="f-${view}-${key}">Search</label><div class="search-box">${icon("search")}<input class="input" id="f-${view}-${key}" type="search" placeholder="${esc(placeholder)}" value="${esc(value)}" data-search="${view}.${key}" autocomplete="off"></div></div>`;
  }
  function chipToggle(view, key, value, label, active, iconName = "") {
    return `<button class="chip ${active ? "active" : ""}" data-action="chip" data-view="${view}" data-key="${key}" data-value="${esc(value)}">${iconName ? icon(iconName) : ""}${esc(label)}</button>`;
  }
  function switchFilter(view, key, label, checked) {
    return `<label class="switch"><input type="checkbox" data-filter="${view}.${key}" ${checked ? "checked" : ""}><span class="switch-track"></span>${esc(label)}</label>`;
  }
  function gamesOptions(allLabel = "All Games") {
    return [{ value: "all", label: allLabel }, ...GAMES().map((y) => ({ value: String(y), label: `${y}${y === 2024 ? " (Paris)" : y === 2020 ? " (Tokyo)" : ""}` }))];
  }
  function regionOptions() {
    return [{ value: "all", label: "All regions" }, ...REGIONS().map((r) => ({ value: r, label: r }))];
  }
  function countryOptions() {
    return [...(DB.countries || [])].sort((a, b) => String(a.name_common).localeCompare(String(b.name_common)));
  }

  // ------------------------------------------------------------------ routing
  const ROUTES = {
    overview: { title: "Overview", crumb: "Workspace / Overview", icon: "grid" },
    medals: { title: "Medals explorer", crumb: "Workspace / Medals", icon: "medal" },
    efficiency: { title: "Efficiency lab", crumb: "Workspace / Efficiency", icon: "chart-bar" },
    compare: { title: "Compare builder", crumb: "Workspace / Compare", icon: "compare" },
    egypt: { title: "Egypt case study", crumb: "Case study / Egypt", icon: "egypt" },
    mapping: { title: "Team mapping", crumb: "Data / Team mapping", icon: "git" },
    indicators: { title: "Indicators", crumb: "Data / Indicators", icon: "globe" },
    explorer: { title: "Data explorer", crumb: "Data / Explorer", icon: "table" },
    dictionary: { title: "Data dictionary", crumb: "Data / Dictionary", icon: "book" },
    validation: { title: "Validation", crumb: "Quality / Validation", icon: "shield" },
    figures: { title: "Figures", crumb: "Quality / Figures", icon: "image" },
    reports: { title: "Reports", crumb: "Quality / Reports", icon: "file" },
    features: { title: "Features", crumb: "App / Features", icon: "sparkles" },
    about: { title: "About", crumb: "App / About", icon: "info" },
  };

  function parseRoute() {
    const raw = (location.hash || "").replace(/^#\/?/, "").split("?")[0];
    return ROUTES[raw] ? raw : "overview";
  }
  function navigate(route) {
    if (!ROUTES[route]) route = "overview";
    if (location.hash === `#/${route}`) renderRoute();
    else location.hash = `#/${route}`;
  }

  function setActiveNav(route) {
    $$(".nav-item").forEach((a) => a.classList.toggle("active", a.dataset.route === route));
  }

  function renderRoute() {
    const route = parseRoute();
    state.route = route;
    closeModernSelect();
    setActiveNav(route);
    const meta = ROUTES[route];
    $("#page-title").textContent = meta.title;
    $("#crumb").textContent = meta.crumb;
    closeSidebar();
    const view = VIEWS[route];
    const focusId = document.activeElement && document.activeElement.id ? document.activeElement.id : null;
    const caret = focusId && document.activeElement.setSelectionRange ? document.activeElement.selectionStart : null;
    const root = $("#view");
    if (!DATA_LOADED) {
      root.innerHTML = `<div class="card card-pad"><div class="empty-state">${icon("database")}<h3>Loading the dataset…</h3><p>If this stays empty, run <code>./run.sh</code> and reload.</p></div></div>`;
      return;
    }
    try {
      root.innerHTML = view.render();
      enhanceSelects(root);
      if (view.mount) Promise.resolve(view.mount()).catch((err) => console.error(err));
      window.scrollTo({ top: 0, behavior: "instant" });
      if (focusId) {
        const el = document.getElementById(focusId);
        if (el) { el.focus(); if (caret !== null && el.setSelectionRange) el.setSelectionRange(caret, caret); }
      }
    } catch (err) {
      console.error(err);
      root.innerHTML = `<div class="card card-pad"><div class="empty-state">${icon("alert")}<h3>This view failed to render</h3><p>${esc(err.message)}</p></div></div>`;
    }
  }

  // ------------------------------------------------------------------ markdown
  function imageSrc(src) {
    if (/^https?:/.test(src) || src.startsWith("/")) return src;
    if (src.startsWith("figures/")) return "/figures/" + src.slice("figures/".length);
    return src;
  }
  function inlineMd(text) {
    return esc(text)
      .replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (_, alt, src) => `<img alt="${alt}" src="${esc(imageSrc(src))}" loading="lazy">`)
      .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[\s(])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  }
  function mdToHtml(md) {
    const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
    let html = "";
    let i = 0;
    const isBlockStart = (line) => /^(#{1,6}\s|```|>\s?|\s*[-*]\s+|\s*\d+\.\s+|---+\s*$|\s*\|)/.test(line);
    while (i < lines.length) {
      const line = lines[i];
      if (/^```/.test(line)) {
        const buf = [];
        i++;
        while (i < lines.length && !/^```/.test(lines[i])) { buf.push(lines[i]); i++; }
        i++;
        html += `<pre><code>${esc(buf.join("\n"))}</code></pre>`;
        continue;
      }
      const heading = line.match(/^(#{1,6})\s+(.*)$/);
      if (heading) { html += `<h${heading[1].length}>${inlineMd(heading[2])}</h${heading[1].length}>`; i++; continue; }
      if (/^---+\s*$/.test(line)) { html += "<hr>"; i++; continue; }
      if (/^>\s?/.test(line)) {
        const buf = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) { buf.push(lines[i].replace(/^>\s?/, "")); i++; }
        html += `<blockquote>${inlineMd(buf.join(" "))}</blockquote>`;
        continue;
      }
      if (/^\s*\|/.test(line)) {
        const tableLines = [];
        while (i < lines.length && /^\s*\|/.test(lines[i])) { tableLines.push(lines[i]); i++; }
        if (tableLines.length >= 2 && /^\s*\|?[\s:|-]+\|?\s*$/.test(tableLines[1])) {
          const cells = (row) => row.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
          html += "<table><thead><tr>" + cells(tableLines[0]).map((c) => `<th>${inlineMd(c)}</th>`).join("") + "</tr></thead><tbody>";
          for (const row of tableLines.slice(2)) html += "<tr>" + cells(row).map((c) => `<td>${inlineMd(c)}</td>`).join("") + "</tr>";
          html += "</tbody></table>";
        }
        continue;
      }
      if (/^\s*[-*]\s+/.test(line)) {
        html += "<ul>";
        while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) { html += `<li>${inlineMd(lines[i].replace(/^\s*[-*]\s+/, ""))}</li>`; i++; }
        html += "</ul>";
        continue;
      }
      if (/^\s*\d+\.\s+/.test(line)) {
        html += "<ol>";
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) { html += `<li>${inlineMd(lines[i].replace(/^\s*\d+\.\s+/, ""))}</li>`; i++; }
        html += "</ol>";
        continue;
      }
      if (line.trim() === "") { i++; continue; }
      const buf = [line];
      i++;
      while (i < lines.length && lines[i].trim() !== "" && !isBlockStart(lines[i])) { buf.push(lines[i]); i++; }
      html += `<p>${inlineMd(buf.join(" "))}</p>`;
    }
    return html;
  }

  async function loadReport(file) {
    const host = $("#report-body");
    if (!host) return;
    host.innerHTML = `<p class="muted small">Loading ${esc(file)}…</p>`;
    try {
      const res = await fetch(`/api/reports/${encodeURIComponent(file)}`);
      if (!res.ok) throw new Error(`Report ${file} not found`);
      host.innerHTML = mdToHtml(await res.text());
      state.reports.loaded = file;
      $$(".report-item").forEach((el) => el.classList.toggle("active", el.dataset.file === file));
    } catch (err) {
      host.innerHTML = `<div class="empty-state">${icon("alert")}<h3>Report unavailable</h3><p>${esc(err.message)}</p></div>`;
    }
  }

  // ------------------------------------------------------------------ overlays
  function toast(message) {
    const el = $("#toast");
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => { el.hidden = true; }, 2400);
  }
  function openModal(title, html) {
    $("#modal-title").textContent = title;
    $("#modal-body").innerHTML = html;
    $("#modal").hidden = false;
  }
  function closeModal() { $("#modal").hidden = true; $("#modal-body").innerHTML = ""; }
  function openSettings() {
    closeSidebar();
    renderSettings();
    $("#settings-drawer").classList.add("open");
    $("#settings-drawer").setAttribute("aria-hidden", "false");
    $("#overlay").hidden = false;
  }
  function closeSettings() {
    $("#settings-drawer").classList.remove("open");
    $("#settings-drawer").setAttribute("aria-hidden", "true");
    if (!$("#sidebar").classList.contains("open")) $("#overlay").hidden = true;
  }
  function openSidebar() {
    closeSettings();
    $("#sidebar").classList.add("open");
    $("#overlay").hidden = false;
    $("#sidebar-open").setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
  }
  function closeSidebar() {
    $("#sidebar").classList.remove("open");
    $("#sidebar-open")?.setAttribute("aria-expanded", "false");
    if (!$("#settings-drawer").classList.contains("open")) $("#overlay").hidden = true;
    document.body.style.overflow = "";
  }
  function closeOverlays() {
    closeModal(); closeSettings(); closeSidebar(); closeModernSelect();
    const palette = $("#palette");
    if (!palette.hidden) { palette.hidden = true; }
  }

  // ------------------------------------------------------------------ settings drawer
  function seg(key, value, options) {
    return `<div class="segmented">${options.map((o) => `<button type="button" class="${String(o.value) === String(value) ? "active" : ""}" data-setting="${key}" data-value="${esc(o.value)}" title="${esc(o.label)}">${o.icon ? icon(o.icon) : ""}${o.text ? esc(o.text) : ""}</button>`).join("")}</div>`;
  }
  function sw(key, checked) {
    return `<label class="switch"><input type="checkbox" data-setting="${key}" ${checked ? "checked" : ""}><span class="switch-track"></span></label>`;
  }
  function sel(key, value, options) {
    return `<select class="select" data-setting="${key}">${options.map((o) => `<option value="${esc(o.value)}" ${String(o.value) === String(value) ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select>`;
  }
  function settingRow(label, hint, control) {
    return `<div class="setting"><div class="setting-label"><strong>${esc(label)}</strong>${hint ? `<small>${esc(hint)}</small>` : ""}</div><div class="setting-control">${control}</div></div>`;
  }
  function settingsGroup(title, iconName, rows) {
    return `<section class="settings-group"><h3>${icon(iconName)}${esc(title)}</h3>${rows.join("")}</section>`;
  }

  function renderSettings() {
    const s = state.settings;
    const host = $("#settings-body");
    if (!host) return;
    const accentSwatches = Object.entries(ACCENTS).map(([key, pair]) => `<button type="button" class="swatch ${s.accent === key ? "active" : ""}" style="background:${effectiveTheme() === "dark" ? pair.dark : pair.light}" data-setting="accent" data-value="${key}" title="${key}"></button>`).join("");
    const games = [{ value: "all", label: "All Games" }, ...GAMES().map((y) => ({ value: String(y), label: String(y) }))];
    host.innerHTML = `
      <div class="account-card">
        <span class="avatar">GA</span>
        <div style="min-width:0"><strong>Guest analyst</strong><small>Local workspace · nothing leaves this device</small></div>
      </div>
      <div class="setting mt-sm"><div class="setting-label"><strong>Workspace ID</strong><small class="mono">${esc(workspaceId())}</small></div><div class="setting-control"><button class="btn btn--sm" data-action="copy-workspace">${icon("copy")} Copy</button></div></div>
      ${settingsGroup("Appearance", "palette", [
        settingRow("Theme", "Light, dark or follow the system", seg("theme", s.theme, [{ value: "light", label: "Light", icon: "sun" }, { value: "dark", label: "Dark", icon: "moon" }, { value: "system", label: "System", icon: "monitor" }])),
        settingRow("Accent", "Highlight colour across charts and chips", `<div class="swatches">${accentSwatches}</div>`),
        settingRow("Density", "Spacing of cards and table rows", seg("density", s.density, [{ value: "compact", label: "Compact", icon: "minus" }, { value: "comfortable", label: "Comfort", icon: "layout" }, { value: "spacious", label: "Spacious", icon: "plus" }])),
        settingRow("Collapsible sidebar", "Icon rail on desktop; persists between visits (press [)", sw("sidebarCollapsed", s.sidebarCollapsed)),
        settingRow("Font size", "Scale the whole interface", `<input type="range" min="0.9" max="1.2" step="0.05" value="${s.fontScale}" data-setting="fontScale"><span class="tiny mono" id="font-scale-value">${Math.round(s.fontScale * 100)}%</span>`),
        settingRow("Reduce motion", "Turns off every transition and animation", sw("reduceMotion", s.reduceMotion)),
        settingRow("Hide scrollbars", "Keep scrolling, hide the bars", sw("hideScrollbars", s.hideScrollbars)),
        settingRow("Chart grid lines", "Show the faint guide lines in charts", sw("chartGrid", s.chartGrid)),
      ])}
      ${settingsGroup("Data preferences", "sliders", [
        settingRow("Default Games", "Starting year for Games views", sel("defaultGames", s.defaultGames, games)),
        settingRow("Default efficiency metric", "What the efficiency lab ranks by", sel("defaultMetric", s.defaultMetric, [{ value: "medals_per_million", label: "Medals per million" }, { value: "medals_per_billion_gdp", label: "Medals per $B GDP" }, { value: "total", label: "Total medals" }, { value: "gold", label: "Gold medals" }])),
        settingRow("Rows per page", "Table page size", sel("pageSize", s.pageSize, [10, 15, 25, 50, 100].map((n) => ({ value: n, label: `${n} rows` })))),
        settingRow("Number format", "Plain or shortened numbers", seg("numberFormat", s.numberFormat, [{ value: "standard", label: "Standard" }, { value: "compact", label: "Compact" }])),
        settingRow("Country names", "English or Arabic where available", seg("countryLanguage", s.countryLanguage, [{ value: "en", label: "EN" }, { value: "ar", label: "AR" }])),
        settingRow("Show flags", "Flag emoji beside countries", sw("showFlags", s.showFlags)),
        settingRow("Include historical teams", "Successor teams (USSR, East Germany, ...) in efficiency rankings", sw("includeHistorical", s.includeHistorical)),
      ])}
      ${settingsGroup("Behaviour", "zap", [
        settingRow("Remember filters", "Keep each view's filters between visits", sw("rememberFilters", s.rememberFilters)),
        settingRow("Palette hints", "Show keyboard hints in the command palette", sw("paletteHints", s.paletteHints)),
        settingRow("Confirm reset", "Ask before wiping all settings", sw("confirmReset", s.confirmReset)),
      ])}
      ${settingsGroup("Storage & account", "database", [
        settingRow("Export settings", "Download a JSON copy", `<button class="btn btn--sm" data-action="export-settings">${icon("download")} Export</button>`),
        settingRow("Import settings", "Restore from a JSON file", `<button class="btn btn--sm" data-action="import-settings">${icon("upload")} Import</button>`),
        settingRow("Reset everything", "Back to factory defaults", `<button class="btn btn--sm btn--danger" data-action="reset-settings">${icon("trash")} Reset</button>`),
      ])}
      ${settingsGroup("About", "info", [
        settingRow("Version", "Built from the course pipeline output", `<span class="badge">v1.0</span>`),
        settingRow("Data snapshot", esc(DB.summary?.generated_at_utc || "not loaded"), `<span class="badge badge--ok">${icon("check")} local</span>`),
      ])}
      <input type="file" id="settings-import" accept="application/json" hidden>
    `;
    enhanceSelects(host);
  }
  function workspaceId() {
    let id = null;
    try { id = localStorage.getItem(WORKSPACE_KEY); } catch { /* ignore */ }
    if (!id) {
      id = "OMS-" + Math.random().toString(36).slice(2, 8).toUpperCase();
      try { localStorage.setItem(WORKSPACE_KEY, id); } catch { /* ignore */ }
    }
    return id;
  }
  function commitSettings(lazy = false) {
    saveSettings();
    applySettings();
    if (!lazy) renderSettings();
    renderRoute();
  }

  // ------------------------------------------------------------------ command palette
  function paletteItems(query) {
    const q = searchNorm(query);
    const items = [];
    for (const [route, meta] of Object.entries(ROUTES)) {
      if (!q || searchNorm(meta.title).includes(q)) items.push({ group: "Pages", label: meta.title, icon: meta.icon, hint: "Open page", run: () => navigate(route) });
    }
    const seen = new Set();
    const countries = sortBy((DB.efficiency || []).filter((r) => r.cca3 && !seen.has(r.cca3) && seen.add(r.cca3)), "total", "desc");
    for (const c of countries.slice(0, 80)) {
      if (q && !searchNorm(`${c.country_name} ${c.cca3}`).includes(q)) continue;
      items.push({ group: "Countries", label: c.country_name, icon: "flag", hint: c.cca3, run: () => { state.F.medals.q = c.country_name; state.F.medals.page = 1; navigate("medals"); } });
    }
    for (const year of GAMES()) {
      if (q && !String(year).includes(q)) continue;
      items.push({ group: "Games", label: `${year} Summer Olympics`, icon: "calendar", hint: "Filter medals", run: () => { state.F.medals.year = String(year); state.F.medals.page = 1; navigate("medals"); } });
    }
    return items.slice(0, 60);
  }
  function renderPalette() {
    const query = $("#palette-input").value;
    const items = paletteItems(query);
    state.palette.items = items;
    state.palette.index = clamp(state.palette.index, 0, Math.max(items.length - 1, 0));
    let html = "";
    let lastGroup = null;
    items.forEach((item, index) => {
      if (item.group !== lastGroup) { html += `<div class="palette-group">${esc(item.group)}</div>`; lastGroup = item.group; }
      html += `<button class="palette-item ${index === state.palette.index ? "active" : ""}" data-palette-index="${index}">${icon(item.icon)}<span>${esc(item.label)}</span><small>${esc(item.hint || "")}</small></button>`;
    });
    if (!items.length) html = `<div class="empty-state">${icon("search")}<h3>Nothing found</h3><p>Try a country, Games year or page name.</p></div>`;
    $("#palette-results").innerHTML = html;
  }
  function openPalette() {
    $("#palette").hidden = false;
    $("#palette-input").value = "";
    state.palette.index = 0;
    renderPalette();
    setTimeout(() => $("#palette-input").focus(), 0);
  }
  function runPalette(index) {
    const item = state.palette.items[index];
    if (!item) return;
    $("#palette").hidden = true;
    item.run();
  }

  // ------------------------------------------------------------------ views
  const VIEWS = {};

  // ---------- Overview
  VIEWS.overview = {
    render() {
      const medals = DB.medals || [];
      const summary = DB.summary || {};
      const counts = summary.row_counts || {};
      const recent = String(summary.twist?.recent_games_year || 2024);
      const recentRows = (DB.efficiency || []).filter((r) => String(r.games_year) === recent && Number(r.total) > 0);
      const top = sortBy(recentRows, "total", "desc").slice(0, 6);
      const leaders = sortBy(recentRows.filter((r) => r.medals_per_million != null), "medals_per_million", "desc").slice(0, 6);
      const byGames = GAMES().map((year) => ({ label: String(year), value: sum(medals.filter((r) => r.games_year === year).map((r) => r.total)) }));
      const passed = DB.validation.filter((c) => c.passed).length;
      const egypt = DB.egypt;
      return `
      ${pageHead("Olympic medal intelligence",
        `All ${GAMES().length} Summer Games, ${GAMES()[0]}–${GAMES().slice(-1)[0]}, joined with population and GDP. Built for questions about size, wealth and medal efficiency, with ${esc(summary.twist?.case_study_label || "Egypt")} as the case study.`,
        `<button class="btn" data-action="goto" data-route="reports">${icon("file")} Reports</button><button class="btn btn--primary" data-action="goto" data-route="medals">${icon("medal")} Explore medals</button>`)}
      <section class="hero">
        <div style="display:flex;gap:18px;align-items:center;min-width:0">
          <span class="hero-mark">${icon("medal")}</span>
          <div><h2>Which countries win more than their size and wealth suggest?</h2>
          <p>Medals per million people and per billion dollars of GDP, computed from ${nf(medals.length)} medal rows and matched country-year indicators. No imputation: missing indicators stay visible.</p></div>
        </div>
        <div class="hero-side">
          <div class="hero-stat"><strong>${nf(counts.games)}</strong><span>Summer Games</span></div>
          <div class="hero-stat"><strong>${nf(counts.medals_final)}</strong><span>Medal rows</span></div>
          <div class="hero-stat"><strong>${nf(counts.countries)}</strong><span>Countries</span></div>
          <div class="hero-stat"><strong>${passed}/${DB.validation.length}</strong><span>Checks passed</span></div>
        </div>
      </section>
      <div class="kpi-grid">
        ${kpi("Total medals awarded", nf(sum(medals.map((r) => r.total))), `across ${GAMES().length} Games`, "trophy")}
        ${kpi("Countries on the podium", nf(uniq(medals.filter((r) => r.mapped_cca3).map((r) => r.mapped_cca3)).length), "with at least one mapped team", "flag")}
        ${kpi("Historical teams mapped", nf((DB.mapping || []).filter((r) => r.mapped_cca3).length), `${(DB.mapping || []).filter((r) => !r.mapped_cca3).length} stay unmapped`, "git")}
        ${kpi("Egypt medals", nf(egypt.total_medals), `G ${egypt.gold} · S ${egypt.silver} · B ${egypt.bronze}`, "egypt", true)}
      </div>
      <div class="two-col mt">
        <div class="chart-card">
          <h3>Medals awarded over time</h3>
          <p>Total medals per Summer Games, all teams. Host years with more events award more medals.</p>
          <div id="chart-over-games" class="mt-sm"></div>
        </div>
        <div class="card">
          <div class="card-head"><div><h3>Efficiency leaders · ${recent}</h3><p>Medals per million people</p></div><button class="btn btn--sm btn--ghost" data-action="goto" data-route="efficiency">Open ${icon("arrow-right")}</button></div>
          <div class="card-body">
            <div class="list-rows">${leaders.map((r, i) => `<div class="list-row"><span class="rank">${i + 1}</span><span class="flag">${esc(r.flag_emoji || "")}</span><span class="name">${esc(r.country_name)}</span><span class="value">${nf(r.medals_per_million, 2)}</span></div>`).join("") || "<p class='muted small'>No indicator data for this Games.</p>"}</div>
            <p class="mini-note">Per million = total medals ÷ (population ÷ 1,000,000), using the population of the Games year.</p>
          </div>
        </div>
      </div>
      <div class="two-col mt">
        <div class="card">
          <div class="card-head"><div><h3>Top medal countries · ${recent}</h3><p>Total medals in the most recent Games</p></div></div>
          <div class="card-body"><div id="chart-top-medals"></div></div>
        </div>
        <div class="card">
          <div class="card-head"><div><h3>Egypt snapshot</h3><p>Case study country</p></div><button class="btn btn--sm btn--ghost" data-action="goto" data-route="egypt">Details ${icon("arrow-right")}</button></div>
          <div class="card-body">
            <div class="stat-line"><strong>${nf(egypt.total_medals)}</strong><span>medals in ${egypt.games_with_medals} Games</span></div>
            <div class="divider"></div>
            <div class="pill-row"><span class="badge badge--accent">${icon("trophy")} Best: ${egypt.best_games}</span><span class="badge">Gold ${egypt.gold}</span><span class="badge">Silver ${egypt.silver}</span><span class="badge">Bronze ${egypt.bronze}</span></div>
            <p class="mini-note">Egypt's 1960 row is the United Arab Republic, mapped to Egypt with a reviewed note. Teams with no current country stay in the medal table but out of country rankings.</p>
            <div class="divider"></div>
            <div class="flex between"><span class="small muted">Validation</span><span class="badge badge--ok">${icon("check")} ${passed}/${DB.validation.length} passed</span></div>
            <div class="progress mt-sm"><span style="width:${(passed / DB.validation.length) * 100}%"></span></div>
          </div>
        </div>
      </div>`;
    },
    mount() {
      Charts.line($("#chart-over-games"), [{ name: "Medals", values: GAMES().map((y) => sum((DB.medals || []).filter((r) => r.games_year === y).map((r) => r.total))) }], GAMES().map(String), { height: 260, digits: 0 });
      const recent = String(DB.summary?.twist?.recent_games_year || 2024);
      const rows = sortBy((DB.efficiency || []).filter((r) => String(r.games_year) === recent && Number(r.total) > 0), "total", "desc").slice(0, 8);
      Charts.hbar($("#chart-top-medals"), rows.map((r) => ({ label: r.country_name, value: r.total })), { rowH: 25, labelWidth: 150, digits: 0 });
    },
  };

  // ---------- Medals explorer
  VIEWS.medals = {
    render() {
      const f = state.F.medals;
      const rows = filteredMedals();
      const top = sortBy(uniq(rows.filter((r) => r.mapped_cca3).map((r) => r.mapped_cca3)).map((code) => ({
        code, label: countryByCode(code)?.name_common || code, flag: countryByCode(code)?.flag_emoji || "",
        value: sum(rows.filter((r) => r.mapped_cca3 === code).map((r) => r.total)),
      })), "value", "desc").slice(0, 10);
      const columns = [
        { key: "games_year", label: "Games", render: (r) => `<strong>${r.games_year}</strong>` },
        { key: "team_name", label: "Team", render: (r) => `${esc(r.team_name)}${r.host_marker ? ` <span class="badge badge--accent" title="Host nation">${icon("pin")} host</span>` : ""}` },
        { key: "mapped_country", label: "Country", render: (r) => r.mapped_cca3 ? `${flag(r)} ${esc(countryLabel(r))}` : `<span class="badge badge--warn">no current country</span>` },
        { key: "region", label: "Region", render: (r) => esc(r.region || "–") },
        { key: "gold", label: "Gold", align: "num", render: (r) => medalCell(r.gold, "--gold") },
        { key: "silver", label: "Silver", align: "num", render: (r) => medalCell(r.silver, "--silver") },
        { key: "bronze", label: "Bronze", align: "num", render: (r) => medalCell(r.bronze, "--bronze") },
        { key: "total", label: "Total", align: "num", render: (r) => `<strong>${nf(r.total)}</strong>` },
        { key: "rank_official", label: "Rank", align: "num", render: (r) => nf(r.rank_official) },
      ];
      const table = buildTable("medals", columns, rows);
      return `
      ${pageHead("Medals explorer", "Every medal row from 30 Wikipedia tables, with host markers, historical names and reviewed country mappings kept intact.",
        `<button class="btn" data-action="export" data-view="medals">${icon("download")} CSV</button><button class="btn" data-action="reset" data-view="medals">${icon("refresh")} Reset</button>`)}
      <div class="card card-pad mb">
        <div class="filter-bar">
          ${searchFilter("medals", "q", f.q, "Team, country, region…")}
          ${selectFilter("medals", "year", gamesOptions(), f.year, "Games")}
          ${selectFilter("medals", "region", regionOptions(), f.region, "Region")}
          ${selectFilter("medals", "type", [{ value: "all", label: "Any medal" }, { value: "gold", label: "Won gold" }, { value: "silver", label: "Won silver" }, { value: "bronze", label: "Won bronze" }], f.type, "Medal type")}
          ${selectFilter("medals", "mapped", [{ value: "all", label: "All teams" }, { value: "mapped", label: "Mapped only" }, { value: "unmapped", label: "No country" }], f.mapped, "Country mapping")}
          <div class="filter-actions">${switchFilter("medals", "host", "Host only", f.host)}</div>
        </div>
      </div>
      <div class="kpi-grid mb">
        ${kpi("Rows in view", nf(rows.length), `of ${nf(DB.medals.length)} total`, "table")}
        ${kpi("Medals in view", nf(sum(rows.map((r) => r.total))), "gold + silver + bronze", "medal")}
        ${kpi("Countries in view", nf(uniq(rows.filter((r) => r.mapped_cca3).map((r) => r.mapped_cca3)).length), "distinct mapped countries", "flag")}
        ${kpi("Host-nation rows", nf(rows.filter((r) => r.host_marker).length), "marked with * on Wikipedia", "pin", true)}
      </div>
      <div class="chart-card mb"><h3>Top 10 countries in this view</h3><p>Total medals after the current filters.</p><div id="chart-medals-top" class="mt-sm"></div></div>
      ${table.html}`;
    },
    mount() {
      const rows = filteredMedals();
      const grouped = uniq(rows.filter((r) => r.mapped_cca3).map((r) => r.mapped_cca3)).map((code) => ({
        label: countryByCode(code)?.name_common || code,
        value: sum(rows.filter((r) => r.mapped_cca3 === code).map((r) => r.total)),
      }));
      Charts.hbar($("#chart-medals-top"), sortBy(grouped, "value", "desc").slice(0, 10), { rowH: 24, labelWidth: 150, digits: 0 });
    },
  };

  // ---------- Efficiency lab
  VIEWS.efficiency = {
    render() {
      const f = state.F.efficiency;
      const rows = filteredEfficiency();
      const metric = f.metric;
      const metricLabel = { medals_per_million: "Medals per million", medals_per_billion_gdp: "Medals per $B GDP", total: "Total medals", gold: "Gold medals" }[metric];
      const ranked = sortBy(rows, metric, "desc");
      const columns = [
        { key: "rank", label: "#", render: (r) => { const i = ranked.indexOf(r); return `<span class="badge">${i + 1}</span>`; }, sortable: false },
        { key: "country_name", label: "Country", render: (r) => `${flag(r)} ${esc(countryLabel(r))}` },
        { key: "games_year", label: "Games", align: "num" },
        { key: "total", label: "Medals", align: "num", render: (r) => `<strong>${nf(r.total)}</strong>` },
        { key: "population_year", label: "Population", align: "num", render: (r) => nf(r.population_year) },
        { key: "gdp_year", label: "GDP", align: "num", render: (r) => money(r.gdp_year) },
        { key: "medals_per_million", label: "Per million", align: "num", render: (r) => `<strong>${nf(r.medals_per_million, 3)}</strong>` },
        { key: "medals_per_billion_gdp", label: "Per $B GDP", align: "num", render: (r) => nf(r.medals_per_billion_gdp, 3) },
        { key: "historical_team_rows", label: "Historical rows", align: "num", render: (r) => Number(r.historical_team_rows) > 0 ? `<span class="badge badge--warn">${r.historical_team_rows}</span>` : `<span class="muted">0</span>` },
      ];
      const table = buildTable("efficiency", columns, rows, { sortKey: f.sort, dir: f.dir });
      const topItem = ranked[0];
      return `
      ${pageHead("Efficiency lab", "Medals per million people and per billion dollars of GDP. Rankings are a filterable builder: change the Games, metric, region, minimum medals or top-N.",
        `<button class="btn" data-action="export" data-view="efficiency">${icon("download")} CSV</button><button class="btn" data-action="reset" data-view="efficiency">${icon("refresh")} Reset</button>`)}
      <div class="card card-pad mb">
        <div class="filter-bar">
          ${selectFilter("efficiency", "year", gamesOptions(), f.year, "Games")}
          ${selectFilter("efficiency", "region", regionOptions(), f.region, "Region")}
          ${selectFilter("efficiency", "minMedals", [0, 1, 2, 3, 5, 10].map((n) => ({ value: n, label: n === 0 ? "Any medals" : `≥ ${n} medals` })), f.minMedals, "Minimum medals")}
          ${selectFilter("efficiency", "topN", [5, 10, 15, 20, 30].map((n) => ({ value: n, label: `Top ${n}` })), f.topN, "Chart size")}
          <div class="field"><label>Metric</label><div class="segmented">${[["medals_per_million", "Per million"], ["medals_per_billion_gdp", "Per $B GDP"], ["total", "Total"], ["gold", "Gold"]].map(([v, t]) => `<button class="${f.metric === v ? "active" : ""}" data-action="eff-metric" data-value="${v}">${t}</button>`).join("")}</div></div>
          <div class="filter-actions">${switchFilter("efficiency", "historical", "Historical teams", f.historical)}</div>
        </div>
      </div>
      <div class="kpi-grid mb">
        ${kpi("Countries ranked", nf(rows.length), `${metricLabel} · ${f.year === "all" ? "all Games" : f.year}`, "flag")}
        ${kpi("Leader", topItem ? `${topItem.flag_emoji || ""} ${esc(topItem.country_name)}` : "–", topItem ? nf(topItem[metric], 3) + " " + metricLabel.toLowerCase() : "no rows", "trophy", true)}
        ${kpi("Median per million", nf(median(rows.map((r) => r.medals_per_million).filter((v) => v != null)), 3), "across the filtered rows", "activity")}
        ${kpi("With indicators", nf(rows.filter((r) => r.population_year != null && r.gdp_year != null).length), "population and GDP both present", "database")}
      </div>
      <div class="chart-card mb"><h3>Top ${f.topN} · ${metricLabel}</h3><p>${f.year === "all" ? "All Games" : f.year + " Summer Olympics"}${f.region !== "all" ? " · " + esc(f.region) : ""}. Only countries with at least ${f.minMedals} medal(s).</p><div id="chart-eff" class="mt-sm"></div></div>
      ${table.html}`;
    },
    mount() {
      const f = state.F.efficiency;
      const rows = sortBy(filteredEfficiency(), f.metric, "desc").slice(0, Number(f.topN));
      const metricLabel = { medals_per_million: "per million", medals_per_billion_gdp: "per $B GDP", total: "medals", gold: "gold" }[f.metric];
      Charts.hbar($("#chart-eff"), rows.map((r) => ({ label: countryLabel(r), value: r[f.metric] })), { rowH: 24, labelWidth: 156, digits: 3, unit: ` ${metricLabel}` });
    },
  };

  // ---------- Compare builder
  VIEWS.compare = {
    render() {
      const f = state.F.compare;
      const selected = f.selected;
      const years = GAMES();
      const picker = `<div class="field field--wide"><label for="compare-picker">Add a country</label><div class="flex"><select class="select" id="compare-picker">${countryOptions().map((c) => `<option value="${c.cca3}" ${selected.includes(c.cca3) ? "disabled" : ""}>${esc(c.name_common)} (${c.cca3})</option>`).join("")}</select><button class="btn" data-action="compare-add">${icon("plus")} Add</button></div></div>`;
      const chips = selected.map((code) => {
        const c = countryByCode(code);
        return `<span class="chip active">${esc(c?.flag_emoji || "")} ${esc(c?.name_common || code)}<button data-action="compare-remove" data-cca3="${code}" title="Remove" style="display:inline-flex">${icon("close")}</button></span>`;
      }).join("");
      const metric = f.metric;
      const metricLabel = { total: "Total medals", gold: "Gold medals", medals_per_million: "Medals per million", medals_per_billion_gdp: "Medals per $B GDP" }[metric];
      const rows = compareRows(selected, metric);
      const columns = [{ key: "games_year", label: "Games" }, ...selected.map((code) => {
        const c = countryByCode(code);
        return { key: code, label: `${c?.flag_emoji || ""} ${c?.name_common || code}`, align: "num", render: (r) => nf(r[code], 3) };
      })];
      const table = buildTable("compare", columns, rows, { sortKey: "games_year", dir: "asc", pageSize: 50 });
      return `
      ${pageHead("Compare builder", "Put up to six countries head to head across every Games. Switch between raw medals and size/wealth-adjusted metrics.",
        `<button class="btn" data-action="compare-clear">${icon("trash")} Clear</button><button class="btn" data-action="export" data-view="compare">${icon("download")} CSV</button>`)}
      <div class="card card-pad mb">
        <div class="filter-bar">
          ${picker}
          <div class="field"><label>Metric</label><div class="segmented">${[["total", "Total"], ["gold", "Gold"], ["medals_per_million", "Per million"], ["medals_per_billion_gdp", "Per $B GDP"]].map(([v, t]) => `<button class="${metric === v ? "active" : ""}" data-action="compare-metric" data-value="${v}">${t}</button>`).join("")}</div></div>
        </div>
        <div class="chips mt-sm">${chips || `<span class="muted small">No countries selected yet.</span>`}</div>
      </div>
      ${selected.length ? `<div class="chart-card mb"><h3>${metricLabel} over time</h3><p>Each line is one country. Gaps mean the country has no medals or no indicator for that Games.</p><div id="chart-compare" class="mt-sm"></div></div>
      ${table.html}` : `<div class="card card-pad"><div class="empty-state">${icon("compare")}<h3>Pick countries to compare</h3><p>Select a country above and press Add. Up to six at once.</p></div></div>`}`;
    },
    mount() {
      const f = state.F.compare;
      const selected = f.selected;
      if (!selected.length) return;
      const years = GAMES();
      const series = selected.map((code) => {
        const rows = compareRows([code], f.metric);
        const byYear = new Map(rows.map((r) => [r.games_year, r[code]]));
        const c = countryByCode(code);
        return { name: c?.name_common || code, values: years.map((y) => byYear.get(y) ?? null) };
      });
      if ($("#chart-compare")) Charts.line($("#chart-compare"), series, years.map(String), { height: 300, digits: 2 });
    },
  };

  function compareRows(selected, metric) {
    const years = GAMES();
    if (metric === "total" || metric === "gold") {
      const rows = years.map((year) => {
        const row = { games_year: year };
        for (const code of selected) {
          row[code] = sum((DB.medals || []).filter((m) => m.games_year === year && m.mapped_cca3 === code).map((m) => m[metric]));
        }
        return row;
      });
      return rows;
    }
    const eff = new Map((DB.efficiency || []).map((r) => [`${r.cca3}-${r.games_year}`, r]));
    return years.map((year) => {
      const row = { games_year: year };
      for (const code of selected) row[code] = eff.get(`${code}-${year}`)?.[metric] ?? null;
      return row;
    });
  }

  // ---------- Egypt
  VIEWS.egypt = {
    render() {
      const e = DB.egypt;
      const rows = e.by_games || [];
      const columns = [
        { key: "games_year", label: "Games" },
        { key: "gold", label: "Gold", align: "num", render: (r) => medalCell(r.gold, "--gold") },
        { key: "silver", label: "Silver", align: "num", render: (r) => medalCell(r.silver, "--silver") },
        { key: "bronze", label: "Bronze", align: "num", render: (r) => medalCell(r.bronze, "--bronze") },
        { key: "total", label: "Total", align: "num", render: (r) => `<strong>${nf(r.total)}</strong>` },
        { key: "population_year", label: "Population", align: "num", render: (r) => nf(r.population_year) },
        { key: "gdp_year", label: "GDP", align: "num", render: (r) => money(r.gdp_year) },
        { key: "medals_per_million", label: "Per million", align: "num", render: (r) => nf(r.medals_per_million, 3) },
      ];
      const table = buildTable("egypt", columns, rows, { sortKey: "games_year", dir: "asc", pageSize: 50 });
      const africa2024 = sortBy((DB.efficiency || []).filter((r) => r.region === "Africa" && r.games_year === 2024), "total", "desc");
      const africaRank = africa2024.findIndex((r) => r.cca3 === "EGY") + 1;
      return `
      ${pageHead("Egypt · case study", "Egypt's whole Olympic medal history, including the 1960 United Arab Republic team, joined to population and GDP for context.",
        `<button class="btn" data-action="export" data-view="egypt">${icon("download")} CSV</button><button class="btn" data-action="goto" data-route="medals" data-query="Egypt">${icon("medal")} Medal rows</button>`)}
      <div class="kpi-grid mb">
        ${kpi("Total medals", nf(e.total_medals), `${e.games_with_medals} Games with a medal`, "trophy", true)}
        ${kpi("Gold / Silver / Bronze", `${e.gold} / ${e.silver} / ${e.bronze}`, "all-time split", "medal")}
        ${kpi("Best Games", nf(e.best_games), "highest single-Games total", "star")}
        ${kpi("Africa rank 2024", africaRank ? `#${africaRank}` : "–", africaRank ? `of ${africa2024.length} African teams with medals` : "no medals in 2024", "flag")}
      </div>
      <div class="two-col mb">
        <div class="chart-card"><h3>Medals by Games</h3><p>Gold, silver and bronze stacked for every Games where Egypt won a medal.</p><div id="chart-egypt" class="mt-sm"></div></div>
        <div class="chart-card"><h3>Medals per million people</h3><p>Only Games with World Bank population (1960+). Earlier Games show medals without an indicator.</p><div id="chart-egypt-eff" class="mt-sm"></div></div>
      </div>
      <div class="card card-pad mb">
        <div class="flex between flex-wrap"><h3 style="font-size:.9rem">${icon("info")} Reading the Egypt rows</h3><span class="badge badge--accent">reviewed mapping</span></div>
        <p class="small muted mt-sm">Egypt appears under its own name in most Games and as <strong>United Arab Republic</strong> in 1960. The mapping keeps the original team name and adds <code>EGY</code> as the current country. The 1928–1948 rows predate the World Bank indicators, which start in 1960.</p>
      </div>
      ${table.html}`;
    },
    mount() {
      const rows = DB.egypt.by_games || [];
      Charts.stackedBar($("#chart-egypt"), rows.map((r) => ({ label: String(r.games_year), gold: r.gold, silver: r.silver, bronze: r.bronze })), ["gold", "silver", "bronze"], { height: 280 });
      Charts.line($("#chart-egypt-eff"), [{ name: "Per million", values: rows.map((r) => r.medals_per_million ?? null) }], rows.map((r) => String(r.games_year)), { height: 280, digits: 3 });
    },
  };

  // ---------- Team mapping
  VIEWS.mapping = {
    render() {
      const f = state.F.mapping;
      const rows = filteredMapping();
      const all = DB.mapping || [];
      const types = uniq(all.map((r) => r.mapping_type)).sort();
      const columns = [
        { key: "team_name", label: "Original team name", render: (r) => `<strong>${esc(r.team_name)}</strong>` },
        { key: "mapped_country", label: "Mapped to", render: (r) => r.mapped_cca3 ? `${flag({ cca3: r.mapped_cca3 })} ${esc(countryLabel(r))} <span class="muted tiny">${esc(r.mapped_cca3)}</span>` : `<span class="badge badge--warn">no current country</span>` },
        { key: "mapping_type", label: "Type", render: (r) => `<span class="badge ${r.mapping_type === "multinational" || r.mapping_type === "defunct" ? "badge--warn" : ""}">${esc(r.mapping_type)}</span>` },
        { key: "mapping_method", label: "Method" },
        { key: "confidence", label: "Conf.", align: "num", render: (r) => nf(r.confidence, 1) },
        { key: "fuzzy_score", label: "Fuzzy", align: "num", render: (r) => `<span title="${esc(r.fuzzy_candidate || "")} · ${esc(r.fuzzy_decision || "")}">${nf(r.fuzzy_score, 1)}</span>` },
        { key: "reviewed", label: "Reviewed", render: (r) => r.reviewed ? `<span class="badge badge--ok">${icon("check")} yes</span>` : `<span class="badge badge--warn">needs review</span>` },
        { key: "n_rows", label: "Rows", align: "num" },
        { key: "games_years_seen", label: "Games seen", wrap: true },
        { key: "note", label: "Reason", wrap: true },
      ];
      const table = buildTable("mapping", columns, rows, { sortKey: f.sort, dir: f.dir });
      const successor = all.filter((r) => ["Soviet Union", "Unified Team", "ROC", "United Team of Germany", "East Germany", "West Germany", "United Arab Republic", "Serbia and Montenegro", "FR Yugoslavia"].includes(r.team_name));
      return `
      ${pageHead("Team mapping", "Historical and renamed teams never lose their original name. Every decision is reviewed and carries a reason; teams with no single successor stay unmapped on purpose.",
        `<button class="btn" data-action="export" data-view="mapping">${icon("download")} CSV</button><button class="btn" data-action="reset" data-view="mapping">${icon("refresh")} Reset</button>`)}
      <div class="kpi-grid mb">
        ${kpi("Distinct team names", nf(all.length), "across 30 Games", "users")}
        ${kpi("Mapped", nf(all.filter((r) => r.mapped_cca3).length), "to a current country", "check-circle", true)}
        ${kpi("Unmapped", nf(all.filter((r) => !r.mapped_cca3).length), "multinational or multi-successor", "alert")}
        ${kpi("Renamed or successor", nf(all.filter((r) => ["renamed", "successor"].includes(r.mapping_type)).length), "kept with the original name", "git")}
      </div>
      <div class="card card-pad mb">
        <div class="filter-bar">
          ${searchFilter("mapping", "q", f.q, "Team, country, reason…")}
          ${selectFilter("mapping", "type", [{ value: "all", label: "All types" }, ...types.map((t) => ({ value: t, label: t }))], f.type, "Mapping type")}
          ${selectFilter("mapping", "mapped", [{ value: "all", label: "All teams" }, { value: "mapped", label: "Mapped" }, { value: "unmapped", label: "Unmapped" }], f.mapped, "Status")}
        </div>
      </div>
      <div class="card mb">
        <div class="card-head"><div><h3>${icon("git")} Historical-team playbook</h3><p>The rows the defense asks about: USSR, Unified Team, ROC, the two Germanys and the UAR.</p></div></div>
        <div class="card-body"><div class="stack">${successor.map((r) => `<div class="list-row" style="border-bottom:1px solid var(--border);padding-bottom:8px"><span class="badge">${esc(r.team_name)}</span>${icon("arrow-right")}<span class="badge ${r.mapped_cca3 ? "badge--ok" : "badge--warn"}">${esc(r.mapped_cca3 || "unmapped")}</span><span class="small muted" style="flex:1 1 220px;min-width:0">${esc(r.note)}</span></div>`).join("")}</div></div>
      </div>
      ${table.html}`;
    },
  };

  // ---------- Indicators
  VIEWS.indicators = {
    render() {
      const f = state.F.indicators;
      const fromYear = Math.min(Number(f.from), 2025);
      f.to = clamp(Number(f.to), fromYear, 2025);
      const toYear = Number(f.to);
      const fromChoices = [1960, 1965, 1970, 1975, 1980, 1985, 1990, 1995, 2000, 2005, 2010, 2015, 2020, 2025];
      const toChoices = [];
      for (let y = fromYear; y <= 2025; y += 5) toChoices.push(y);
      if (toChoices[toChoices.length - 1] !== 2025) toChoices.push(2025);
      if (!toChoices.includes(toYear)) toChoices.push(toYear);
      toChoices.sort((a, b) => a - b);
      const countries = countryOptions();
      const grouped = {};
      for (const c of countries) (grouped[c.region || "Other"] ||= []).push(c);
      const options = Object.entries(grouped).sort(([a], [b]) => a.localeCompare(b)).map(([region, list]) => `<optgroup label="${esc(region)}">${list.map((c) => `<option value="${c.cca3}" ${c.cca3 === f.country ? "selected" : ""}>${esc(c.name_common)}</option>`).join("")}</optgroup>`).join("");
      const metricLabel = f.metric === "gdp" ? "GDP (current US$)" : "Population";
      const rows = (DB.indicators || []).filter((r) => r.cca3 === f.country && Number(r.year) >= fromYear && Number(r.year) <= toYear);
      const valid = rows.filter((r) => r[f.metric] != null);
      const latest = valid[valid.length - 1];
      const columns = [
        { key: "year", label: "Year", align: "num" },
        { key: "population", label: "Population", align: "num", render: (r) => nf(r.population) },
        { key: "gdp", label: "GDP (US$)", align: "num", render: (r) => money(r.gdp) },
        { key: "indicator_date_utc", label: "Date (UTC)", render: (r) => `<span class="mono tiny">${esc(r.indicator_date_utc || "–")}</span>` },
      ];
      const table = buildTable("indicators", columns, rows, { sortKey: "year", dir: "asc", pageSize: 50 });
      const country = countryByCode(f.country);
      return `
      ${pageHead("Indicators", "Population and GDP for every country-year in the World Bank bulk files. Blanks are not imputed; regional aggregates were rejected with a reason.",
        `<button class="btn" data-action="export" data-view="indicators">${icon("download")} CSV</button>`)}
      <div class="card card-pad mb">
        <div class="filter-bar">
          <div class="field field--wide"><label for="ind-country">Country</label><select class="select" id="ind-country" data-filter="indicators.country">${options}</select></div>
          <div class="field"><label>Metric</label><div class="segmented"><button class="${f.metric === "population" ? "active" : ""}" data-action="ind-metric" data-value="population">Population</button><button class="${f.metric === "gdp" ? "active" : ""}" data-action="ind-metric" data-value="gdp">GDP</button></div></div>
          ${selectFilter("indicators", "from", fromChoices.map((y) => ({ value: y, label: `From ${y}` })), fromYear, "From year", "field--tiny")}
          ${selectFilter("indicators", "to", toChoices.map((y) => ({ value: y, label: `To ${y}` })), toYear, "To year", "field--tiny")}
          <div class="field"><label>Range</label><div class="range-chip">${fromYear}<span>→</span>${toYear}<em>${toYear - fromYear + 1} ${toYear - fromYear === 0 ? "yr" : "yrs"}</em></div></div>
        </div>
      </div>
      <div class="kpi-grid mb">
        ${kpi("Country", `${country?.flag_emoji || ""} ${esc(country?.name_common || f.country)}`, `${country?.region || ""} · ${country?.subregion || ""}`, "flag")}
        ${kpi("Latest " + metricLabel, latest ? (f.metric === "gdp" ? money(latest[f.metric]) : nf(latest[f.metric])) : "–", latest ? `in ${latest.year}` : "no data in range", "chart-line", true)}
        ${kpi("Years with data", nf(valid.length), `of ${nf(rows.length)} rows in range`, "calendar")}
        ${kpi("Missing in range", nf(rows.length - valid.length), "kept as missing, never imputed", "alert")}
      </div>
      <div class="chart-card mb"><h3>${esc(country?.name_common || f.country)} · ${metricLabel}</h3><p>${fromYear}–${toYear}, annual World Bank values.</p><div id="chart-indicator" class="mt-sm"></div></div>
      ${table.html}`;
    },
    mount() {
      const f = state.F.indicators;
      const rows = (DB.indicators || []).filter((r) => r.cca3 === f.country && Number(r.year) >= Number(f.from) && Number(r.year) <= Number(f.to));
      Charts.line($("#chart-indicator"), [{ name: f.metric, values: rows.map((r) => r[f.metric] ?? null) }], rows.map((r) => String(r.year)), { height: 300, digits: 0 });
    },
  };

  // ---------- Explorer
  const DATASETS = [
    { key: "medals", label: "Olympic medals", data: () => DB.medals || [] },
    { key: "countries", label: "Countries", data: () => DB.countries || [] },
    { key: "indicators", label: "Indicators", data: () => DB.indicators || [] },
    { key: "efficiency", label: "Efficiency ranking", data: () => DB.efficiency || [] },
    { key: "mapping", label: "Team mapping", data: () => DB.mapping || [] },
  ];
  VIEWS.explorer = {
    render() {
      const f = state.F.explorer;
      const dataset = DATASETS.find((d) => d.key === f.dataset) || DATASETS[0];
      const all = dataset.data();
      const allColumns = all.length ? Object.keys(all[0]) : [];
      const selected = f.columns && f.columns.length ? f.columns : allColumns.slice(0, 8);
      const q = searchNorm(f.q);
      const filtered = q ? all.filter((r) => Object.values(r).some((v) => searchNorm(v).includes(q))) : all;
      const columns = selected.map((key) => ({ key, label: key, render: (r) => typeof r[key] === "number" ? nf(r[key], 3) : esc(r[key] ?? "–") }));
      const table = buildTable("explorer", columns, filtered, { pageSize: Number(f.pageSize) });
      return `
      ${pageHead("Data explorer", "All five published datasets in one builder: pick a dataset, choose columns, search every value, page through it and export exactly what you see.",
        `<button class="btn" data-action="export" data-view="explorer">${icon("download")} CSV</button>`)}
      <div class="card card-pad mb">
        <div class="filter-bar">
          ${selectFilter("explorer", "dataset", DATASETS.map((d) => ({ value: d.key, label: `${d.label} (${d.data().length} rows)` })), f.dataset, "Dataset")}
          ${searchFilter("explorer", "q", f.q, "Search every column…")}
          ${selectFilter("explorer", "pageSize", [10, 25, 50, 100].map((n) => ({ value: n, label: `${n} rows` })), f.pageSize, "Page size", "field--tiny")}
        </div>
        <div class="mt-sm"><span class="field-label">Columns</span><div class="col-picker mt-sm">${allColumns.map((key) => `<button class="chip ${selected.includes(key) ? "active" : ""}" data-action="explorer-column" data-col="${esc(key)}">${selected.includes(key) ? icon("check") : icon("plus")}${esc(key)}</button>`).join("")}</div></div>
      </div>
      <div class="flex between flex-wrap mb"><span class="small muted"><strong>${nf(filtered.length)}</strong> rows · ${selected.length} of ${allColumns.length} columns</span><span class="badge">${esc(dataset.label)}</span></div>
      ${table.html}`;
    },
  };

  // ---------- Dictionary
  VIEWS.dictionary = {
    render() {
      const f = state.F.dictionary;
      const rows = (DB.dictionary || []).filter((r) => {
        if (f.dataset !== "all" && r.dataset !== f.dataset) return false;
        const q = searchNorm(f.q);
        return !q || searchNorm([r.dataset, r.column, r.description, r.source].join(" ")).includes(q);
      });
      const datasets = uniq((DB.dictionary || []).map((r) => r.dataset));
      const columns = [
        { key: "dataset", label: "Dataset", render: (r) => `<span class="badge">${esc(r.dataset)}</span>` },
        { key: "column", label: "Column", render: (r) => `<code class="mono">${esc(r.column)}</code>` },
        { key: "dtype", label: "Type" },
        { key: "description", label: "Description", wrap: true },
        { key: "source", label: "Source", render: (r) => `<span class="tag">${esc(r.source)}</span>` },
      ];
      const table = buildTable("dictionary", columns, rows, { sortKey: "dataset", dir: "asc", pageSize: 50 });
      return `
      ${pageHead("Data dictionary", "Every published column, its type, what it means and where it came from.", "")}
      <div class="card card-pad mb"><div class="filter-bar">${searchFilter("dictionary", "q", f.q, "Column, description, source…")}${selectFilter("dictionary", "dataset", [{ value: "all", label: "All datasets" }, ...datasets.map((d) => ({ value: d, label: d }))], f.dataset, "Dataset")}</div></div>
      ${table.html}`;
    },
  };

  // ---------- Validation
  VIEWS.validation = {
    render() {
      const f = state.F.validation;
      const rows = DB.validation || [];
      const passed = rows.filter((c) => c.passed).length;
      const shown = rows.filter((c) => f.filter === "all" || (f.filter === "passed" ? c.passed : !c.passed));
      return `
      ${pageHead("Validation", "Nineteen automated checks covering medal arithmetic, uniqueness, mapping, indicators, provenance hashes and row reconciliation.",
        `<span class="badge ${passed === rows.length ? "badge--ok" : "badge--bad"}">${icon(passed === rows.length ? "check-circle" : "alert")} ${passed}/${rows.length} passed</span>`)}
      <div class="card card-pad mb">
        <div class="flex between flex-wrap"><div><h3 style="font-size:.95rem">${passed === rows.length ? "All checks passed" : `${rows.length - passed} checks need attention`}</h3><p class="small muted mt-sm">Every final row is traced to a raw snapshot; raw files are re-hashed against MANIFEST.csv.</p></div><div class="stat-line"><strong>${Math.round((passed / rows.length) * 100)}%</strong><span>healthy</span></div></div>
        <div class="progress mt"><span style="width:${(passed / rows.length) * 100}%"></span></div>
      </div>
      <div class="segmented mb">${[["all", `All ${rows.length}`], ["passed", `Passed ${passed}`], ["failed", `Failed ${rows.length - passed}`]].map(([v, t]) => `<button class="${f.filter === v ? "active" : ""}" data-action="val-filter" data-value="${v}">${t}</button>`).join("")}</div>
      <div class="check-grid">
        ${shown.map((c) => `<div class="check-card"><span class="check-icon ${c.passed ? "ok" : "bad"}">${icon(c.passed ? "check" : "x-circle")}</span><div style="min-width:0"><h4>${esc(c.check)}</h4><p>${esc(c.description)}</p>${c.detail ? `<p class="tiny mono">${esc(c.detail)}</p>` : ""}</div><span class="check-meta">${c.passed ? "pass" : "fail"}<br>${nf(c.failing_rows)} rows</span></div>`).join("")}
      </div>
      <div class="card card-pad mt"><div class="flex between flex-wrap"><span class="small muted">${icon("terminal")} Re-run only this stage from the saved data:</span><code class="mono small">./run.sh --stage validate</code></div></div>`;
    },
  };

  // ---------- Figures
  VIEWS.figures = {
    render() {
      return `
      ${pageHead("Figures", "Six figures generated by the pipeline with pandas plotting. Numbers come from the data, never typed by hand.", "")}
      <div class="figure-grid">
        ${(DB.figures || []).map((fig) => `<figure class="figure-card" data-action="figure" data-file="${esc(fig.file)}" data-title="${esc(fig.title)}" data-finding="${esc(fig.finding)}" style="margin:0">
          <img src="/figures/${esc(fig.file)}" alt="${esc(fig.title)}" loading="lazy">
          <figcaption class="figure-meta"><h4>${esc(fig.title)}</h4><p>${esc(fig.finding)}</p></figcaption>
        </figure>`).join("")}
      </div>`;
    },
  };

  // ---------- Reports
  VIEWS.reports = {
    render() {
      const f = state.F.reports;
      return `
      ${pageHead("Reports", "The written record: source evaluation, quality, integration, validation and visualization notes. Rendered from Markdown, straight from the pipeline.", "")}
      <div class="split">
        <div class="card card-pad">
          <div class="report-list">${(DB.reports || []).map((r) => `<button class="report-item ${r.file === f.file ? "active" : ""}" data-action="report" data-file="${esc(r.file)}">${icon("file")}<span>${esc(r.title)}</span>${icon("chevron-right")}</button>`).join("")}</div>
          <div class="divider"></div>
          <button class="btn btn--sm" data-action="download-report" data-file="${esc(f.file)}">${icon("download")} Download .md</button>
        </div>
        <article class="card card-pad md" id="report-body"></article>
      </div>`;
    },
    mount() { loadReport(state.F.reports.file); },
  };

  // ---------- Features
  const FEATURE_GROUPS = [
    { title: "Navigation & workspace", icon: "grid", items: [
      ["Fixed sidebar", "Grouped navigation with active states on every screen", "layout"],
      ["Mobile drawer", "The same sidebar as a fixed off-canvas drawer with overlay", "menu"],
      ["Command palette", "Ctrl/Cmd+K jumps to pages, countries and Games", "command"],
      ["Deep links", "Hash routes with back/forward support and no reloads", "external"],
      ["Silent reload", "Refresh the dataset in place, with no spinner or animation", "refresh"],
      ["Keyboard shortcuts", "⌘K, T, /, ? and Esc across the app", "keyboard"],
      ["Breadcrumbs", "Context in the top bar and a linked footer", "chevron-right"],
      ["Responsive layout", "Works from small phones to wide desktops", "monitor"],
    ] },
    { title: "Explorers & builders", icon: "sliders", items: [
      ["Medals explorer", "Search, Games, region, medal type, mapping and host filters", "medal"],
      ["Sortable tables", "Every table sorts and paginates without a reload", "table"],
      ["Efficiency lab", "Metric switch, minimum medals, region, top-N and historical toggle", "chart-bar"],
      ["Compare builder", "Up to six countries head to head across all Games", "compare"],
      ["Egypt case study", "KPIs, stacked medals, per-capita line and Africa rank", "egypt"],
      ["Team mapping explorer", "Reviewed historical names with reasons and status", "git"],
      ["Indicators explorer", "Population/GDP by country and year range", "globe"],
      ["Data explorer", "Five datasets, column picker, global search, CSV export", "table"],
      ["Modern dropdowns", "Searchable, grouped, flag-aware listboxes with full keyboard support", "filter"],
      ["Data dictionary", "Every column documented with type and source", "book"],
      ["Validation center", "19 checks with pass/fail cards and details", "shield"],
      ["Figures gallery", "Pipeline figures with findings and a lightbox", "image"],
      ["Reports reader", "Markdown rendered, downloadable, no page reload", "file"],
    ] },
    { title: "Charts & data", icon: "chart-line", items: [
      ["Custom SVG charts", "Bars, horizontal bars, lines, stacked bars and log scatter", "activity"],
      ["Log-scale scatter", "Medals against GDP without squashing small economies", "percent"],
      ["Tooltips", "Native accessible titles on every mark", "info"],
      ["Sorted categories", "Chart ordering follows the value, not the source order", "arrow-down"],
      ["Tabular numerals", "Numbers align in tables and KPIs", "hash"],
      ["Flags & Arabic names", "Country labels in English or Arabic, normalised search", "flag"],
      ["Compact numbers", "Plain or abbreviated number formatting", "type"],
      ["CSV export", "Export exactly the rows and columns in view", "download"],
    ] },
    { title: "Design & accessibility", icon: "palette", items: [
      ["Light / dark / system", "Three-way theme with a persisted choice", "sun"],
      ["Six accent palettes", "Amber, emerald, ocean, violet, rose and slate", "palette"],
      ["Three densities", "Compact, comfortable and spacious", "layout"],
      ["Font scaling", "90% to 120% interface scale", "type"],
      ["Reduced motion", "Disables every transition and animation", "zap"],
      ["Hidden scrollbars", "No visible bars, scrolling still works; can be restored", "minus"],
      ["SVG icon set", "45+ inline icons, no external assets", "sparkles"],
      ["Floating rounded shell", "Rounded sidebar, top bar, footer and settings drawer", "layout"],
      ["Collapsible sidebar", "Icon rail on desktop with a persisted state and [ shortcut", "menu"],
      ["Focus rings & ARIA", "Dialogs, labels and keyboard focus are handled", "target"],
      ["No pie charts", "The chart type follows the data", "chart-bar"],
    ] },
    { title: "Account & settings", icon: "user", items: [
      ["Profile card", "Guest analyst with a local workspace ID", "user"],
      ["Persistent settings", "Stored in localStorage, applied instantly", "database"],
      ["Export / import settings", "Move your preferences as JSON", "upload"],
      ["Factory reset", "With an optional confirmation step", "trash"],
      ["Data defaults", "Default Games, metric, page size and historical policy", "sliders"],
      ["Workspace copy", "Copy the workspace ID with one click", "copy"],
      ["Remember filters", "Each view keeps its filters between visits", "eye"],
      ["Confirm reset", "Protects against accidental wipes", "shield"],
    ] },
    { title: "Quality & provenance", icon: "shield", items: [
      ["19 validation checks", "Arithmetic, uniqueness, mapping, dates, merges and reconciliation", "check-circle"],
      ["SHA-256 manifest", "35 raw files hashed and re-hashed", "hash"],
      ["Rejected-row trail", "Every dropped row saved with a reason", "alert"],
      ["Merge cardinality", "Key uniqueness and match counts for all 4 merges", "git"],
      ["One-command pipeline", "Offline run from the saved raw snapshots", "terminal"],
      ["Traceable rows", "Final rows keep the raw source file and original team name", "target"],
    ] },
  ];
  const NEW_FEATURES = [
    "Light, dark and system themes with six accent palettes",
    "Mobile sidebar drawer that actually closes and locks the page",
    "Command palette for pages, countries and Games",
    "Account & settings drawer with 20 controls",
    "14 workspace views, including 5 filterable builders",
    "SVG chart toolkit: bars, lines, stacked bars, log scatter",
    "Searchable modern dropdowns on every select",
    "Rounded floating sidebar, top bar, footer and settings drawer",
    "Collapsible sidebar with a persisted icon-rail mode",
    "Hidden scrollbars everywhere (optional)",
    "45+ inline icons and a fully icon-driven navigation",
    "Arabic country names with normalised search",
    "CSV export in every explorer",
    "Figure lightbox and Markdown report reader",
    "No page reloads, no flashy animations",
  ];
  VIEWS.features = {
    render() {
      const count = FEATURE_GROUPS.reduce((n, g) => n + g.items.length, 0);
      return `
      ${pageHead("Features", `Everything in this workspace, in one place: ${count} features across ${FEATURE_GROUPS.length} groups.`, `<span class="badge badge--ok">${icon("check-circle")} all local</span>`)}
      <div class="card card-pad mb">
        <div class="flex between flex-wrap"><div><h3 style="font-size:.95rem">New in this build</h3><p class="small muted mt-sm">The short list of what changed.</p></div>${icon("sparkles")}</div>
        <div class="chips mt-sm">${NEW_FEATURES.map((t) => `<span class="chip">${esc(t)}</span>`).join("")}</div>
      </div>
      ${FEATURE_GROUPS.map((group) => `<section class="feature-group"><h3>${icon(group.icon)}${esc(group.title)}<span class="badge" style="margin-left:6px">${group.items.length}</span></h3><div class="feature-grid">${group.items.map(([name, desc, ic]) => `<div class="feature"><span class="feature-icon">${icon(ic)}</span><div><h4>${esc(name)}</h4><p>${esc(desc)}</p></div></div>`).join("")}</div></section>`).join("")}`;
    },
  };

  // ---------- About
  VIEWS.about = {
    render() {
      const s = DB.summary || {};
      return `
      ${pageHead("About this workspace", "A data-wrangling course project turned into a local analytics app. No accounts, no tracking, no network calls.", "")}
      <div class="two-col">
        <div class="card card-pad">
          <div class="flex" style="gap:12px"><span class="brand-mark" style="width:46px;height:46px">${icon("logo")}</span><div><h3 style="font-size:1.05rem">Olympic Medals Studio</h3><p class="small muted">Olympic Games medals & country indicators</p></div></div>
          <p class="small muted mt">Three heterogeneous public sources, one tidy dataset: Wikipedia medal tables, country metadata and World Bank population/GDP. The case study is ${esc(s.twist?.case_study_label || "Egypt")} (${esc(s.twist?.case_study_country || "EGY")}), and the recent Games window is ${esc(s.twist?.recent_games_year || 2024)}.</p>
          <div class="divider"></div>
          <h4 class="small">Sources</h4>
          <div class="stack mt-sm">${(s.sources || []).map((src) => `<div class="list-row" style="border:0;padding:4px 0">${icon("link")}<div style="min-width:0"><strong class="small">${esc(src.name)}</strong><div class="tiny muted truncate">${esc(src.url)}</div></div><span class="badge" style="margin-left:auto">${esc(src.kind)}</span></div>`).join("")}</div>
        </div>
        <div class="card card-pad">
          <h3 style="font-size:.95rem">Snapshot</h3>
          <div class="stack mt-sm">
            <div class="flex between"><span class="small muted">Generated (UTC)</span><span class="small mono">${esc(s.generated_at_utc || "–")}</span></div>
            <div class="flex between"><span class="small muted">Medal rows</span><strong>${nf(s.row_counts?.medals_final)}</strong></div>
            <div class="flex between"><span class="small muted">Rejected rows</span><strong>${nf(s.row_counts?.medals_rejected)}</strong></div>
            <div class="flex between"><span class="small muted">Games</span><strong>${nf(s.row_counts?.games)}</strong></div>
            <div class="flex between"><span class="small muted">Countries</span><strong>${nf(s.row_counts?.countries)}</strong></div>
            <div class="flex between"><span class="small muted">Efficiency rows</span><strong>${nf(s.row_counts?.efficiency_rows)}</strong></div>
            <div class="flex between"><span class="small muted">Validation</span><span class="badge badge--ok">${s.validation?.passed || 0}/${s.validation?.total || 0}</span></div>
          </div>
          <div class="divider"></div>
          <h4 class="small">Built with</h4>
          <div class="chips mt-sm">${["Python 3", "pandas", "requests", "BeautifulSoup", "lxml", "matplotlib", "Flask", "vanilla JS", "custom SVG charts"].map((t) => `<span class="chip">${esc(t)}</span>`).join("")}</div>
        </div>
      </div>
      <div class="card card-pad mt">
        <h3 style="font-size:.95rem">Run it yourself</h3>
        <p class="small muted mt-sm">The pipeline is offline-first: it reads the dated raw snapshots and never touches the live sites on a normal run.</p>
        <pre class="mono small" style="background:var(--surface-3);padding:12px;border-radius:8px;overflow:auto;margin-top:10px">./run.sh                     # full pipeline
./run.sh --stage figures     # re-run one stage
.venv/bin/python app/server.py   # this dashboard</pre>
        <div class="flex flex-wrap mt-sm"><span class="badge">${icon("shield")} raw files hashed</span><span class="badge">${icon("check")} 19 validation checks</span><span class="badge">${icon("heart")} local-first</span></div>
      </div>`;
    },
  };

  // ------------------------------------------------------------------ actions
  const ACTIONS = {
    goto(ds) { navigate(ds.route); },
    "toggle-sidebar-collapse"() {
      state.settings.sidebarCollapsed = !state.settings.sidebarCollapsed;
      saveSettings();
      applySettings();
      if ($("#settings-drawer").classList.contains("open")) renderSettings();
    },
    sort(ds) {
      const f = state.F[ds.view];
      if (!f) return;
      if (f.sort === ds.key) f.dir = f.dir === "asc" ? "desc" : "asc";
      else { f.sort = ds.key; f.dir = "desc"; }
      f.page = 1;
      persistFilters(); renderRoute();
    },
    page(ds) { state.F[ds.view].page = Number(ds.page); persistFilters(); renderRoute(); },
    reset(ds) { resetFilters(ds.view); },
    chip(ds) {
      const f = state.F[ds.view];
      f[ds.key] = f[ds.key] === ds.value ? "all" : ds.value;
      f.page = 1;
      persistFilters(); renderRoute();
    },
    export(ds) { exportView(ds.view); },
    report(ds) { state.F.reports.file = ds.file; loadReport(ds.file); },
    downloadReport(ds) {
      fetch(`/api/reports/${encodeURIComponent(ds.file)}`).then((r) => r.text()).then((text) => {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
        a.download = ds.file; a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1500);
      });
    },
    figure(ds) { openModal(ds.title, `<img src="/figures/${esc(ds.file)}" alt="${esc(ds.title)}"><p class="small muted mt-sm">${esc(ds.finding)}</p>`); },
    "eff-metric"(ds) { state.F.efficiency.metric = ds.value; state.F.efficiency.sort = ds.value; state.F.efficiency.dir = "desc"; state.F.efficiency.page = 1; persistFilters(); renderRoute(); },
    "compare-metric"(ds) { state.F.compare.metric = ds.value; persistFilters(); renderRoute(); },
    "compare-add"() {
      const picker = $("#compare-picker");
      if (!picker || !picker.value) return;
      const f = state.F.compare;
      if (f.selected.length >= 6) return toast("Six countries is the maximum");
      if (!f.selected.includes(picker.value)) f.selected.push(picker.value);
      persistFilters(); renderRoute();
    },
    "compare-remove"(ds) { state.F.compare.selected = state.F.compare.selected.filter((c) => c !== ds.cca3); persistFilters(); renderRoute(); },
    "compare-clear"() { state.F.compare.selected = []; persistFilters(); renderRoute(); },
    "ind-metric"(ds) { state.F.indicators.metric = ds.value; persistFilters(); renderRoute(); },
    "explorer-column"(ds) {
      const f = state.F.explorer;
      const dataset = DATASETS.find((d) => d.key === f.dataset) || DATASETS[0];
      const allColumns = dataset.data().length ? Object.keys(dataset.data()[0]) : [];
      const current = f.columns && f.columns.length ? f.columns : allColumns.slice(0, 8);
      if (current.includes(ds.col)) {
        if (current.length === 1) return toast("Keep at least one column");
        f.columns = current.filter((c) => c !== ds.col);
      } else {
        f.columns = [...current, ds.col];
      }
      renderRoute();
    },
    "val-filter"(ds) { state.F.validation.filter = ds.value; renderRoute(); },
    "copy-workspace"() {
      const id = workspaceId();
      if (navigator.clipboard?.writeText) navigator.clipboard.writeText(id).then(() => toast("Workspace ID copied")).catch(() => toast(id));
      else toast(id);
    },
    "export-settings"() { downloadJSON("medals-studio-settings.json", { settings: state.settings, workspace: workspaceId() }); },
    "import-settings"() { $("#settings-import")?.click(); },
    "reset-settings"() {
      if (!state.settings.confirmReset) return resetSettings();
      openModal("Reset all settings", `<p class="small">This clears the theme, layout and data preferences stored in this browser. It cannot be undone.</p><div class="flex mt"><button class="btn btn--danger" data-action="reset-settings-confirm">${icon("trash")} Reset everything</button><button class="btn" data-action="modal-close">Cancel</button></div>`);
    },
    "reset-settings-confirm"() { closeModal(); resetSettings(); },
    "modal-close"() { closeModal(); },
  };
  function resetSettings() {
    state.settings = { ...DEFAULT_SETTINGS };
    saveSettings(); applySettings(); renderSettings(); renderRoute();
    toast("Settings reset to defaults");
  }
  function exportView(view) {
    if (view === "medals") {
      const rows = filteredMedals();
      return downloadCSV("olympic_medals_filtered.csv", [
        { key: "games_year", label: "games_year" }, { key: "team_name", label: "team_name" },
        { key: "mapped_cca3", label: "mapped_cca3" }, { key: "mapped_country", label: "mapped_country" },
        { key: "region", label: "region" }, { key: "gold" }, { key: "silver" }, { key: "bronze" },
        { key: "total" }, { key: "rank_official" }, { key: "host_marker" },
      ], rows);
    }
    if (view === "efficiency") {
      const rows = sortBy(filteredEfficiency(), state.F.efficiency.sort, state.F.efficiency.dir);
      return downloadCSV("efficiency_filtered.csv", [
        "games_year", "cca3", "country_name", "region", "subregion", "total", "gold", "silver", "bronze",
        "population_year", "gdp_year", "medals_per_million", "medals_per_billion_gdp", "rank_per_million",
        "rank_per_billion_gdp", "historical_team_rows",
      ].map((k) => ({ key: k, label: k })), rows);
    }
    if (view === "mapping") {
      const rows = filteredMapping();
      return downloadCSV("team_mapping_filtered.csv", ["team_name", "mapped_cca3", "mapped_country", "mapping_type", "mapping_method", "confidence", "reviewed", "n_rows", "games_years_seen", "note"].map((k) => ({ key: k, label: k })), rows);
    }
    if (view === "indicators") {
      const f = state.F.indicators;
      const rows = (DB.indicators || []).filter((r) => r.cca3 === f.country && Number(r.year) >= Number(f.from) && Number(r.year) <= Number(f.to));
      return downloadCSV(`indicators_${f.country}.csv`, ["cca3", "wb_country_name", "year", "population", "gdp", "indicator_date_utc"].map((k) => ({ key: k, label: k })), rows);
    }
    if (view === "egypt") {
      return downloadCSV("egypt_by_games.csv", ["games_year", "gold", "silver", "bronze", "total", "population_year", "gdp_year", "medals_per_million"].map((k) => ({ key: k, label: k })), DB.egypt.by_games || []);
    }
    if (view === "compare") {
      const f = state.F.compare;
      const rows = compareRows(f.selected, f.metric);
      return downloadCSV("country_comparison.csv", [{ key: "games_year", label: "games_year" }, ...f.selected.map((c) => ({ key: c, label: c }))], rows);
    }
    if (view === "explorer") {
      const f = state.F.explorer;
      const dataset = DATASETS.find((d) => d.key === f.dataset) || DATASETS[0];
      const all = dataset.data();
      const allColumns = all.length ? Object.keys(all[0]) : [];
      const selected = f.columns && f.columns.length ? f.columns : allColumns.slice(0, 8);
      const q = searchNorm(f.q);
      const rows = q ? all.filter((r) => Object.values(r).some((v) => searchNorm(v).includes(q))) : all;
      return downloadCSV(`explorer_${f.dataset}.csv`, selected.map((k) => ({ key: k, label: k })), rows);
    }
    if (view === "dictionary") {
      const f = state.F.dictionary;
      const rows = (DB.dictionary || []).filter((r) => (f.dataset === "all" || r.dataset === f.dataset) && (!f.q || searchNorm([r.dataset, r.column, r.description, r.source].join(" ")).includes(searchNorm(f.q))));
      return downloadCSV("data_dictionary_filtered.csv", ["dataset", "column", "dtype", "description", "source"].map((k) => ({ key: k, label: k })), rows);
    }
  }

  // ------------------------------------------------------------------ events
  function bindGlobalEvents() {
    document.addEventListener("click", (event) => {
      const el = event.target.closest("[data-action]");
      if (!el) return;
      const fn = ACTIONS[el.dataset.action];
      if (!fn) return;
      event.preventDefault();
      fn(el.dataset, el, event);
    });

    document.addEventListener("click", (event) => {
      if (OPEN_SELECT && !event.target.closest(".mselect")) closeModernSelect();
    });

    document.addEventListener("change", (event) => {
      const el = event.target.closest("[data-filter]");
      if (!el) return;
      const [view, key] = el.dataset.filter.split(".");
      const f = state.F[view];
      if (!f) return;
      let value = el.type === "checkbox" ? el.checked : el.value;
      if (["minMedals", "topN", "from", "to", "pageSize"].includes(key)) value = Number(value);
      f[key] = value;
      if (view === "indicators" && key === "from" && Number(f.to) < Number(value)) f.to = Number(value);
      if (view === "explorer" && key === "dataset") { f.columns = []; f.page = 1; }
      if (key !== "page") f.page = 1;
      persistFilters();
      renderRoute();
    });

    document.addEventListener("input", (event) => {
      const el = event.target.closest("[data-search]");
      if (!el) return;
      const [view, key] = el.dataset.search.split(".");
      state.F[view][key] = el.value;
      state.F[view].page = 1;
      scheduleRender();
    });

    document.addEventListener("keydown", (event) => {
      const paletteOpen = !$("#palette").hidden;
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault(); paletteOpen ? ($("#palette").hidden = true) : openPalette(); return;
      }
      if (paletteOpen) {
        if (event.key === "Escape") { $("#palette").hidden = true; return; }
        if (event.key === "ArrowDown") { event.preventDefault(); state.palette.index = clamp(state.palette.index + 1, 0, state.palette.items.length - 1); renderPalette(); scrollPalette(); return; }
        if (event.key === "ArrowUp") { event.preventDefault(); state.palette.index = clamp(state.palette.index - 1, 0, state.palette.items.length - 1); renderPalette(); scrollPalette(); return; }
        if (event.key === "Enter") { event.preventDefault(); runPalette(state.palette.index); return; }
      }
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName || "");
      if (event.key === "Escape") { closeOverlays(); return; }
      if (typing) return;
      if (event.key === "t" || event.key === "T") { toggleTheme(); }
      else if (event.key === "[") { ACTIONS["toggle-sidebar-collapse"](); }
      else if (event.key === "?") { event.preventDefault(); showHelp(); }
      else if (event.key === "/") {
        event.preventDefault();
        const input = $(".view input[type=search]") || $(".view .search-box input");
        if (input) input.focus(); else openPalette();
      }
    });

    window.addEventListener("hashchange", renderRoute);
    window.addEventListener("resize", debounce(() => { if (window.innerWidth > 1024) closeSidebar(); }, 120));
    if (window.matchMedia) {
      window.matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => { if (state.settings.theme === "system") applySettings(); });
    }

    $("#sidebar-open").addEventListener("click", openSidebar);
    $("#sidebar-collapse").addEventListener("click", () => ACTIONS["toggle-sidebar-collapse"]());
    $$(".nav-item").forEach((a) => {
      const label = a.querySelector("span:not(.nav-badge)");
      if (label) a.title = label.textContent.trim();
    });
    $("#sidebar-close").addEventListener("click", closeSidebar);
    $("#overlay").addEventListener("click", () => { closeSidebar(); closeSettings(); });
    $("#settings-btn")?.addEventListener("click", openSettings);
    $("#avatar-btn").addEventListener("click", openSettings);
    $("#open-settings").addEventListener("click", openSettings);
    $("#settings-close").addEventListener("click", closeSettings);
    $("#theme-btn").addEventListener("click", toggleTheme);
    $("#search-trigger").addEventListener("click", openPalette);
    $("#reload-btn").addEventListener("click", async () => {
      try { DATA_LOADED = false; await loadAllData(); COUNTRY_INDEX = null; renderRoute(); toast("Data reloaded silently"); }
      catch (err) { DATA_LOADED = true; toast("Reload failed: " + err.message); }
    });
    $("#modal-close").addEventListener("click", closeModal);
    $("#modal").addEventListener("click", (event) => { if (event.target.id === "modal") closeModal(); });
    $("#palette").addEventListener("click", (event) => {
      if (event.target.id === "palette") { $("#palette").hidden = true; return; }
      const item = event.target.closest("[data-palette-index]");
      if (item) runPalette(Number(item.dataset.paletteIndex));
    });
    $("#palette-input").addEventListener("input", () => { state.palette.index = 0; renderPalette(); });

    $("#settings-body").addEventListener("click", (event) => {
      const el = event.target.closest("[data-setting][data-value]");
      if (!el) return;
      state.settings[el.dataset.setting] = el.dataset.value;
      commitSettings();
    });
    $("#settings-body").addEventListener("change", (event) => {
      const el = event.target.closest("[data-setting]");
      if (!el || el.dataset.value !== undefined) return;
      if (el.id === "settings-import") return;
      let value = el.type === "checkbox" ? el.checked : el.value;
      if (el.type === "range") value = Number(value);
      if (["pageSize"].includes(el.dataset.setting)) value = Number(value);
      state.settings[el.dataset.setting] = value;
      if (el.type === "range") {
        const out = $("#font-scale-value");
        if (out) out.textContent = Math.round(value * 100) + "%";
        commitSettings(true);
      } else commitSettings();
    });
    $("#settings-body").addEventListener("change", (event) => {
      if (event.target.id !== "settings-import") return;
      const file = event.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          const parsed = JSON.parse(String(reader.result));
          const incoming = parsed.settings || parsed;
          for (const key of Object.keys(DEFAULT_SETTINGS)) if (incoming[key] !== undefined) state.settings[key] = incoming[key];
          saveSettings(); applySettings(); renderSettings(); renderRoute();
          toast("Settings imported");
        } catch { toast("That file is not valid settings JSON"); }
      };
      reader.readAsText(file);
    });
  }
  function scrollPalette() {
    const active = $(".palette-item.active");
    if (active) active.scrollIntoView({ block: "nearest" });
  }
  function showHelp() {
    openModal("Keyboard shortcuts", `<div class="grid grid-2">
      ${[["Ctrl / ⌘ + K", "Command palette"], ["T", "Toggle light / dark"], ["[", "Collapse / expand the sidebar"], ["/", "Focus the search field"], ["?", "This help"], ["Esc", "Close palette, drawer or modal"], ["↑ ↓", "Move in the palette"], ["Enter", "Open the selected palette item"]].map(([k, v]) => `<div class="setting"><div class="setting-label"><strong>${esc(v)}</strong></div><div class="setting-control"><kbd>${esc(k)}</kbd></div></div>`).join("")}
    </div><p class="small muted mt">Tip: every table header is clickable, every explorer has a CSV button, and the settings drawer has 20 live controls.</p>`);
  }

  const scheduleRender = debounce(() => { persistFilters(); renderRoute(); }, 170);

  function median(values) {
    if (!values.length) return null;
    const sorted = [...values].sort((a, b) => a - b);
    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
  }

  // ------------------------------------------------------------------ boot
  async function boot() {
    applySettings();
    bindGlobalEvents();
    try {
      await loadAllData();
      initFilters();
      $("#badge-medals").textContent = nf(DB.medals.length);
      $("#badge-validation").textContent = `${DB.validation.filter((c) => c.passed).length}/${DB.validation.length}`;
      $("#footer-meta").textContent = `Data snapshot ${DB.summary?.generated_at_utc || ""} · local`;
      renderRoute();
    } catch (err) {
      console.error(err);
      $("#view").innerHTML = `<div class="card card-pad"><div class="empty-state">${icon("alert")}<h3>The data is not available</h3><p>${esc(err.message)}</p><p class="mt-sm">Run <code>./run.sh</code> from the project root, then reload this page.</p></div></div>`;
    }
  }
  document.addEventListener("DOMContentLoaded", boot);
})();
