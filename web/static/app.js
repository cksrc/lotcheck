const state = {
  labels: {},
  cars: null,
  found: null,
  searches: null,
  ranking: null,
  favouriteIds: [],
  basketIds: [],
  basket: null,
  weightsDraft: null,
  weightsApplied: null,
};

function loadingHtml(message, progress, step) {
  const known = progress != null && progress !== "";
  const width = known ? Math.max(8, Math.min(99, Number(progress) || 8)) : 35;
  const value = known ? ` aria-valuemin="0" aria-valuemax="100" aria-valuenow="${width}"` : "";
  const stepLine = step ? `<p class="loading-step" data-loading-step>${esc(step)}</p>` : "";
  return `<section class="loading" role="status">
    <p>${esc(message || "")}</p>
    ${stepLine}
    <div class="loading-bar${known ? "" : " wait"}" role="progressbar"${value}><i style="width:${width}%"></i></div>
  </section>`;
}

function reportStepText(report) {
  const step = (report && report.step) || "page";
  if (step === "history" && report && report.step_total) {
    return t("report_step_history_n", { done: report.step_done || 0, total: report.step_total });
  }
  return t("report_step_" + step);
}

function showLoading(message) {
  const page = document.getElementById("page");
  if (page) page.innerHTML = loadingHtml(message || "");
}

function t(key, vars) {
  let s = state.labels[key] || key;
  if (vars) Object.keys(vars).forEach((k) => { s = s.replace("{" + k + "}", vars[k]); });
  return s;
}

async function api(path, body) {
  const opt = body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const r = await fetch(path, opt);
  if (!r.ok) throw new Error(path);
  return r.json();
}

function applyLabels() {
  document.documentElement.lang = "el";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.getAttribute("data-i18n"));
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.setAttribute("placeholder", t(el.getAttribute("data-i18n-placeholder")));
  });
}

function markNav() {
  const path = location.pathname;
  const fromFavourites = path.startsWith("/report") && new URLSearchParams(location.search).get("from") === "favourites";
  const current = path.startsWith("/bids") ? "bids"
    : path.startsWith("/favourites") || fromFavourites ? "favourites"
    : path.startsWith("/ranking") || path.startsWith("/report") ? "ranking"
    : path.startsWith("/stock") ? "stock"
    : path.startsWith("/settings") ? "settings"
    : (path.startsWith("/cars") || path === "/") ? "cars"
    : "";
  document.querySelectorAll("[data-nav]").forEach((el) => {
    const on = el.getAttribute("data-nav") === current;
    el.classList.toggle("on", on);
    const quiet = el.getAttribute("data-nav") === "stock" || el.getAttribute("data-nav") === "settings";
    el.classList.toggle("quiet", quiet && !on);
  });
  paintBasketCount();
}

function paintBasketCount() {
  const link = document.querySelector('[data-nav="bids"]');
  if (!link) return;
  const count = (state.basketIds || []).length;
  let badge = link.querySelector(".nav-count");
  if (!count) {
    if (badge) badge.remove();
    link.childNodes.forEach((node) => {
      if (node.nodeType === 3) node.textContent = t("nav_bids");
    });
    if (!link.childNodes.length) link.textContent = t("nav_bids");
    return;
  }
  if (!badge) {
    badge = document.createElement("span");
    badge.className = "nav-count";
    link.appendChild(badge);
  }
  badge.textContent = String(count);
}

async function loadBasket() {
  state.basket = await api("/api/basket");
  state.basketIds = state.basket.ids || [];
  paintBasketCount();
  return state.basket;
}

async function changeBasket(path, body) {
  let error = "unreachable";
  try {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await r.json();
    error = data.ok ? "" : data.error || "write";
  } catch (failure) {
    console.error(failure);
  }
  showNotice(error ? t("basket_err_" + error) : "");
  if (error !== "unreachable" && error !== "signed_out") await loadBasket();
  return !error;
}

function showNotice(text) {
  let box = document.getElementById("notice");
  if (!box) {
    box = document.createElement("div");
    box.id = "notice";
    box.setAttribute("role", "alert");
    document.body.appendChild(box);
  }
  box.textContent = text;
  box.hidden = !text;
}

function fieldRow(id) {
  return (state.cars.main || []).concat(state.cars.more || []).find((f) => f.id === id);
}

function fieldValue(id) {
  const row = fieldRow(id);
  return row ? row.value : "";
}

function setField(id, value) {
  const row = fieldRow(id);
  if (row) row.value = value;
}

function kindOf(id) {
  return (state.cars.catalogs.kinds || {})[id] || "text";
}

function isMulti(id) {
  const kind = kindOf(id);
  return kind === "multi" || kind === "search-multi";
}

function chosenOf(id) {
  const value = fieldValue(id);
  if (Array.isArray(value)) return value.filter(Boolean);
  return value ? [value] : [];
}

function optionLabel(item) {
  if (typeof item === "string") return item;
  if (item.label && state.labels[item.label]) return t(item.label);
  return item.name || item.label || item.id;
}

function optionsFor(id) {
  const cat = state.cars.catalogs;
  if (id === "make") {
    const popular = cat.popular_makes || [];
    const rest = cat.makes.filter((name) => !popular.includes(name));
    return popular.concat(rest).map((name) => ({ id: name, name }));
  }
  if (id === "model") {
    const make = fieldValue("make");
    return ((cat.models || {})[make] || []).map((name) => ({ id: name, name }));
  }
  if (id === "y1" || id === "y2") return cat.years.map((name) => ({ id: name, name }));
  if (id === "k1" || id === "k2") return cat.mileage.map((name) => ({ id: name, name: formatKm(name) }));
  if (id === "cc1" || id === "cc2") return cat.capacity.map((name) => ({ id: name, name }));
  if (id === "hp1" || id === "hp2") return cat.hp.map((name) => ({ id: name, name }));
  if (id === "house") return (cat.house || []).map((row) => ({ id: row.id, name: row.name }));
  return (cat[id] || []).map((row) => ({ id: row.id, name: optionLabel(row) }));
}

function formatKm(value) {
  const digits = String(value || "").replace(/\D/g, "");
  if (!digits) return "";
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

function displayValue(id) {
  const value = fieldValue(id);
  if (isMulti(id)) {
    const chosen = chosenOf(id);
    if (!chosen.length) return t("filter_all");
    return chosen.map((item) => {
      const hit = optionsFor(id).find((row) => row.id === item);
      return hit ? hit.name : item;
    }).join(", ");
  }
  if (!value) return t("filter_all");
  const hit = optionsFor(id).find((row) => row.id === value);
  return hit ? hit.name : value;
}

function readCarsForm() {
  ["lot", "mod", "body"].forEach((id) => {
    const el = document.getElementById("f-" + id);
    if (el) setField(id, el.value.trim());
  });
  return {
    country: state.cars.country,
    section: state.cars.section,
    only_new: document.getElementById("f-new").checked,
    main: state.cars.main.map((f) => ({ id: f.id, value: f.value })),
    more: state.cars.more.map((f) => ({ id: f.id, value: f.value })),
  };
}

function searchKey(form) {
  const norm = (value) => Array.isArray(value) ? value.map(String).slice().sort() : value;
  return JSON.stringify({
    only_new: !!form.only_new,
    main: (form.main || []).map((row) => ({ id: row.id, value: norm(row.value) })),
    more: (form.more || []).map((row) => ({ id: row.id, value: norm(row.value) })),
  });
}

function boundValue(id) {
  const raw = fieldValue(id);
  if (raw === "" || raw == null || Array.isArray(raw)) return null;
  const n = Number(String(raw).replace(",", "."));
  return Number.isFinite(n) ? n : null;
}

function formError() {
  const pairs = [
    ["y1", "y2", "check_year"],
    ["k1", "k2", "check_mileage"],
    ["cc1", "cc2", "check_capacity"],
    ["hp1", "hp2", "check_hp"],
  ];
  for (const [fromId, toId, key] of pairs) {
    const from = boundValue(fromId);
    const to = boundValue(toId);
    if (from != null && to != null && from > to) return t(key);
  }
  return "";
}

function showCarsError(message) {
  const err = document.getElementById("cars-err");
  if (!err) return;
  err.hidden = !message;
  err.textContent = message || "";
}

function clearCarCodes() {
  setField("mod", "");
  setField("body", "");
  const mod = document.getElementById("f-mod");
  const body = document.getElementById("f-body");
  if (mod) mod.value = "";
  if (body) body.value = "";
}

async function refreshUrl() {
  const built = await api("/api/search-url", readCarsForm());
  document.getElementById("search-url").textContent = built.url;
  showCarsError(formError());
  return built.url;
}

function textField(f) {
  return `<label>${t("filter_" + f.id)}<input id="f-${f.id}" value="${String(f.value || "").replace(/"/g, "&quot;")}" data-i18n-placeholder="filter_all" placeholder="${t("filter_all")}"></label>`;
}

function pickField(f) {
  const kind = kindOf(f.id);
  if (kind === "text") return textField(f);
  const search = kind === "search" || kind === "search-multi" ? `<input class="pick-search" data-pick-search="${f.id}" placeholder="${t("pick_search")}">` : "";
  return `<div class="pick" data-pick="${f.id}">
    <span class="pick-label">${t("filter_" + f.id)}</span>
    <button type="button" class="pick-btn" id="f-${f.id}" data-pick-btn="${f.id}">${displayValue(f.id)}</button>
    <div class="pick-menu" hidden>
      ${search}
      <div class="pick-list" data-pick-list="${f.id}"></div>
    </div>
  </div>`;
}

function fillPickList(id, query) {
  const list = document.querySelector(`[data-pick-list="${id}"]`);
  if (!list) return;
  const q = (query || "").trim().toUpperCase();
  const multi = isMulti(id);
  const chosen = multi ? chosenOf(id) : [fieldValue(id)];
  const rows = optionsFor(id).filter((row) => !q || row.name.toUpperCase().includes(q) || String(row.id).toUpperCase().includes(q));
  const anyOn = multi ? !chosen.length : !fieldValue(id);
  const any = `<button type="button" class="pick-item${anyOn ? " on" : ""}" data-pick-id="${id}" data-value="">${t("filter_all")}</button>`;
  list.innerHTML = any + rows.map((row) => {
    const on = chosen.includes(row.id);
    const mark = multi ? `<input type="checkbox" tabindex="-1"${on ? " checked" : ""}>` : "";
    return `<button type="button" class="pick-item${on ? " on" : ""}" data-pick-id="${id}" data-value="${String(row.id).replace(/"/g, "&quot;")}">${mark}<span>${row.name}</span></button>`;
  }).join("");
}

function closePicks(except) {
  document.querySelectorAll(".pick").forEach((box) => {
    if (box.getAttribute("data-pick") !== except) box.querySelector(".pick-menu").hidden = true;
  });
}

function syncPickButton(id) {
  const btn = document.querySelector(`[data-pick-btn="${id}"]`);
  if (btn) btn.textContent = displayValue(id);
}

async function choosePick(id, value) {
  if (isMulti(id)) {
    if (!value) setField(id, []);
    else {
      const chosen = chosenOf(id);
      const at = chosen.indexOf(value);
      if (at >= 0) chosen.splice(at, 1);
      else chosen.push(value);
      setField(id, chosen);
    }
    fillPickList(id, (document.querySelector(`[data-pick-search="${id}"]`) || {}).value);
    syncPickButton(id);
    if (id === "model") clearCarCodes();
  } else {
    setField(id, value);
    if (id === "make") {
      const models = optionsFor("model").map((row) => row.id);
      setField("model", chosenOf("model").filter((name) => models.includes(name)));
      syncPickButton("model");
      clearCarCodes();
    }
    syncPickButton(id);
    closePicks();
  }
  await refreshUrl();
}

function filterBlock(list) {
  return list.map(pickField).join("");
}

function searchTitle(form) {
  const main = {};
  (form.main || []).forEach((row) => { main[row.id] = row.value; });
  const models = Array.isArray(main.model) ? main.model : (main.model ? [main.model] : []);
  return [main.make || t("filter_all")].concat(models).join(" ");
}

function foundHtml() {
  if (state.found == null) return "";
  return `<h2 id="found-count">${t("found", { count: state.found })}</h2>
    <p class="err" id="found-incomplete" ${state.incomplete ? "" : "hidden"}>${t("found_incomplete")}</p>
    <a href="/ranking" id="score-them" ${state.found ? "" : "hidden"}>${t("score_them", { count: state.found || 0 })}</a>`;
}

function renderSearchList() {
  const box = document.getElementById("search-list");
  if (!box) return;
  const rows = state.searches || [];
  box.hidden = !rows.length;
  box.innerHTML = `<h2>${t("searches_title")}</h2>` + rows.map((row, index) => `
    <div class="search-row">
      <strong>${t("search_item", { n: index + 1 })} · ${row.title}</strong>
      <span class="url">${row.url}</span>
      <button type="button" class="search-remove" data-remove-search="${index}">${t("remove_search")}</button>
    </div>`).join("");
}

async function renderCars() {
  const page = document.getElementById("page");
  const stock = await api("/api/stock-line");
  state.cars = await api("/api/cars");
  if (state.cars.found != null) state.searches = state.cars.searches || [];
  else if (state.searches == null) state.searches = [];
  state.found = state.cars.found;
  state.incomplete = !!state.cars.incomplete;
  page.innerHTML = `
    <div class="cars">
      <section class="paste">
        <label for="one-link" data-i18n="cars_one_title">${t("cars_one_title")}</label>
        <input id="one-link" data-i18n-placeholder="cars_one_placeholder" placeholder="${t("cars_one_placeholder")}">
        <button type="button" class="go" id="one-go" data-i18n="cars_one_go">${t("cars_one_go")}</button>
        <p class="err" id="one-err" hidden></p>
      </section>
      <div class="title-row">
        <h1 data-i18n="cars_title">${t("cars_title")}</h1>
        <span class="stock-line">${t("cars_stock", { count: stock.count, date: stock.file_date })} <a href="/stock">${t("cars_stock_change")}</a></span>
      </div>
      <section class="card">
        <div class="filters" id="main-filters">${filterBlock(state.cars.main)}</div>
        <h2 class="more-title" data-i18n="more_filters">${t("more_filters")}</h2>
        <div class="filters" id="more-filters">
          ${filterBlock(state.cars.more)}
          <label class="only-new"><input type="checkbox" id="f-new"${state.cars.only_new ? " checked" : ""}><span data-i18n="filter_new">${t("filter_new")}</span></label>
        </div>
        <div class="urlbox" id="search-url">${state.cars.url}</div>
        <div class="search-list" id="search-list" hidden></div>
        <p class="err" id="cars-err" hidden></p>
        <div class="actions">
          <button type="button" class="btn-find" id="find" data-i18n="find">${t("find")}</button>
          <button type="button" class="btn-clear" id="add-search" data-i18n="add_search">${t("add_search")}</button>
          <button type="button" class="btn-clear" id="clear" data-i18n="clear">${t("clear")}</button>
        </div>
      </section>
      <section class="found" id="found-bar" ${state.found == null ? "hidden" : ""}>${foundHtml()}</section>
    </div>`;
  bindCars();
  renderSearchList();
}

const LINK_ERRORS = {
  wrong_site: "cars_wrong_site",
  not_car: "cars_not_car",
  removed: "report_removed",
  unreachable: "listing_err_unreachable",
  signed_out: "listing_err_signed_out",
};

function bindCars() {
  document.querySelectorAll("[data-pick-btn]").forEach((btn) => {
    btn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const id = btn.getAttribute("data-pick-btn");
      const menu = btn.parentElement.querySelector(".pick-menu");
      const open = menu.hidden;
      closePicks(id);
      menu.hidden = !open;
      if (!menu.hidden) {
        fillPickList(id, "");
        const search = menu.querySelector(".pick-search");
        if (search) { search.value = ""; search.focus(); }
      }
    });
  });
  document.querySelectorAll(".pick-menu").forEach((menu) => {
    menu.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const item = ev.target.closest("[data-pick-id]");
      if (item) choosePick(item.getAttribute("data-pick-id"), item.getAttribute("data-value"));
    });
  });
  document.getElementById("page").onclick = (ev) => {
    if (!ev.target.closest(".pick")) closePicks();
  };
  document.querySelectorAll("[data-pick-search]").forEach((inp) => {
    inp.addEventListener("input", () => fillPickList(inp.getAttribute("data-pick-search"), inp.value));
  });
  document.querySelectorAll("#f-lot, #f-mod, #f-body").forEach((inp) => {
    inp.addEventListener("input", () => { refreshUrl(); });
  });
  document.getElementById("f-new").addEventListener("change", () => { refreshUrl(); });
  document.getElementById("add-search").addEventListener("click", async () => {
    const problem = formError();
    if (problem) {
      showCarsError(problem);
      return;
    }
    const form = readCarsForm();
    const key = searchKey(form);
    const built = await api("/api/search-url", form);
    if (state.searches.some((row) => row.key === key || row.url === built.url)) {
      showCarsError(t("check_duplicate"));
      return;
    }
    showCarsError("");
    state.searches.push({ title: searchTitle(form), url: built.url, key });
    renderSearchList();
  });
  document.getElementById("search-list").addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-remove-search]");
    if (!btn) return;
    state.searches.splice(Number(btn.getAttribute("data-remove-search")), 1);
    renderSearchList();
  });
  document.getElementById("find").addEventListener("click", async () => {
    if (!state.searches.length) {
      const problem = formError();
      if (problem) {
        showCarsError(problem);
        return;
      }
    }
    const button = document.getElementById("find");
    button.disabled = true;
    const bar = document.getElementById("found-bar");
    bar.hidden = false;
    bar.innerHTML = loadingHtml(t("found_searching"));
    try {
      const urls = state.searches.length ? state.searches.map((row) => row.url) : [await refreshUrl()];
      const res = await api("/api/find", { urls, form: readCarsForm(), searches: state.searches });
      state.found = res.found;
      state.incomplete = !!res.incomplete;
      state.rankingAll = false;
      bar.hidden = !res.ok;
      bar.innerHTML = foundHtml();
    } catch (err) {
      showCarsError(t("found_failed"));
      bar.hidden = state.found == null;
      if (state.found != null) bar.innerHTML = foundHtml();
    } finally {
      button.disabled = false;
    }
  });
  document.getElementById("clear").addEventListener("click", async () => {
    state.searches = [];
    state.found = null;
    state.incomplete = false;
    state.cars = await api("/api/search/clear", {});
    await renderCars();
    document.getElementById("found-bar").hidden = true;
  });
  document.getElementById("one-go").addEventListener("click", async () => {
    const url = document.getElementById("one-link").value.trim();
    const button = document.getElementById("one-go");
    button.disabled = true;
    const res = await api("/api/lot-url", { url }).finally(() => { button.disabled = false; });
    const err = document.getElementById("one-err");
    if (!res.ok) {
      err.hidden = false;
      err.textContent = t(LINK_ERRORS[res.error] || "cars_wrong_site");
      return;
    }
    location.href = "/report?url=" + encodeURIComponent(res.url);
  });
}

function esc(value) {
  return String(value ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function dotted(n) {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

function weightShare(weights) {
  const total = (weights.need + weights.speed + weights.grade + weights.cond) || 1;
  return {
    need: weights.need / total,
    speed: weights.speed / total,
    grade: weights.grade / total,
    cond: weights.cond / total,
  };
}

function carScore(car, share) {
  const grade = car.grade_part != null ? car.grade_part : car.grade;
  return Math.round(100 * (share.need * car.need + share.speed * car.speed + share.grade * grade + share.cond * car.cond));
}

function scoreColor(score) {
  if (score >= 80) return "#15803D";
  if (score >= 50) return "#B45309";
  return "#B91C1C";
}

function sameWeights(a, b) {
  return a.need === b.need && a.speed === b.speed && a.grade === b.grade && a.cond === b.cond;
}

function eyeLink(href) {
  return `<a class="eye-link" href="${href}" aria-label="${esc(t("open_report"))}"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M12 5c5.2 0 9.3 3.4 10.8 7-1.5 3.6-5.6 7-10.8 7S2.7 15.6 1.2 12C2.7 8.4 6.8 5 12 5zm0 2.2A4.8 4.8 0 1 0 12 16.8 4.8 4.8 0 0 0 12 7.2zm0 2.2a2.6 2.6 0 1 1 0 5.2 2.6 2.6 0 0 1 0-5.2z"/></svg></a>`;
}

function heartButton(id, named) {
  const on = state.favouriteIds.includes(id);
  const star = on ? "★" : "☆";
  if (named) return `<button type="button" class="heart named${on ? " on" : ""}" data-heart="${esc(id)}" aria-pressed="${on ? "true" : "false"}">${star} ${esc(t("favourites_title"))}</button>`;
  return `<button type="button" class="heart${on ? " on" : ""}" data-heart="${esc(id)}" aria-pressed="${on ? "true" : "false"}" aria-label="${esc(on ? t("star_on") : t("star_off"))}">${star}</button>`;
}

function basketButton(id) {
  const on = state.basketIds.includes(id);
  return `<button type="button" class="basket-btn${on ? " on" : ""}" data-basket="${esc(id)}">${esc(on ? t("basket_in") : t("basket_add"))}</button>`;
}

function carActions(id, reportHref) {
  return `<div class="fav-actions">${eyeLink(reportHref)}${heartButton(id)}${basketButton(id)}</div>`;
}

function bindHearts(root, after) {
  root.querySelectorAll("[data-heart]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-heart");
      const saved = state.favouriteIds.includes(id);
      const data = await api(saved ? "/api/favourites/remove" : "/api/favourites", { id });
      state.favouriteIds = data.ids || [];
      if (after) await after();
    });
  });
}

function bindBasket(root, after) {
  root.querySelectorAll("[data-basket]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-basket");
      const on = state.basketIds.includes(id);
      if (await changeBasket(on ? "/api/basket/remove" : "/api/basket", { id }) && after) await after();
    });
  });
}

function renderRankingRows() {
  const share = weightShare(state.weightsApplied);
  const scored = !!state.ranking.scored;
  const rows = state.ranking.cars.map((car) => {
    const score = scored ? carScore(car, share) : null;
    return Object.assign({}, car, { score });
  });
  if (scored) rows.sort((a, b) => b.score - a.score);
  rows.sort((a, b) => (a.verdict_key === "avoid") - (b.verdict_key === "avoid"));
  const shown = state.rankingAll ? rows : rows.slice(0, 20);
  document.getElementById("bid-rows").innerHTML = shown.map((row) => {
    const grade = row.grade_hidden ? t("grade_hidden") : (row.grade || "");
    const sub = [row.sub, grade].filter(Boolean).join(" · ");
    const score = scored
      ? `<span class="score-dot" style="background:${scoreColor(row.score)}">${row.score}</span>`
      : `<span class="score-dash">—</span>`;
    const verdict = row.verdict_key
      ? `<span class="verdict-chip verdict-${esc(row.verdict_key)}">${esc(t("verdict_" + row.verdict_key))}</span>`
      : `<span class="verdict-none">${esc(t("verdict_none"))}</span>`;
    return `<tr>
      <td>${score}</td>
      <th scope="row"><span class="car-title">${esc(row.title)}</span><div class="car-sub">${esc(sub)}</div><div class="car-sub">${esc(row.where)}</div></th>
      <td>${esc(row.why && !row.verdict_key ? row.why : (row.verdict_key ? "" : (row.why || "")))}</td>
      <td>${verdict}</td>
      <td>${carActions(row.id, "/report?id=" + encodeURIComponent(row.id))}</td>
    </tr>`;
  }).join("");
  bindHearts(document.getElementById("bid-rows"), () => renderRankingRows());
  bindBasket(document.getElementById("bid-rows"), () => renderRankingRows());
}

function paintWeights() {
  const share = weightShare(state.weightsDraft);
  ["need", "speed", "grade", "cond"].forEach((key) => {
    document.getElementById("w-" + key).value = state.weightsDraft[key];
    document.getElementById("p-" + key).textContent = Math.round(share[key] * 100) + "%";
  });
  document.getElementById("apply-hint").hidden = sameWeights(state.weightsDraft, state.weightsApplied);
}

async function renderRanking() {
  const page = document.getElementById("page");
  state.ranking = await api("/api/ranking");
  state.favouriteIds = (await api("/api/favourites")).ids || [];
  const bag = await loadBasket();
  if (!state.weightsApplied) {
    state.weightsApplied = Object.assign({}, state.ranking.weights);
    state.weightsDraft = Object.assign({}, state.ranking.weights);
  }
  const sample = state.ranking.sample ? `<span class="sample-tag">${t("sample")}</span>` : "";
  const cars = state.ranking.cars || [];
  if (!state.ranking.searched && !cars.length) {
    page.innerHTML = `
    <div class="ranking-page">
      <section class="empty-state">
        <p>${t("ranking_empty")}</p>
        <a href="/cars">${t("nav_cars")}</a>
      </section>
    </div>`;
    return;
  }
  const moreLeft = state.rankingAll ? 0 : state.ranking.more_count;
  const more = moreLeft ? `<button type="button" class="more-cars" id="more-cars">${t("more_cars", { count: moreLeft })}</button>` : "";
  const topDefault = Math.min(bag.top_x_default || 10, bag.found || 0) || (bag.top_x_default || 10);
  const weights = cars.length ? `
        <aside class="weights">
          <h2>${t("weights_title")}</h2>
          <div class="weight-list">
            ${["need", "speed", "grade", "cond"].map((key) => `
              <div class="weight-row">
                <div class="weight-top"><label for="w-${key}">${t("weight_" + key)}</label><span id="p-${key}"></span></div>
                <input type="range" id="w-${key}" min="0" max="10" step="1">
              </div>`).join("")}
          </div>
          <div class="apply-hint" id="apply-hint" hidden>${t("apply_hint")}</div>
          <button type="button" class="btn-apply" id="apply-weights">${t("apply")}</button>
          <button type="button" class="btn-reset" id="reset-weights">${t("reset")}</button>
          <div class="bands">
            <div class="band"><i style="background:#15803D"></i>${t("band_high")}</div>
            <div class="band"><i style="background:#B45309"></i>${t("band_mid")}</div>
            <div class="band"><i style="background:#B91C1C"></i>${t("band_low")}</div>
          </div>
        </aside>` : "";
  page.innerHTML = `
    <div class="ranking-page">
      <div class="ranking-head">
        <h1>${t("ranking_title")}</h1>
        ${sample}
      </div>
      <section class="basket-bar">
        <span class="basket-bar-title">${t("basket_title")}</span>
        <span class="basket-bar-count" id="basket-count">${bag.count || 0}</span>
        <label class="basket-top">${t("basket_top")} <input id="top-x" inputmode="numeric" value="${esc(String(topDefault))}" aria-label="${esc(t("basket_top_n"))}"></label>
        <button type="button" id="add-favourites-basket">${t("basket_favourites", { count: bag.favourite_count || 0 })}</button>
        <button type="button" class="basket-clear" id="clear-basket">${t("basket_clear")}</button>
        <a class="basket-go" href="/bids">${t("basket_go")}</a>
      </section>
      <h2 class="all-cars">${t("all_cars")}</h2>
      <div class="ranking-wrap">
        <section class="ranking-card">
          <div class="ranking-scroll">
            <table class="bid-table">
              <thead>
                <tr>
                  <th scope="col" style="width:12%">${t("col_score")}</th>
                  <th scope="col" style="width:24%">${t("col_car")}</th>
                  <th scope="col" style="width:18%">${t("col_why")}</th>
                  <th scope="col" style="width:14%">${t("col_verdict")}</th>
                  <th scope="col" style="width:32%"></th>
                </tr>
              </thead>
              <tbody id="bid-rows"></tbody>
            </table>
          </div>
          ${more}
        </section>
        ${weights}
      </div>
    </div>`;
  renderRankingRows();
  if (cars.length) {
    paintWeights();
    const slidersOff = !state.ranking.scored;
    ["need", "speed", "grade", "cond"].forEach((key) => {
      const slider = document.getElementById("w-" + key);
      slider.disabled = slidersOff;
      slider.addEventListener("input", (ev) => {
        state.weightsDraft[key] = Number(ev.target.value);
        paintWeights();
      });
    });
    document.getElementById("apply-weights").disabled = slidersOff;
    document.getElementById("reset-weights").disabled = slidersOff;
    document.getElementById("apply-weights").addEventListener("click", () => {
      state.weightsApplied = Object.assign({}, state.weightsDraft);
      renderRankingRows();
      paintWeights();
    });
    document.getElementById("reset-weights").addEventListener("click", () => {
      state.weightsDraft = Object.assign({}, state.ranking.weights);
      state.weightsApplied = Object.assign({}, state.ranking.weights);
      renderRankingRows();
      paintWeights();
    });
  }
  const moreButton = document.getElementById("more-cars");
  if (moreButton) moreButton.addEventListener("click", () => {
    state.rankingAll = true;
    renderRankingRows();
    moreButton.remove();
  });
  document.getElementById("add-favourites-basket").addEventListener("click", async () => {
    await changeBasket("/api/basket/favourites", {});
    await renderRanking();
  });
  document.getElementById("clear-basket").addEventListener("click", async () => {
    await changeBasket("/api/basket/clear", {});
    await renderRanking();
  });
  document.getElementById("top-x").addEventListener("change", async () => {
    const found = (state.ranking.cars || []).length;
    let count = Number(document.getElementById("top-x").value);
    if (!Number.isFinite(count) || count < 0) count = 0;
    if (count > found) count = found;
    document.getElementById("top-x").value = String(count);
    await changeBasket("/api/basket/top", { count });
    await renderRanking();
  });
}

function euroText(n) {
  return "€" + dotted(n);
}

function paintPlan(plan) {
  const card = document.getElementById("plan-card");
  if (!card) return;
  state.planShown = true;
  const ret = String(plan.return_pct).replace(".", ",");
  card.hidden = false;
  card.innerHTML = `
    <h2>${t("plan_title")}</h2>
    <p>${esc(plan.summary)}</p>
    <div class="ranking-scroll">
      <table class="bid-table plan-table">
        <thead><tr>
          <th scope="col">${t("plan_car")}</th>
          <th scope="col">${t("plan_bid")}</th>
          <th scope="col">${t("plan_cost")}</th>
          <th scope="col">${t("plan_sale")}</th>
          <th scope="col">${t("plan_profit")}</th>
        </tr></thead>
        <tbody>${(plan.picks || []).map((row) => `<tr>
          <th scope="row"><span class="car-title">${esc(row.title)}</span><div class="car-sub">${esc(row.sub)}</div></th>
          <td class="plan-bid">¥${dotted(row.yen)}</td>
          <td>${euroText(row.cost_eur)}</td>
          <td>${euroText(row.sale_eur)}</td>
          <td class="plan-profit">${euroText(row.profit_eur)}</td>
        </tr>`).join("")}</tbody>
      </table>
    </div>
    <div class="plan-totals">
      <div><div class="k">${t("plan_total")}</div><div class="v">${euroText(plan.total_eur)}</div></div>
      <div><div class="k">${t("plan_left")}</div><div class="v">${euroText(plan.left_eur)}</div></div>
      <div><div class="k">${t("plan_profit")}</div><div class="v">${euroText(plan.profit_eur)}</div></div>
      <div><div class="k">${t("plan_return")}</div><div class="v">${esc(ret)}%</div></div>
    </div>
    <div class="plan-skipped">
      <div class="plan-skipped-title">${t("plan_skipped")}</div>
      ${(plan.skipped || []).map((row) => `<div><strong>${esc(row.title)}</strong><span>${esc(row.reason)}</span></div>`).join("")}
    </div>`;
}

function chipClass(chip) {
  return ["good", "check", "pending", "later", "fact"].includes(chip) ? chip : "fact";
}

function findingHtml(row) {
  const link = row.href ? ` <a href="${esc(row.href)}" target="_blank" rel="noopener">${t("open")}</a>` : "";
  const extra = row.kind === "earlier" ? " history-row" : "";
  return `<div class="finding${extra}"><span class="chip ${chipClass(row.chip)}">${t("chip_" + chipClass(row.chip))}</span><div><strong>${esc(row.title)}</strong><div class="finding-text">${esc(row.text)}${link}</div></div></div>`;
}

function rankingWhy(row) {
  return row.why || "";
}

function verdictHtml(row) {
  if (row.verdict_key) return `<span class="verdict-chip verdict-${esc(row.verdict_key)}">${esc(t("verdict_" + row.verdict_key))}</span>`;
  return `<span class="verdict-none">${esc(t("verdict_none"))}</span>`;
}

function rankingRowHtml(row, extra) {
  const scored = row.score != null;
  const grade = row.grade_hidden ? t("grade_hidden") : (row.grade || "");
  const sub = [row.sub, grade].filter(Boolean).join(" · ");
  const score = scored
    ? `<span class="score-dot" style="background:${scoreColor(row.score)}">${row.score}</span>`
    : `<span class="score-dash">—</span>`;
  return `<tr>
      <td>${score}</td>
      <th scope="row"><span class="car-title">${esc(row.title)}</span><div class="car-sub">${esc(sub)}</div><div class="car-sub">${esc(row.where)}</div></th>
      <td>${esc(rankingWhy(row))}</td>
      <td>${verdictHtml(row)}</td>
      <td>${extra}</td>
    </tr>`;
}

async function renderFavourites() {
  const page = document.getElementById("page");
  const data = await api("/api/favourites");
  state.favouriteIds = data.ids || [];
  await loadBasket();
  const sample = data.sample ? `<span class="sample-tag">${t("sample")}</span>` : "";
  const rows = (data.cars || []).map((car) => Object.assign({}, car, { score: null }));
  const body = rows.length
    ? `<div class="ranking-scroll"><table class="bid-table"><thead><tr>
        <th scope="col" style="width:12%">${t("col_score")}</th>
        <th scope="col" style="width:24%">${t("col_car")}</th>
        <th scope="col" style="width:18%">${t("col_why")}</th>
        <th scope="col" style="width:14%">${t("col_verdict")}</th>
        <th scope="col" style="width:32%"></th>
      </tr></thead><tbody>${rows.map((row) => rankingRowHtml(row,
        carActions(row.id, "/report?id=" + encodeURIComponent(row.id) + "&from=favourites")
      )).join("")}</tbody></table></div>`
    : `<p class="favourites-empty">${t("favourites_empty")}</p>`;
  page.innerHTML = `
    <div class="ranking-page">
      <div class="ranking-head">
        <h1>${t("favourites_title")}</h1>
        ${sample}
      </div>
      <section class="ranking-card">${body}</section>
    </div>`;
  bindHearts(page, () => renderFavourites());
  bindBasket(page, () => renderFavourites());
}

async function renderBids() {
  const page = document.getElementById("page");
  const data = await api("/api/bids");
  await loadBasket();
  const bag = data.basket || state.basket || { cars: [], count: 0 };
  if (!state.budgetText) state.budgetText = "€" + dotted(data.budget_eur || 0);
  const sample = data.sample ? `<span class="sample-tag">${t("sample")}</span>` : "";
  const money = {};
  (data.rows || []).forEach((row) => { money[row.id] = row; });
  if (!(bag.cars || []).length) {
    page.innerHTML = `
    <div class="bids-page">
      <section class="empty-state">
        <p>${t("bids_empty")}</p>
        <a href="/ranking">${t("nav_ranking")}</a>
      </section>
    </div>`;
    return;
  }
  const cards = (bag.cars || []).map((car) => {
    const sub = [car.year, car.mileage].filter(Boolean).join(" · ");
    const row = money[car.id] || {};
    const bidLine = row.bid_yen != null ? `${t("col_bid")} ¥${dotted(row.bid_yen)}` : "";
    const costLine = row.cost_eur != null ? `${t("col_cost")} €${row.cost_eur}` : "";
    return `<div class="basket-card"><div class="basket-card-main"><div class="car-title">${esc(car.title)}</div><div class="car-sub">${esc(sub)}</div><label class="bid-field">${esc(t("bids_sale"))}<input data-sale="${esc(car.id)}" inputmode="decimal" value="${esc(row.typed_sale || "")}"></label><label class="bid-field"><input type="checkbox" data-origin="${esc(car.id)}"${row.origin ? " checked" : ""}> ${esc(t("bids_origin"))}</label><button type="button" class="bid-save" data-price="${esc(car.id)}">${esc(t("bids_save_price"))}</button><div class="car-sub">${esc(row.reason || "")}</div><div class="car-sub">${esc(bidLine)}</div><div class="car-sub">${esc(costLine)}</div></div>${verdictHtml(car)}<button type="button" class="basket-remove" data-basket-remove="${esc(car.id)}" aria-label="${esc(t("basket_remove"))}">✕</button></div>`;
  }).join("");
  page.innerHTML = `
    <div class="bids-page">
      <div class="ranking-head"><h1>${t("bids_title")}</h1>${sample}</div>
      <section class="ranking-card basket-panel">
        <div class="basket-panel-head"><h2>${t("basket_count", { count: bag.count || 0 })}</h2><a href="/ranking">${t("basket_add_more")}</a></div>
        <div class="basket-cards">${cards}</div>
      </section>
      <section class="budget-bar">
        <label for="budget">${t("budget")}</label>
        <input id="budget" inputmode="numeric" value="${esc(state.budgetText)}">
      </section>
      <section class="plan-card" id="plan-card" hidden></section>
    </div>`;
  page.querySelectorAll("[data-basket-remove]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (await changeBasket("/api/basket/remove", { id: btn.getAttribute("data-basket-remove") })) await renderBids();
    });
  });
  page.querySelectorAll("[data-price]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-price");
      const sale = page.querySelector(`[data-sale="${id}"]`);
      const origin = page.querySelector(`[data-origin="${id}"]`);
      await api("/api/bids/price", { id, sale_eur: sale ? sale.value : "", origin: !!(origin && origin.checked) });
      await renderBids();
    });
  });
  document.getElementById("budget").addEventListener("input", (event) => {
    state.budgetText = event.target.value;
  });
}

function checkedWhen(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("el-GR", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function reportCheckedHtml(report) {
  if (!report || !report.checked_at) return "";
  const when = checkedWhen(report.checked_at);
  if (!when) return "";
  return `<span class="report-checked"><span data-checked>${esc(t("report_checked", { when }))}</span><button type="button" class="report-recheck" data-recheck>${esc(t("report_recheck"))}</button></span>`;
}

function reportShell(backHref, backLabel, sample, body, report) {
  return `<div class="report-page"><div class="report-top"><a href="${backHref}">${backLabel}</a>${reportCheckedHtml(report)}${sample}</div>${body}</div>`;
}

function paintReportLoading(page, backHref, backLabel, sample, report) {
  const info = report && typeof report === "object" ? report : { progress: report, step: "page" };
  const width = info.progress;
  page.innerHTML = reportShell(backHref, backLabel, sample, loadingHtml(t("report_loading"), width, reportStepText(info)));
}

function reportQuery(id, url) {
  const params = new URLSearchParams();
  if (id) params.set("id", id);
  if (url) params.set("url", url);
  const text = params.toString();
  return text ? "/api/report?" + text : "/api/report";
}

async function waitForReport(id, url, page, backHref, backLabel, recheck) {
  let report = await api("/api/report", { id, url, recheck: !!recheck });
  const sample = report.sample ? `<span class="sample-tag">${t("sample")}</span>` : "";
  while (report.status === "loading") {
    if (!location.pathname.startsWith("/report")) return null;
    paintReportLoading(page, backHref, backLabel, sample, report);
    await new Promise((resolve) => setTimeout(resolve, 250));
    report = await api(reportQuery(id, url));
  }
  return report;
}

async function renderListing() {
  const page = document.getElementById("page");
  const url = new URLSearchParams(location.search).get("url") || "";
  showLoading(t("loading"));
  const data = await api("/api/listing?url=" + encodeURIComponent(url));
  if (!data.ok) {
    page.innerHTML = `<div class="listing-page"><a href="/cars">${t("back_cars")}</a><p class="listing-err">${t("listing_err_" + (data.error || "unreachable"))}</p></div>`;
    return;
  }
  const facts = (data.fields || []).map((row) => `<div><span>${esc(row.name)}</span><strong>${esc(row.value)}</strong></div>`).join("");
  const photoSrc = (src) => "/api/photo?url=" + encodeURIComponent(src);
  const photos = (data.photos || []).filter((src) => typeof src === "string" && src.startsWith("https://banzai24.com/"));
  page.innerHTML = `
    <div class="listing-page">
      <a href="/cars">${t("back_cars")}</a>
      <h1>${esc(data.title)}</h1>
      <p class="listing-where">${esc(data.where)}</p>
      <div class="listing-facts">${facts}</div>
      <div class="listing-photos">${photos.map((src, index) => `<button type="button" class="photo-open" data-photo="${index}" aria-label="${esc(t("photo_open"))}"><img src="${esc(photoSrc(src))}" alt=""></button>`).join("")}</div>
    </div>`;
  bindPhotoCarousel(photos.map(photoSrc));
}

async function renderReport() {
  const page = document.getElementById("page");
  const params = new URLSearchParams(location.search);
  const id = params.get("id") || "";
  const url = params.get("url") || "";
  const fromFavourites = params.get("from") === "favourites";
  const fromPaste = !!url && !id;
  const backHref = fromFavourites ? "/favourites" : fromPaste ? "/cars" : "/ranking";
  const backLabel = fromFavourites ? t("back_favourites") : fromPaste ? t("back_cars") : t("back_ranking");
  paintReportLoading(page, backHref, backLabel, "", { progress: 8, step: "page" });
  const report = await waitForReport(id, url, page, backHref, backLabel, false);
  if (!report) return;
  if (report.status === "missing") {
    const message = report.error === "removed" ? t("report_removed") : t("report_missing");
    page.innerHTML = reportShell(backHref, backLabel, "", `<p class="listing-err">${message}</p>`);
    return;
  }
  const sample = report.sample ? `<span class="sample-tag">${t("sample")}</span>` : "";
  const lotOk = typeof report.lot_url === "string" && report.lot_url.startsWith("https://banzai24.com/");
  state.favouriteIds = (await api("/api/favourites")).ids || [];
  await loadBasket();
  const saved = state.favouriteIds.includes(report.car_id);
  const bidOk = report.yen != null;
  const photoSrc = (src) => "/api/photo?url=" + encodeURIComponent(src);
  const photos = (report.photos || []).filter((src) => typeof src === "string" && src.startsWith("https://banzai24.com/"));
  const shownPhotos = photos.slice(0, 6);
  const extraPhotos = photos.length - shownPhotos.length;
  const photoNote = (report.photos_check && report.photos_check.text) ? `<p class="photos-note">${esc(report.photos_check.text)}</p>` : "";
  const photoStrip = photos.length
    ? `<section class="report-card report-photos"><div class="report-photos-head"><h2>${esc(t("photos_title"))}</h2><span>${photos.length} · ${esc(t("photos_zoom"))}</span></div><div class="report-photos-strip">${shownPhotos.map((src, index) => `<button type="button" class="photo-open" data-photo="${index}" aria-label="${esc(t("photo_n", { n: index + 1 }))}"><img src="${esc(photoSrc(src))}" alt=""></button>`).join("")}${extraPhotos ? `<button type="button" class="photo-open photo-more" data-photo="6" aria-label="${esc(t("photos_all"))}">+${extraPhotos}</button>` : ""}</div>${photoNote}</section>`
    : (photoNote ? `<section class="report-card report-photos">${photoNote}</section>` : "");
  const chassis = report.chassis || "";
  const money = (value) => {
    const text = String(value || "").trim();
    const yen = text.match(/^([\d\s.,]+)\s*JP¥$/);
    return yen ? "¥" + yen[1].trim() : text;
  };
  const sheetFacts = (report.sheet_facts || []).map((item) => {
    const long = item.key === "equipment" ? " wide" : "";
    const copyButton = item.key === "chassis" && chassis ? ` <button type="button" class="copy-chassis" id="copy-chassis">${esc(t("sheet_copy"))}</button>` : "";
    return `<div class="sheet-fact${long}" id="${esc(item.id)}"><dt>${esc(item.name)}</dt><dd><span${item.key === "chassis" ? ` id="chassis-number"` : ""}>${esc(item.value)}</span>${copyButton}</dd></div>`;
  }).join("");
  const sheetRows = (report.sheet_table || []).map((group) => `<tr class="sheet-group group-${esc(group.key)}"><th colspan="3" scope="colgroup">${esc(t("sheet_group_" + group.key))}</th></tr>` +
    group.rows.map((item) => `<tr class="sheet-line" id="${esc(item.id)}"><th scope="row">${esc(item.part)}</th><td class="sheet-mark" lang="ja">${esc(item.mark)}</td><td>${esc(item.means)}</td></tr>`).join("")).join("");
  const sheetUnread = report.sheet_error || !report.sheet_read;
  const sheetTable = sheetUnread ? "" : `<h3>${esc(t("sheet_table"))}</h3>` + (sheetRows
    ? `<div class="checks-wrap"><table class="checks sheet-table"><thead><tr><th scope="col">${esc(t("sheet_part"))}</th><th scope="col">${esc(t("sheet_mark"))}</th><th scope="col">${esc(t("sheet_means"))}</th></tr></thead><tbody>${sheetRows}</tbody></table></div>`
    : `<p>${esc(t("sheet_table_empty"))}</p>`);
  const sheetImage = typeof report.sheet_url === "string" && report.sheet_url.startsWith("https://banzai24.com/") ? photoSrc(report.sheet_url) : "";
  const sheet = sheetImage || !sheetUnread
    ? `<details class="report-card sheet-fold" id="sheet" open><summary><span>${esc(t("sheet_title"))}</span>${sheetUnread ? "" : `<span class="sheet-machine">${esc(t("sheet_machine"))}</span>`}</summary><div class="sheet-layout">${sheetImage ? `<button type="button" class="sheet-open" id="sheet-open" aria-label="${esc(t("sheet_title") + ", " + t("photos_zoom"))}"><img class="sheet-image" src="${esc(sheetImage)}" alt=""><span>${esc(t("photos_zoom"))}</span></button>` : ""}${sheetUnread ? `<p class="sheet-unread">${esc(t("sheet_unread"))}</p>` : `<dl class="sheet-facts">${sheetFacts}</dl>`}</div>${sheetTable}</details>`
    : "";
  const shown = (value) => String(value || "").replace(/(\d)\s*km\b/gi, "$1 " + t("fact_km"));
  const sourceHtml = (item) => (item.sources || []).map((source) => {
    const see = source.see || "";
    const photo = source.photo || "";
    const href = typeof source.href === "string" && /^https?:\/\//.test(source.href) ? source.href : "";
    let link = "";
    if (see === "photo" && photo) link = `<button type="button" class="claim-see" data-see="photo" data-photo="${esc(photo)}">${esc(t("claim_see"))}</button>`;
    else if (see === "history") link = `<button type="button" class="claim-see" data-see="history" data-lines="${esc((source.lines || []).join(" "))}">${esc(t("claim_see"))}</button>`;
    else if (see === "sheet") link = `<button type="button" class="claim-see" data-see="sheet" data-lines="${esc((source.lines || []).join(" "))}">${esc(t("claim_see"))}</button>`;
    else if (see === "page" && href) link = `<a class="claim-see" href="${esc(href)}" target="_blank" rel="noopener">${esc(t("claim_see"))}</a>`;
    else if (see === "url" && href) link = `<a class="claim-see" href="${esc(href)}" target="_blank" rel="noopener">${esc(t("claim_see"))}</a>`;
    return `<div class="claim-source"><span class="claim-tag">${esc(source.tag || "")}</span><span class="claim-evidence">${esc(shown(source.text || source.quote || ""))}</span>${link}</div>`;
  }).join("");
  const meansHtml = (item) => item.means_el ? `<div class="claim-means"><span>${esc(t("claim_means"))}</span> ${esc(shown(item.means_el))}</div>` : "";
  const why = (report.why || []).map((item, index) => {
    const claim = item.title_el
      ? `<div class="why-claim">${esc(shown(item.title_el))}</div><div class="why-detail">${esc(shown(item.text_el))}</div>`
      : `<div class="why-claim">${esc(shown(item.text_el))}</div>`;
    return `<li class="why-row" data-fact="${esc(item.fact)}"><span class="why-n">${index + 1}</span><div class="claim-body">${claim}${meansHtml(item)}${sourceHtml(item)}</div><span class="why-level level-${esc(item.level)}">${esc(t("level_" + item.level))}</span></li>`;
  }).join("");
  const auctions = report.auctions || { rows: [], note: "" };
  const auctionRows = auctions.rows.map((item) => {
    const source = /^https:\/\/banzai24\.com\//.test(item.url) ? `<a href="${esc(item.url)}" target="_blank" rel="noopener">${esc(t("checks_source"))}</a>` : "";
    return `<tr class="auction-row" id="${esc(item.id)}"><th scope="row">${esc(item.date)}</th><td>${esc(item.house)}</td><td>${esc(item.grade)}</td><td>${esc(item.bid)}</td><td><span class="auction-result tone-${esc(item.tone)}">${esc(item.result)}</span></td><td>${source}</td></tr>`;
  }).join("");
  const auctionCard = `<section class="report-card" id="history"><h2>${esc(t("auctions_title"))}</h2>${auctionRows ? `<div class="checks-wrap"><table class="checks auctions"><thead><tr>${["date", "house", "grade", "bid", "result"].map((key) => `<th scope="col">${esc(t("auction_" + key))}</th>`).join("")}<td></td></tr></thead><tbody>${auctionRows}</tbody></table></div>` : ""}${auctions.note ? `<p class="table-note">${esc(auctions.note)}</p>` : ""}</section>`;
  const checks = (report.checks || []).map((item) => {
    const href = typeof item.href === "string" && /^https?:\/\//.test(item.href) ? item.href : "";
    const tone = item.finding === "found" || item.finding === "none" ? "check-finding finding-" + item.finding : "check-plain";
    return `<tr class="check-row" data-check="${esc(item.id)}"><th scope="row">${esc(item.name)}</th><td>${esc(shown(item.result || ""))}</td><td><span class="${tone}">${esc(item.finding_el)}</span></td><td>${href ? `<span class="finding"><a href="${esc(href)}" target="_blank" rel="noopener">${esc(t("checks_source"))}</a></span>` : ""}</td></tr>`;
  }).join("");
  const hand = (report.by_hand || []).map((item) => `<li>${esc(item)}</li>`).join("");
  const verdictKey = report.verdict_key || "";
  const promptNote = report.prompt_earlier ? `<p class="report-prompt-note" data-prompt-note>${esc(t("report_prompt_earlier"))}</p>` : "";
  const story = report.story ? `<p class="report-story">${esc(report.story)}</p>` : "";
  const dropped = report.removed_claims ? `<p class="claims-removed">${esc(t(report.removed_claims === 1 ? "claims_removed_one" : "claims_removed", { n: report.removed_claims }))}</p>` : "";
  page.innerHTML = `
    <div class="report-page">
      <div class="report-top">
        <a href="${backHref}">${backLabel}</a>
        ${reportCheckedHtml(report)}
        ${sample}
        <span class="report-choices">${heartButton(report.car_id, true)}${basketButton(report.car_id)}</span>
      </div>
      ${promptNote}
      <section class="report-hero">
        <div class="report-title">
          <h1>${esc(report.heading || report.title)}</h1>
          <p>${esc(report.facts || "")}</p>
          ${story}
        </div>
        <div class="report-bid verdict-${esc(verdictKey || "none")}">
          <div class="verdict-title">${esc(t("verdict_title"))}</div>
          <div class="verdict">${esc(report.verdict || "")}</div>
          ${report.verdict_reason ? `<div class="verdict-reason">${esc(report.verdict_reason)}</div>` : ""}
          ${bidOk ? `<div class="upto">${t("bid_upto", { yen: "¥" + dotted(report.yen) })}</div>
          <div class="costs">${t("bid_costs", { eur: "€" + dotted(report.eur) })}</div>` : ""}
        </div>
      </section>
      ${photoStrip}
      ${why ? `<section class="report-card why" id="why"><div class="why-head"><h2>${esc(t("why_title"))}</h2><span>${esc(t("why_order"))}</span></div><ol class="why-list">${why}</ol></section>` : ""}
      ${sheet}
      <p class="paint-line">${esc(t("paint_sheet_line"))}</p>
      ${auctionCard}
      <section class="report-card" id="checks"><h2>${esc(t("checks_title"))}</h2><div class="checks-wrap"><table class="checks outside"><thead><tr><th scope="col">${esc(t("checks_what"))}</th><th scope="col">${esc(t("checks_result"))}</th><th scope="col">${esc(t("checks_finding"))}</th><td></td></tr></thead><tbody>${checks}</tbody></table></div><p class="table-note">${esc(t("checks_note"))}</p></section>
      ${hand || dropped ? `<section class="report-card by-hand" id="hand">${hand ? `<h2>${esc(t("hand_title"))}</h2><ul class="hand-list">${hand}</ul>` : ""}${dropped}</section>` : ""}
      <div class="report-actions">
        ${basketButton(report.car_id)}
        ${heartButton(report.car_id, true)}
        ${lotOk ? `<a class="btn-quiet" href="${esc(report.lot_url)}" target="_blank" rel="noopener">${t("open_banzai")}</a>` : ""}
        <button type="button" class="btn-quiet" id="print-report">${t("print")}</button>
      </div>
    </div>`;
  bindHearts(page, () => renderReport());
  bindBasket(page, () => renderReport());
  const recheck = page.querySelector("[data-recheck]");
  if (recheck) recheck.addEventListener("click", async () => {
    paintReportLoading(page, backHref, backLabel, sample, { progress: 8, step: "page" });
    const next = await waitForReport(id, url, page, backHref, backLabel, true);
    if (next) await renderReport();
  });
  document.getElementById("print-report").addEventListener("click", () => window.print());
  const copy = document.getElementById("copy-chassis");
  if (copy) copy.addEventListener("click", async () => {
    const text = (document.getElementById("chassis-number") || {}).textContent || "";
    if (text && navigator.clipboard) await navigator.clipboard.writeText(text);
  });
  bindPhotoCarousel(photos.map(photoSrc));
  const openSheet = document.getElementById("sheet-open");
  if (openSheet) openSheet.addEventListener("click", () => openPhotoCarousel([sheetImage], 0));
  page.querySelectorAll("[data-see]").forEach((node) => {
    node.addEventListener("click", (event) => {
      const kind = node.getAttribute("data-see");
      if (kind === "photo") {
        event.preventDefault();
        openPhotoCarousel(photos.map(photoSrc), Math.max(0, Number(node.getAttribute("data-photo") || 1) - 1));
        return;
      }
      const block = document.getElementById(kind);
      if (!block) return;
      if (kind === "sheet") block.open = true;
      page.querySelectorAll(".marked").forEach((line) => line.classList.remove("marked"));
      const lines = (node.getAttribute("data-lines") || "").split(" ").map((line) => line && document.getElementById(line)).filter(Boolean);
      lines.forEach((line) => line.classList.add("marked"));
      (lines[0] || block).scrollIntoView({ behavior: "smooth", block: lines[0] ? "center" : "start" });
    });
  });
}

function bindPhotoCarousel(urls) {
  document.querySelectorAll(".photo-open").forEach((button) => {
    button.addEventListener("click", () => openPhotoCarousel(urls, Number(button.dataset.photo) || 0));
  });
}

function openPhotoCarousel(urls, start) {
  if (!urls.length) return;
  closePhotoCarousel();
  let index = Math.max(0, Math.min(start, urls.length - 1));
  let scale = 1;
  let panX = 0;
  let panY = 0;
  const view = document.createElement("div");
  view.className = "photo-view";
  view.setAttribute("role", "dialog");
  view.setAttribute("aria-modal", "true");
  view.innerHTML = `
    <div class="photo-zoom">
      <button type="button" class="photo-zoom-out" aria-label="${esc(t("photo_zoom_out"))}">−</button>
      <button type="button" class="photo-zoom-in" aria-label="${esc(t("photo_zoom_in"))}">+</button>
    </div>
    <button type="button" class="photo-close" aria-label="${esc(t("photo_close"))}">${esc(t("photo_close"))}</button>
    <button type="button" class="photo-prev" aria-label="${esc(t("photo_prev"))}">‹</button>
    <div class="photo-stage"><img alt=""></div>
    <button type="button" class="photo-next" aria-label="${esc(t("photo_next"))}">›</button>
    <div class="photo-count"></div>`;
  const image = view.querySelector("img");
  const count = view.querySelector(".photo-count");
  const applyZoom = () => {
    image.style.transform = "translate(" + panX + "px, " + panY + "px) scale(" + scale + ")";
    image.classList.toggle("zoomed", scale > 1);
    view.querySelector(".photo-zoom-out").disabled = scale <= 1;
    view.querySelector(".photo-zoom-in").disabled = scale >= 4;
  };
  const resetZoom = () => {
    scale = 1;
    panX = 0;
    panY = 0;
    applyZoom();
  };
  const zoomBy = (delta) => {
    scale = Math.max(1, Math.min(4, Math.round((scale + delta) * 4) / 4));
    if (scale === 1) {
      panX = 0;
      panY = 0;
    }
    applyZoom();
  };
  const show = () => {
    image.src = urls[index];
    count.textContent = (index + 1) + " / " + urls.length;
    resetZoom();
  };
  const step = (delta) => {
    index = (index + delta + urls.length) % urls.length;
    show();
  };
  view.querySelector(".photo-close").addEventListener("click", closePhotoCarousel);
  view.querySelector(".photo-prev").addEventListener("click", () => step(-1));
  view.querySelector(".photo-next").addEventListener("click", () => step(1));
  view.querySelector(".photo-zoom-in").addEventListener("click", () => zoomBy(0.5));
  view.querySelector(".photo-zoom-out").addEventListener("click", () => zoomBy(-0.5));
  view.addEventListener("click", (event) => {
    if (event.target === view || event.target.classList.contains("photo-stage")) closePhotoCarousel();
  });
  view.addEventListener("wheel", (event) => {
    event.preventDefault();
    zoomBy(event.deltaY < 0 ? 0.25 : -0.25);
  }, { passive: false });
  let drag = null;
  image.addEventListener("pointerdown", (event) => {
    if (scale <= 1) return;
    drag = { x: event.clientX, y: event.clientY, panX, panY };
    image.setPointerCapture(event.pointerId);
  });
  image.addEventListener("pointermove", (event) => {
    if (!drag) return;
    panX = drag.panX + event.clientX - drag.x;
    panY = drag.panY + event.clientY - drag.y;
    applyZoom();
  });
  image.addEventListener("pointerup", () => { drag = null; });
  let touchX = null;
  view.addEventListener("touchstart", (event) => {
    touchX = event.changedTouches[0].clientX;
  }, { passive: true });
  view.addEventListener("touchend", (event) => {
    if (touchX == null) return;
    const dx = event.changedTouches[0].clientX - touchX;
    touchX = null;
    if (scale === 1 && Math.abs(dx) > 40) step(dx < 0 ? 1 : -1);
  });
  const onKey = (event) => {
    if (event.key === "Escape") closePhotoCarousel();
    if (event.key === "ArrowRight") step(1);
    if (event.key === "ArrowLeft") step(-1);
    if (event.key === "+" || event.key === "=") zoomBy(0.5);
    if (event.key === "-" || event.key === "_") zoomBy(-0.5);
  };
  view._onKey = onKey;
  document.addEventListener("keydown", onKey);
  document.body.appendChild(view);
  document.body.style.overflow = "hidden";
  show();
  view.querySelector(".photo-close").focus();
}

function closePhotoCarousel() {
  const view = document.querySelector(".photo-view");
  if (!view) return;
  if (view._onKey) document.removeEventListener("keydown", view._onKey);
  view.remove();
  document.body.style.overflow = "";
}

function stockFileOk(name) {
  const lower = String(name || "").toLowerCase();
  return lower.endsWith(".xlsx") || lower.endsWith(".xls") || lower.endsWith(".csv");
}

function stockTile(label, value, sub) {
  return `<div class="stock-tile"><div class="k">${label}</div><div class="v">${esc(value)}</div><div class="s">${sub}</div></div>`;
}

function stockTemplate() {
  const link = document.createElement("a");
  link.href = "/api/stock-template";
  link.download = "stock-template.xlsx";
  link.click();
}

async function takeStockFile(file) {
  if (!file) return;
  if (!stockFileOk(file.name)) {
    const err = document.getElementById("stock-err");
    if (err) {
      err.hidden = false;
      err.textContent = t("stock_bad");
    }
    return;
  }
  const buf = await file.arrayBuffer();
  const bytes = new Uint8Array(buf);
  let binary = "";
  for (let i = 0; i < bytes.length; i += 1) binary += String.fromCharCode(bytes[i]);
  const out = await api("/api/stock", { file_name: file.name, content_b64: btoa(binary) });
  await renderStock();
  if (out && out.ok === false) {
    const err = document.getElementById("stock-err");
    if (err) {
      err.hidden = false;
      err.textContent = (out.errors || []).map((item) => t(item.key, item)).join(" ");
    }
  }
}

function stockSiteHtml(site) {
  const when = checkedWhen(site.read_at);
  const note = site.failed ? t("stock_site_failed") : (site.reading ? t("stock_site_reading") : "");
  const hideButton = site.read_today || site.attempted_today || site.reading;
  return `<section class="stock-card stock-site">
    <h2>${t("stock_site")}</h2>
    ${site.count ? `<strong>${esc(t("stock_site_counts", site))}</strong>` : ""}
    <div class="stock-now">
      <div>${esc(site.count ? t("stock_site_source", { source: site.source, when }) : t("stock_site_none", { source: site.source }))}</div>
      ${hideButton ? `<span>${site.read_today ? t("stock_site_today") : ""}</span>` : `<button type="button" class="stock-template" id="stock-site-read">${t("stock_site_read")}</button>`}
    </div>
    <p>${esc(t("stock_site_until"))}</p>
    <p class="stock-err" id="stock-site-note" role="status"${note ? "" : " hidden"}>${esc(note)}</p>
  </section>`;
}

async function readStockSite(event) {
  event.target.disabled = true;
  const note = document.getElementById("stock-site-note");
  note.hidden = false;
  note.textContent = t("stock_site_reading");
  let error = "stock_site_failed";
  try {
    const out = await api("/api/stock/site", {});
    error = out.ok ? "" : out.errors[0].key;
  } catch (failure) {
    console.error(failure);
  }
  await renderStock();
  showNotice(error ? t(error) : "");
}

async function renderStock() {
  const page = document.getElementById("page");
  const stock = await api("/api/stock");
  const unknown = stock.site_only ? ["\u2014", t("stock_site_no_sales")] : null;
  const sample = stock.sample ? `<span class="sample-tag">${t("sample")}</span>` : "";
  page.innerHTML = `
    <div class="stock-page">
      <div class="stock-head">
        <h1>${t("stock_title")}</h1>
        ${sample}
      </div>
      <section class="stock-card">
        <div class="stock-drop" id="stock-drop">
          <strong>${t("stock_drop")}</strong>
          <button type="button" class="stock-pick" id="stock-pick">${t("stock_pick")}</button>
          <input id="stock-file" type="file" accept=".xlsx,.xls,.csv" hidden>
          <p>${t("stock_replace")}</p>
        </div>
        <p class="stock-err" id="stock-err"${(stock.errors || []).length ? "" : " hidden"}>${esc((stock.errors || []).map((item) => t(item.key, item)).join(" "))}</p>
        <div class="stock-now">
          <div><strong>${t("stock_now")}</strong> ${esc(stock.site_only ? t("stock_no_file") : t("stock_file", { name: stock.file_name, date: stock.file_date, count: stock.file_count }))}</div>
          <button type="button" class="stock-template" id="stock-template"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11"></path><path d="M7 11l5 5 5-5"></path><path d="M5 20h14"></path></svg>${t("stock_template")}</button>
        </div>
      </section>
      ${stockSiteHtml(stock.site)}
      <section class="stock-card">
        <h2>${t("stock_shows")}</h2>
        <div class="stock-tiles">
          ${stockTile(t("stock_in"), stock.in_stock, t("stock_on_way", { count: stock.on_the_way }))}
          ${stockTile(t("stock_sold"), ...(unknown || [stock.sold, t("stock_since", { date: stock.sold_since })]))}
          ${stockTile(t("stock_days"), ...(unknown || [t("stock_days_n", { count: stock.avg_days }), t("stock_after")]))}
          ${stockTile(t("stock_fast"), ...(unknown || [stock.fastest_model, t("stock_days_n", { count: stock.fastest_days })]))}
          ${stockTile(t("stock_most"), stock.most_model, t("stock_cars_n", { count: stock.most_count }))}
          ${stockTile(t("stock_low"), ...(unknown || [stock.running_out_model, t("stock_left", { count: stock.running_out_left })]))}
        </div>
      </section>
      <a class="stock-next" href="/cars">${t("to_cars")}</a>
    </div>`;
  const drop = document.getElementById("stock-drop");
  const input = document.getElementById("stock-file");
  document.getElementById("stock-pick").addEventListener("click", () => input.click());
  input.addEventListener("change", () => takeStockFile(input.files && input.files[0]));
  drop.addEventListener("dragover", (event) => {
    event.preventDefault();
    drop.classList.add("over");
  });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (event) => {
    event.preventDefault();
    drop.classList.remove("over");
    takeStockFile(event.dataTransfer && event.dataTransfer.files[0]);
  });
  document.getElementById("stock-template").addEventListener("click", stockTemplate);
  const siteRead = document.getElementById("stock-site-read");
  if (siteRead) siteRead.addEventListener("click", readStockSite);
}

async function render() {
  const path = location.pathname;
  showLoading(state.labels.loading || "");
  if (!(await api("/api/login")).logged_in) return renderLogin();
  if (path === "/login") return location.replace("/cars");
  showLogin(false);
  if (path === "/" || path === "/cars") return renderCars();
  if (path === "/ranking" || path.startsWith("/ranking")) return renderRanking();
  if (path === "/bids" || path.startsWith("/bids")) return renderBids();
  if (path === "/favourites" || path.startsWith("/favourites")) return renderFavourites();
  if (path === "/report" || path.startsWith("/report")) return renderReport();
  if (path === "/listing" || path.startsWith("/listing")) {
    const url = new URLSearchParams(location.search).get("url") || "";
    return location.replace("/report?url=" + encodeURIComponent(url));
  }
  if (path === "/stock" || path.startsWith("/stock")) return renderStock();
  if (path === "/settings" || path.startsWith("/settings")) return renderSettings();
  document.getElementById("page").innerHTML = "";
}

const PROMPT_ORDER = [
  ["sheet", "prompt_sheet"],
  ["full", "prompt_full"],
  ["plan", "prompt_plan"],
];
const PROMPT_VARS = [
  ["{{budget}}", "prompt_var_budget"],
  ["{{costs}}", "prompt_var_costs"],
  ["{{stock_summary}}", "prompt_var_stock"],
  ["{{sales_stats}}", "prompt_var_sales"],
  ["{{candidates}}", "prompt_var_candidates"],
  ["{{weights}}", "prompt_var_weights"],
];
const PROMPT_VARS_REPORT = [
  ["{{glossary}}", "prompt_var_glossary"],
  ["{{car}}", "prompt_var_car"],
  ["{{sheet}}", "prompt_var_sheet"],
  ["{{history}}", "prompt_var_history"],
  ["{{flags}}", "prompt_var_flags"],
  ["{{checks}}", "prompt_var_checks"],
];
const COST_FIELDS = [
  ["yen_per_eur", "cost_rate"],
  ["auction_fee_yen", "cost_auction"],
  ["agent_fee_yen", "cost_agent"],
  ["inland_yen", "cost_inland"],
  ["freight_eur", "cost_ship"],
  ["insurance_pct", "cost_ins"],
  ["duty_pct", "cost_duty"],
  ["vat_pct", "cost_vat"],
  ["registration_eur", "cost_reg"],
  ["preparation_eur", "cost_prep"],
  ["min_profit_pct", "cost_margin"],
];

function costShown(value) {
  const [whole, decimals] = String(value ?? "").split(".");
  return dotted(whole) + (decimals ? "," + decimals : "");
}

function settingsNote(id, key, bad) {
  const note = document.getElementById(id);
  if (!note) return;
  note.textContent = key ? t(key) : "";
  note.className = "settings-note " + (bad ? "settings-bad" : "settings-ok");
}

async function saveSettings(noteId, path, body, editing) {
  settingsNote(noteId, "");
  let reply;
  try {
    reply = await api(path, body);
  } catch (err) {
    reply = null;
  }
  // On failure the page is not drawn again, so what the user typed stays in the fields.
  if (!reply || !reply.ok) return settingsNote(noteId, "settings_save_failed", true);
  const partly = (reply.kept || []).length > 0;
  try {
    await renderSettings(editing);
  } finally {
    settingsNote(noteId, partly ? "settings_saved_partly" : "settings_saved", partly);
  }
}

async function renderSettings(openId) {
  const page = document.getElementById("page");
  const data = await api("/api/settings");
  const costs = await api("/api/costs");
  const editing = openId || "plan";
  const rows = PROMPT_ORDER.map(([id, label]) => {
    if (id === editing) {
      const fieldList = id === "plan" ? PROMPT_VARS : PROMPT_VARS_REPORT.filter(([name]) => id === "full" || name === "{{glossary}}");
      const fields = `
        <div class="prompt-fields-title">${t("prompt_fields")}</div>
        <div class="prompt-fields">${fieldList.map(([name, what]) => `<span><code>${esc(name)}</code> ${t(what)}</span>`).join("")}</div>`;
      return `<div class="prompt-open">
        <div class="prompt-open-head"><label for="prompt-text">${t(label)}</label><span class="prompt-editing">${t("prompt_editing")}</span></div>
        <textarea id="prompt-text" rows="${id === "plan" ? 26 : 12}"></textarea>
        ${fields}
        <div class="settings-actions">
          <button type="button" class="settings-save" id="prompt-save">${t("settings_save")}</button>
          <button type="button" class="settings-quiet" id="prompt-reset">${t("reset")}</button>
          <span class="settings-note" id="prompt-note" role="status"></span>
        </div>
      </div>`;
    }
    return `<div class="prompt-row"><strong>${t(label)}</strong><button type="button" class="prompt-edit" data-prompt="${id}">${t("prompt_edit")}</button></div>`;
  }).join("");
  page.innerHTML = `
    <div class="settings-page">
      <h1>${t("settings_title")}</h1>
      <section class="settings-card">
        <h2>${t("settings_account")}</h2>
        <div class="settings-account">
          <div>
            <div class="settings-phone">${esc(data.phone_masked)}</div>
            ${data.logged_in ? `<div class="settings-until">${t("settings_until", { date: untilText(data.connected_until) })}</div>` : ""}
          </div>
          <button type="button" class="settings-quiet" id="settings-logout"${data.logged_in ? "" : " disabled"}>${t("settings_logout")}</button>
        </div>
      </section>
      <section class="settings-card">
        <h2>${t("settings_ai")}</h2>
        <div class="settings-grid">
          <label>${t("settings_provider")}<select id="ai-service">${(data.ai_providers || []).map((row) => `<option value="${esc(row.name)}"${row.name === data.ai_provider ? " selected" : ""}>${esc(row.name)}</option>`).join("")}</select></label>
          <label>${t("settings_model")}<select id="ai-model"></select></label>
        </div>
        <label>${t("settings_key")}<input id="ai-key" value="${esc(data.ai_key_masked)}"></label>
        <div class="settings-actions">
          <button type="button" class="settings-save" id="ai-save">${t("settings_save")}</button>
          <button type="button" class="settings-quiet" id="ai-test">${t("settings_test")}</button>
          <span class="settings-note" id="ai-note" role="status"></span>
          <span class="settings-ok" id="ai-ok"${data.ai_ok ? "" : " hidden"}>${t("settings_ok")}</span>
          <span class="settings-bad" id="ai-bad" hidden></span>
        </div>
      </section>
      <section class="settings-card">
        <div class="settings-costs-head"><h2>${t("settings_costs")}</h2>${costs.sample ? `<span class="sample-tag">${t("sample")}</span>` : ""}</div>
        <div class="settings-grid">
          ${COST_FIELDS.map(([key, label]) => `<label>${t(label)}<input id="cost-${key}" value="${esc(costShown(costs[key]))}"></label>`).join("")}
        </div>
        <div class="settings-actions">
          <button type="button" class="settings-save" id="costs-save">${t("settings_save")}</button>
          <span class="settings-note" id="costs-note" role="status"></span>
        </div>
      </section>
      <section class="settings-card settings-prompts">
        <h2>${t("settings_prompts")}</h2>
        ${rows}
      </section>
    </div>`;
  document.getElementById("prompt-text").value = data.prompts[editing] || "";
  const providerSelect = document.getElementById("ai-service");
  const modelSelect = document.getElementById("ai-model");
  const fillModels = () => {
    const chosen = (data.ai_providers || []).find((row) => row.name === providerSelect.value);
    const models = (chosen && chosen.models) || [];
    const current = models.includes(data.ai_model) ? data.ai_model : models[0] || "";
    modelSelect.innerHTML = models.map((name) => `<option value="${esc(name)}"${name === current ? " selected" : ""}>${esc(name)}</option>`).join("");
  };
  fillModels();
  providerSelect.addEventListener("change", () => {
    data.ai_model = "";
    fillModels();
  });
  document.getElementById("settings-logout").addEventListener("click", async () => {
    await api("/api/settings/logout", {});
    location.href = "/login";
  });
  page.querySelectorAll(".settings-card").forEach((card) => card.addEventListener("input", () => {
    const note = card.querySelector(".settings-note");
    if (note) note.textContent = "";
  }));
  document.getElementById("ai-save").addEventListener("click", () => {
    saveSettings("ai-note", "/api/settings", {
      provider: document.getElementById("ai-service").value,
      model: document.getElementById("ai-model").value,
      key: document.getElementById("ai-key").value,
    }, editing);
  });
  document.getElementById("costs-save").addEventListener("click", () => {
    const values = {};
    COST_FIELDS.forEach(([key]) => { values[key] = document.getElementById("cost-" + key).value; });
    saveSettings("costs-note", "/api/costs", values, editing);
  });
  document.getElementById("ai-test").addEventListener("click", async () => {
    const result = await api("/api/settings/test", {});
    document.getElementById("ai-ok").hidden = !result.ok;
    const bad = document.getElementById("ai-bad");
    bad.hidden = !!result.ok;
    bad.textContent = result.ok ? "" : (result.error || t("settings_bad"));
  });
  page.querySelectorAll("[data-prompt]").forEach((btn) => {
    btn.addEventListener("click", () => renderSettings(btn.getAttribute("data-prompt")));
  });
  document.getElementById("prompt-save").addEventListener("click", () => {
    saveSettings("prompt-note", "/api/settings/prompt", { id: editing, text: document.getElementById("prompt-text").value }, editing);
  });
  document.getElementById("prompt-reset").addEventListener("click", () => {
    saveSettings("prompt-note", "/api/settings/prompt/reset", { id: editing }, editing);
  });
}

const LOGIN_ERRORS = ["bad_phone", "bad_code", "code_refused", "no_request", "no_token", "no_browser",
  "window_closed", "window_failed", "timeout", "unreachable"];

function untilText(seconds) {
  return new Date(seconds * 1000).toLocaleDateString("el-GR", { day: "numeric", month: "short" });
}

function loginErrorHtml(data) {
  if (!LOGIN_ERRORS.includes(data.error)) return "";
  const detail = data.detail ? ` (${esc(data.detail)})` : "";
  return `<p class="login-err" role="alert">${t("login_err_" + data.error)}${detail}</p>`;
}

function showLogin(on) {
  document.body.classList.toggle("signed-out", on);
}

async function renderLogin(view, known) {
  showLogin(true);
  const page = document.getElementById("page");
  const data = known || await api("/api/login");
  const step = data.step !== "phone" ? data.step : (view || (data.error ? "phone" : "welcome"));
  const error = loginErrorHtml(data);
  let body;
  if (step === "welcome") {
    body = `<h1>${t("login_welcome")}</h1>
      <p>${t("login_lead")}</p>
      <button type="button" class="login-go" id="login-open">${t("login_go")}</button>`;
  } else if (step === "window") {
    body = `<h1>${t("login_window_title")}</h1>
      <p>${t("login_window_lead")}</p>
      <button type="button" class="login-link" id="login-cancel">${t("login_back")}</button>`;
  } else if (step === "code") {
    body = `<h1 class="small">${t("login_code_title")}</h1>
      <p>${t("login_code_lead")}</p>
      <form id="login-code-form">
        <label for="login-code">${t("login_code")}</label>
        <input id="login-code" class="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6">
        ${error}
        <button type="submit" class="login-go">${t("login_continue")}</button>
      </form>
      <button type="button" class="login-link" id="login-again">${t("login_new_code")}</button>
      <button type="button" class="login-link" id="login-cancel">${t("login_back")}</button>`;
  } else {
    body = `<h1 class="small">${t("login_phone_title")}</h1>
      <form id="login-phone-form">
        <label for="login-phone">${t("login_phone")}</label>
        <input id="login-phone" type="tel" inputmode="tel" autocomplete="tel" value="${esc(data.phone || "+357 ")}">
        ${error}
        <button type="submit" class="login-go">${t("login_send")}</button>
      </form>
      <button type="button" class="login-link" id="login-welcome">${t("login_back")}</button>`;
  }
  page.innerHTML = `<div class="login"><section class="login-card"><div class="login-brand">LotCheck</div>${body}</section></div>`;

  const on = (id, event, run) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener(event, run);
  };
  const send = (path, payload, next) => async (ev) => {
    ev.preventDefault();
    page.querySelectorAll("button").forEach((btn) => { btn.disabled = true; });
    const reply = await api(path, payload());
    if (next) return next(reply);
    return renderLogin("phone", reply);
  };
  on("login-open", "click", () => renderLogin("phone", Object.assign({}, data, { error: "" })));
  on("login-welcome", "click", () => renderLogin("welcome", Object.assign({}, data, { error: "" })));
  on("login-cancel", "click", send("/api/login/cancel", () => ({})));
  on("login-again", "click", send("/api/login", () => ({ phone: data.phone })));
  on("login-phone-form", "submit", send("/api/login", () => ({ phone: document.getElementById("login-phone").value })));
  on("login-code-form", "submit", send("/api/login/code", () => ({ code: document.getElementById("login-code").value }), (reply) => {
    if (reply.logged_in && reply.step === "phone" && !reply.error) {
      location.replace("/cars");
      return null;
    }
    return renderLogin("phone", reply);
  }));
  const field = page.querySelector("input");
  if (field) {
    field.focus();
    field.setSelectionRange(field.value.length, field.value.length);
  }
  if (step === "window") waitForLoginWindow();
}

async function waitForLoginWindow() {
  const card = document.querySelector(".login-card");
  while (card.isConnected) {
    await new Promise((resolve) => setTimeout(resolve, 700));
    if (!card.isConnected) return;
    const data = await api("/api/login");
    if (data.step !== "window" && card.isConnected) {
      await renderLogin("phone", data);
      return;
    }
  }
}

async function boot() {
  showLoading("");
  state.labels = await api("/api/labels");
  applyLabels();
  if ((await api("/api/login")).logged_in) await loadBasket();
  markNav();
  await render();
}

boot();
