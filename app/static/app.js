"use strict";

const rules = JSON.parse(document.getElementById("rules-config").textContent);
const draftRules = JSON.parse(document.getElementById("draft-rules-config").textContent);
const storageKey = "deck-scout-inventory-v1";
let parts = [];
let quantities = new Map();
let toastTimer;
let working = false;
let eligibleEvents = 0;
let ready = false;
let inventoryLoading = false;
let inventoryRevision = 0;
const $ = (id) => document.getElementById(id);
const SVG_NS = "http://www.w3.org/2000/svg";
const ROLE_LABELS = {
  blade: "Blade",
  ratchet: "Ratchet",
  bit: "Bit",
  lockChip: "Lock chip",
  overBlade: "Over blade",
  assistBlade: "Assist blade",
};
const SPRITE_PALETTES = {
  blade: ["#174f42", "#d5ed88"],
  ratchet: ["#182d29", "#fcf1dc"],
  bit: ["#bd653e", "#fffefa"],
  lockChip: ["#2b4c59", "#dceef2"],
  overBlade: ["#5d3a6a", "#f2e8f7"],
  assistBlade: ["#4d5c2a", "#eef5d8"],
};
let activeTab = "builder";
let catalogCategory = "all";
const CX_ROLES = new Set(["lockChip", "overBlade", "assistBlade"]);
const ROMAN_SLOTS = ["I", "II", "III"];
const metaState = {
  window: "1m",
  dataset: "eligible",
  sort: "share",
  requestSeq: 0,
  loadedKey: null,
  expandedBladeId: null,
};

function svgElement(tag, attrs = {}) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

function spriteShortText(role, name) {
  const clean = (name || "?").trim();
  if (role === "ratchet") {
    const m = clean.match(/\d+-\d+|[A-Z]-\d+/i);
    if (m) return m[0].slice(0, 4).toUpperCase();
  }
  const words = clean.replace(/[^A-Za-z0-9 ]/g, " ").trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
  return clean.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase() || "?";
}

function renderPartSprite(role, name, size = 48) {
  const [bg, fg] = SPRITE_PALETTES[role] || ["#182d29", "#f6f5ef"];
  const wrap = element("span", "part-sprite");
  wrap.style.width = `${size}px`;
  wrap.style.height = `${size}px`;
  wrap.setAttribute("aria-hidden", "true");
  const svg = svgElement("svg", { viewBox: "0 0 48 48", width: size, height: size });
  svg.append(svgElement("rect", { x: 0, y: 0, width: 48, height: 48, rx: 10, fill: bg }));
  if (role === "blade") {
    svg.append(svgElement("circle", { cx: 24, cy: 24, r: 17, fill: "none", stroke: fg, "stroke-width": 2, "stroke-dasharray": "8 4" }));
    svg.append(svgElement("circle", { cx: 24, cy: 24, r: 11, fill: "none", stroke: fg, "stroke-width": 1.2, opacity: "0.7" }));
  } else if (role === "ratchet") {
    svg.append(svgElement("polygon", { points: "24,6 38,14 38,34 24,42 10,34 10,14", fill: "none", stroke: fg, "stroke-width": 2 }));
  } else if (role === "bit") {
    svg.append(svgElement("circle", { cx: 24, cy: 24, r: 14, fill: "none", stroke: fg, "stroke-width": 2 }));
    svg.append(svgElement("circle", { cx: 24, cy: 24, r: 4, fill: fg, opacity: "0.35" }));
  } else {
    svg.append(svgElement("rect", { x: 7, y: 7, width: 34, height: 34, rx: 8, fill: "none", stroke: fg, "stroke-width": 1.8, "stroke-dasharray": "5 3" }));
  }
  const label = svgElement("text", {
    x: 24,
    y: 28,
    "text-anchor": "middle",
    fill: fg,
    "font-family": "ui-monospace, SFMono-Regular, Consolas, monospace",
    "font-size": role === "ratchet" ? 10 : 12,
    "font-weight": 700,
  });
  label.textContent = spriteShortText(role, name);
  svg.append(label);
  wrap.append(svg);
  return wrap;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("toast").hidden = true; }, 6500);
}

async function api(url, options = {}) {
  let response;
  try { response = await fetch(url, options); }
  catch { throw new Error("Could not reach Deck Scout. Check the local server, then try again."); }
  let data;
  try { data = await response.json(); }
  catch { throw new Error("Deck Scout returned an unreadable response. Try again."); }
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === "string" ? detail : "Please check the input and try again.");
  }
  return data;
}

function normalize(value) { return value.toLowerCase().replace(/[^a-z0-9]/g, ""); }
function identity(part) { return `${part.kind}:${normalize(part.name)}`; }

function resetBuildButton() {
  const label = $("preview-consent").checked ? "Generate preview "
    : eligibleEvents ? "Rank my lineups " : "Build lineups ";
  $("build-button").replaceChildren(document.createTextNode(label), element("span", "", "→"));
}

function inventoryFeedback(message, error = false) {
  $("inventory-feedback").textContent = message;
  $("inventory-feedback").hidden = false;
  $("inventory-feedback").classList.toggle("error", error);
}

function setInventoryLoading(value) {
  inventoryLoading = value;
  for (const id of ["load-sample", "import-csv", "clear-inventory"]) $(id).disabled = value;
  $("build-button").disabled = value || working || !ready;
}

function saveInventory() {
  try {
    const stored = parts.map((part) => ({
      kind: part.kind, name: part.name, quantity: quantities.get(part.id) || 0,
    }));
    localStorage.setItem(storageKey, JSON.stringify(stored));
  } catch { toast("Browser storage is unavailable. Keep this tab open to retain your quantities."); }
}

function restoreInventory() {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey) || "[]");
    const byName = new Map(stored.map((row) => [identity(row), row.quantity]));
    for (const part of parts) {
      const amount = byName.get(identity(part));
      if (Number.isInteger(amount) && amount >= 0 && amount <= 99) quantities.set(part.id, amount);
    }
  } catch { toast("The saved inventory could not be read. Load a sample or import your CSV."); }
}

function updateCategoryCounts() {
  const counts = { all: 0, blade: 0, ratchet: 0, bit: 0, cx: 0 };
  for (const part of parts) {
    const qty = quantities.get(part.id) || 0;
    if (qty <= 0) continue;
    counts.all += qty;
    if (part.kind === "blade" || part.kind === "ratchet" || part.kind === "bit") {
      counts[part.kind] += qty;
    } else if (CX_ROLES.has(part.kind)) {
      counts.cx += qty;
    }
  }
  const labels = {
    all: "All",
    blade: "Blades",
    ratchet: "Ratchets",
    bit: "Bits",
    cx: "CX parts",
  };
  for (const pill of document.querySelectorAll(".catalog-category-pills .pill-button")) {
    const key = pill.dataset.category;
    if (key in counts) pill.textContent = `${labels[key]} (${counts[key]})`;
  }
}

function updateCount() {
  const count = [...quantities.values()].reduce((sum, amount) => sum + amount, 0);
  $("inventory-count").textContent = `${count} ${count === 1 ? "part" : "parts"}`;
  updateCategoryCounts();
  const unsupported = parts.filter((part) => quantities.get(part.id) > 0 && !part.assembly_supported);
  $("inventory-warning").hidden = unsupported.length === 0;
  $("inventory-warning").textContent = unsupported.length
    ? `Excluded from lineups: ${unsupported.map((part) => part.name).join(", ")}. Their assembly metadata is unsupported or incomplete.` : "";
}

function renderCatalog() {
  const catalog = $("catalog");
  catalog.replaceChildren();
  const groups = [
    ["blade", "Blades"], ["ratchet", "Ratchets"], ["bit", "Bits"],
    ["lockChip", "Lock chips"], ["overBlade", "Over blades"], ["assistBlade", "Assist blades"],
  ];
  if (!parts.length) {
    catalog.append(element("p", "small-note", "Import your CSV to add parts, or seed the sample catalog using the README."));
  }
  for (const [kind, label] of groups) {
    if (catalogCategory === "cx" && !CX_ROLES.has(kind)) continue;
    if (catalogCategory !== "all" && catalogCategory !== "cx" && kind !== catalogCategory) continue;
    const query = normalize($("part-search").value);
    const entries = parts.filter((part) => part.kind === kind
      && (!$("owned-only").checked || quantities.get(part.id) > 0)
      && (!query || normalize(part.name).includes(query)));
    if (!entries.length) continue;
    const header = element("div", "category-header");
    header.append(element("h3", "", label), element("span", "", `${entries.length} TYPES`));
    catalog.append(header);
    for (const part of entries) {
      const amount = quantities.get(part.id) || 0;
      const row = element("div", `part-row${amount > 0 ? " owned" : ""}`);
      const main = element("div", "part-row-main");
      main.append(renderPartSprite(part.kind, part.name, 40));
      const name = element("div", "part-name", part.name);
      const configurationLabel = { simple: "Simple ratchet", simple_only: "Requires Simple ratchet" }[part.configuration] || part.configuration;
      if (part.configuration !== "conventional") name.append(element("small", "", `${configurationLabel}${part.assembly_supported ? "" : " · unsupported"}`));
      main.append(name);
      const stepper = element("div", "quantity");
      const minus = element("button", "", "−");
      const plus = element("button", "", "+");
      for (const button of [minus, plus]) button.type = "button";
      minus.setAttribute("aria-label", `Remove one ${part.name}`);
      plus.setAttribute("aria-label", `Add one ${part.name}`);
      const input = element("input");
      Object.assign(input, { type: "number", min: "0", max: "99", step: "1", value: String(amount) });
      input.inputMode = "numeric";
      input.setAttribute("aria-label", `${part.name} quantity`);
      minus.disabled = amount === 0;
      plus.disabled = amount === 99;
      const update = (next) => {
        const value = Math.max(0, Math.min(99, Math.floor(Number(next) || 0)));
        input.value = String(value);
        quantities.set(part.id, value);
        minus.disabled = value === 0;
        plus.disabled = value === 99;
        row.classList.toggle("owned", value > 0);
        updateCount();
        saveInventory();
        invalidateResults();
      };
      minus.addEventListener("click", () => update(Number(input.value) - 1));
      plus.addEventListener("click", () => update(Number(input.value) + 1));
      input.addEventListener("change", () => update(input.value));
      stepper.append(minus, input, plus);
      row.append(main, stepper);
      catalog.append(row);
    }
  }
  if (parts.length && !catalog.childElementCount) {
    catalog.append(element("p", "small-note", "No matching parts. Clear the search or turn off Owned only."));
  }
  updateCount();
}

function invalidateResults(message = "Inventory changed. Run the builder again to update these results.") {
  inventoryRevision += 1;
  if ($("results").dataset.generated === "true") {
    $("result-message").replaceChildren(element("p", "notice", message));
  }
}

function dateLabel(value) {
  return value ? new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : null;
}

async function refreshCoverage() {
  const data = await api("/evidence");
  eligibleEvents = data.eligible_events;
  if (!working) resetBuildButton();
  $("eligible-count").textContent = data.eligible_events;
  $("evidence-window").textContent = data.first_event
    ? `${dateLabel(data.first_event)} – ${dateLabel(data.last_event)}` : "No eligible reports imported";
  $("last-sync").textContent = dateLabel(data.last_sync) || "Not yet imported";
  const failed = ["failed", "partial"].includes(data.last_attempt_status)
    || data.coverage.pending > 0 || data.coverage.upstream_failure > 0;
  $("coverage-note").textContent = failed
    ? `Partial coverage: ${Object.entries(data.coverage).map(([state, count]) => `${count} ${state.replaceAll("_", " ")}`).join(", ")}.`
    : `${data.broader_events} X events with usable reports; only confirmed 3on3 stages affect ranking.`;
}

function evidenceDetails(events, label) {
  const details = element("details");
  details.append(element("summary", "", `${label} (${events.length})`));
  for (const event of events) {
    const link = element("a", "source-link", `${event.title} · ${dateLabel(event.date)}`);
    link.href = event.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    details.append(link);
    if (event.stage_verification) {
      details.append(element("p", "", `3on3 stage formats verified ${event.stage_verification.verified_on}.`));
    }
  }
  return details;
}

function renderResults(data) {
  const results = $("results");
  results.replaceChildren();
  results.dataset.generated = "true";
  const message = $("result-message");
  message.replaceChildren();
  for (const warning of data.warnings || []) message.append(element("p", "notice", warning));
  if (!data.lineups.length) {
    message.append(element("p", "notice", data.message));
    return;
  }
  data.lineups.forEach((lineup, index) => {
    const card = element("article", "result-card");
    const header = element("div", "result-heading");
    const heading = element("h3", "", `Lineup ${String(index + 1).padStart(2, "0")}`);
    heading.id = `lineup-${index + 1}`;
    heading.tabIndex = -1;
    card.setAttribute("aria-labelledby", heading.id);
    header.append(heading);
    header.append(element("span", "", `${lineup.reported_combos}/3 REPORTED`));
    card.append(header);
    const status = data.rules_verified ? "Deck composition passed WBO base 3on3 checks"
      : lineup.reported_combos ? "EVIDENCE-RANKED · WBO LEGALITY NOT CERTIFIED"
      : "PROVISIONAL PREVIEW · NO MATCHING EVIDENCE · LEGALITY NOT CERTIFIED";
    card.append(element("div", `result-status${data.rules_verified ? " verified" : ""}`, status));
    if (data.rules_verified && data.rules_profile) {
      const source = element("a", "source-link", `Rulebook · reviewed ${data.rules_profile.reviewed_on} ↗`);
      source.href = data.rules_profile.source_url;
      source.target = "_blank";
      source.rel = "noopener noreferrer";
      const profile = element("div", "result-footnote", data.rules_profile.id);
      profile.append(source);
      card.append(profile);
    }
    const beysGrid = element("div", "lineup-beys");
    lineup.combos.forEach((combo, comboIndex) => {
      const row = element("div", "combo-row bey-card");
      const slotRow = element("div", "bey-card-head");
      slotRow.append(element("span", "bey-slot-badge", ROMAN_SLOTS[comboIndex] || String(comboIndex + 1)));
      const bladePart = (combo.components || []).find((part) => part.role === "blade");
      const heroRole = bladePart ? bladePart.role : "blade";
      const heroName = bladePart ? bladePart.name : combo.label;
      const hero = element("div", "bey-hero");
      hero.append(renderPartSprite(heroRole, heroName, 64));
      slotRow.append(hero);
      const title = element("div", "combo-title");
      title.append(element("h4", "", combo.label));
      row.append(slotRow, title);
      if (combo.components) {
        const compList = element("div", "bey-components");
        for (const part of combo.components) {
          const chip = element("span", "bey-comp-chip");
          chip.append(renderPartSprite(part.role, part.name, 34));
          const textWrap = element("span", "bey-comp-text");
          textWrap.append(document.createTextNode(`${ROLE_LABELS[part.role] || part.role}: ${part.name}`));
          chip.append(textWrap);
          compList.append(chip);
        }
        row.append(compList);
      }
      row.append(element("span", `evidence-tag${combo.event_support ? " reported" : ""}`, combo.event_support
        ? `${combo.event_support} / ${data.evidence.eligible_events} eligible events`
        : "NO REPORTS IN ELIGIBLE IMPORTED DATA"));
      if (!combo.event_support) row.append(element("p", "", "Generated from your parts. Performance has not been established by this dataset."));
      if (combo.events.length) row.append(evidenceDetails(combo.events, "Eligible event evidence"));
      if (combo.broader_events.length) row.append(evidenceDetails(combo.broader_events, "Broader X evidence · excluded from score"));
      beysGrid.append(row);
    });
    card.append(beysGrid);
    card.append(element("div", "result-footnote", `${lineup.event_support} total combo-event supports. Reports do not show that these three combos were used together.`));
    results.append(card);
  });
  const method = element("div", "explanation");
  method.append(element("strong", "", "WHY THESE LINEUPS?"), element("span", "", data.message));
  results.append(method);
  if (!data.evidence.eligible_events) {
    message.prepend(element("p", "notice", "No eligible tournament evidence has been imported. These previews use a stable ordering, not predicted performance."));
  } else if (!data.lineups[0].reported_combos) {
    message.prepend(element("p", "notice", "No eligible reports match your buildable combos. These lineups tie at zero and use a stable ordering."));
  } else {
    message.prepend(element("p", "notice evidence-ready", `Ranked using ${data.evidence.eligible_events} source-verified 3on3 events. Scores measure tournament reporting, not win rates.`));
  }
}

$("load-sample").addEventListener("click", async () => {
  if (inventoryLoading) return;
  setInventoryLoading(true);
  try {
    const data = await api("/inventory/sample");
    quantities = new Map(data.inventory.map((row) => [row.part_id, row.quantity]));
    $("preview-consent").checked = parts.some((part) => quantities.get(part.id) && !part.catalog_available);
    resetBuildButton();
    $("owned-only").checked = true;
    $("part-search").value = "";
    renderCatalog();
    saveInventory();
    invalidateResults();
    inventoryFeedback("Sample inventory loaded. It contains no tournament evidence.");
  } catch (error) { inventoryFeedback(error.message, true); }
  finally { setInventoryLoading(false); }
});

$("clear-inventory").addEventListener("click", () => {
  quantities.clear();
  $("owned-only").checked = false;
  renderCatalog();
  saveInventory();
  invalidateResults();
  inventoryFeedback("Inventory cleared. Import a CSV, load the sample, or set quantities below.");
});

$("import-csv").addEventListener("click", () => $("csv-file").click());
$("csv-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file || inventoryLoading) return;
  setInventoryLoading(true);
  try {
    if (file.size > 100_000) throw new Error("Inventory CSV must be smaller than 100 KB.");
    const data = await api("/inventory/import", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ csv_text: await file.text() }),
    });
    parts = data.parts;
    quantities = new Map(data.inventory.map((row) => [row.part_id, row.quantity]));
    $("owned-only").checked = true;
    $("part-search").value = "";
    renderCatalog();
    saveInventory();
    invalidateResults();
    inventoryFeedback("Inventory imported. Editorial labels do not affect ranking.");
  } catch (error) { inventoryFeedback(error.message, true); }
  finally {
    event.target.value = "";
    setInventoryLoading(false);
  }
});

$("build-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (working || inventoryLoading || !ready) return;
  working = true;
  const revision = inventoryRevision;
  $("build-button").disabled = true;
  $("results").setAttribute("aria-busy", "true");
  $("result-message").replaceChildren(element("p", "notice", "Building lineups from your current inventory…"));
  $("build-button").textContent = eligibleEvents ? "Ranking lineups…" : "Building previews…";
  try {
    const preview = $("preview-consent").checked;
    const data = await api("/recommendations", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        inventory: [...quantities].filter(([, quantity]) => quantity > 0)
          .map(([part_id, quantity]) => ({ part_id, quantity })),
        ruleset: preview ? draftRules.id : rules.id, allow_provisional: preview,
      }),
    });
    eligibleEvents = data.evidence?.eligible_events ?? eligibleEvents;
    if (revision !== inventoryRevision) {
      $("result-message").replaceChildren(element("p", "notice", "Inventory or rule profile changed while building. Run the builder again for current results."));
    } else {
      renderResults(data);
      const target = $("results").querySelector("h3") || $("result-message");
      target.tabIndex = -1;
      target.focus();
    }
  } catch (error) {
    $("result-message").replaceChildren(element("p", "notice error", error.message));
  }
  finally {
    working = false;
    $("results").setAttribute("aria-busy", "false");
    $("build-button").disabled = inventoryLoading || !ready;
    resetBuildButton();
  }
});

async function initialize() {
  ready = false;
  setInventoryLoading(true);
  $("retry-connection").disabled = true;
  $("catalog").setAttribute("aria-busy", "true");
  try {
    const data = await api("/parts");
    parts = data.parts;
    restoreInventory();
    $("owned-only").checked = [...quantities.values()].some((quantity) => quantity > 0);
    renderCatalog();
    await refreshCoverage();
    ready = true;
    $("connection-status").hidden = true;
    $("build-button").disabled = working || inventoryLoading;
  } catch (error) {
    if (!parts.length) $("catalog").replaceChildren(element("p", "notice", "Catalog unavailable. Retry the connection above."));
    $("connection-message").textContent = error.message;
    $("connection-status").hidden = false;
    $("build-button").textContent = "Connection needed";
    $("eligible-count").textContent = "—";
    $("evidence-window").textContent = "Unavailable";
    $("last-sync").textContent = "Unavailable";
    $("coverage-note").textContent = "Evidence coverage unavailable. Retry the connection.";
  } finally {
    setInventoryLoading(false);
    $("retry-connection").disabled = false;
    $("catalog").setAttribute("aria-busy", "false");
  }
}

$("part-search").addEventListener("input", renderCatalog);
$("owned-only").addEventListener("change", renderCatalog);
for (const pill of document.querySelectorAll(".catalog-category-pills .pill-button")) {
  pill.addEventListener("click", () => {
    const next = pill.dataset.category || "all";
    catalogCategory = next;
    for (const p of document.querySelectorAll(".catalog-category-pills .pill-button")) {
      const active = p === pill;
      p.classList.toggle("is-active", active);
      p.setAttribute("aria-pressed", String(active));
    }
    renderCatalog();
  });
}
$("preview-consent").addEventListener("change", () => {
  if (!working && ready) resetBuildButton();
  invalidateResults("Rule profile changed. Run the builder again to update these results.");
});
$("retry-connection").addEventListener("click", initialize);

function formatCoverageSummary(coverage) {
  if (!coverage || !coverage.total_events) return "No X events imported";
  const statuses = Object.entries(coverage.by_status || {})
    .map(([status, count]) => `${count} ${status.replaceAll("_", " ")}`)
    .join(", ");
  const sources = Object.entries(coverage.by_source || {})
    .map(([src, counts]) => {
      const total = Object.values(counts).reduce((sum, n) => sum + n, 0);
      return `${src}: ${total}`;
    })
    .join(", ");
  const winSources = (coverage.window_sources || []).join(", ") || "none";
  return `${coverage.total_events} total (${statuses}) · Sources [${sources}] · Window active: ${coverage.window_events} (${winSources})`;
}

function resetMetaSummary(label) {
  $("meta-dataset-badge").textContent = metaState.dataset === "broader" ? "BROADER X REPORTS" : "ELIGIBLE 3ON3";
  $("meta-date-bounds").textContent = label;
  $("meta-denominator").textContent = "—";
  $("meta-events-count").textContent = "—";
  $("meta-coverage-label").textContent = label;
  $("meta-denominator-note").textContent = "";
}

function renderMetaBlades(data) {
  const list = $("meta-list");
  const status = $("meta-status");
  status.replaceChildren();
  list.replaceChildren();

  $("meta-dataset-badge").textContent = data.dataset === "broader" ? "BROADER X REPORTS" : "ELIGIBLE 3ON3";
  $("meta-date-bounds").textContent = data.window_start && data.window_end
    ? `${data.window_start} – ${data.window_end} (anchor ${data.anchor_date})`
    : "No qualifying dates";
  $("meta-denominator").textContent = String(data.denominator_observations ?? 0);
  $("meta-events-count").textContent = String(data.distinct_events ?? 0);
  $("meta-coverage-label").textContent = formatCoverageSummary(data.coverage);
  $("meta-denominator-note").textContent = `${data.dataset_label}. ${data.denominator_definition} Incomplete builds are omitted from top builds below while remaining in observation totals.`;

  if (!data.blades || !data.blades.length) {
    const empty = element("div", "meta-empty-card");
    empty.append(
      element("h3", "", "No qualifying Blade observations in this window."),
      element("p", "small-note", "Try expanding the date window (e.g. 12 months or All imported) or switching to Broader imported X reports."),
    );
    list.append(empty);
    return;
  }

  for (const blade of data.blades) {
    const card = element("article", "meta-card");
    const isExpanded = metaState.expandedBladeId === blade.part_id;
    const btn = element("button", "meta-row-btn");
    btn.type = "button";
    btn.setAttribute("aria-expanded", String(isExpanded));

    const rankEl = element("span", "meta-rank", `#${blade.rank}`);
    const sprite = renderPartSprite("blade", blade.name, 48);

    const idCol = element("div", "meta-blade-id");
    const nameRow = element("div", "meta-blade-name", blade.name);
    if (blade.system) nameRow.append(element("span", "meta-sys-badge", blade.system));
    if (blade.configuration && blade.configuration !== "conventional") {
      nameRow.append(element("span", "meta-sys-badge", blade.configuration.toUpperCase()));
    }
    idCol.append(nameRow);
    const subParts = [];
    if (blade.aliases && blade.aliases.length) subParts.push(`Also: ${blade.aliases.join(", ")}`);
    subParts.push(`${blade.observation_count} / ${data.denominator_observations} obs`);
    idCol.append(element("div", "meta-blade-sub", subParts.join(" · ")));

    const shareWrap = element("div", "meta-share-wrap");
    const track = element("div", "meta-bar-track");
    const fill = element("div", "meta-bar-fill");
    fill.style.width = `${Math.max(0, Math.min(100, blade.share_pct))}%`;
    track.append(fill);
    shareWrap.append(
      track,
      element("span", "meta-share-text", `${blade.share_pct}% of qualifying observations`),
    );

    const metrics = element("div", "meta-metrics");
    const placementText = blade.placement_known_observations > 0
      ? `${blade.first_place_observations} 1st-place (${blade.placement_known_observations} placed)`
      : "Placement unrecorded";
    metrics.append(
      element("span", "", `${blade.distinct_events} events`),
      element("span", "", placementText),
      element("span", "meta-chevron", isExpanded ? "▲" : "▼"),
    );

    btn.append(rankEl, sprite, idCol, shareWrap, metrics);

    const drawer = element("div", "meta-drawer");
    drawer.hidden = !isExpanded;
    drawer.append(
      element("p", "meta-drawer-title", `TOP COMPLETE REPORTED BUILDS (${blade.top_combos.length})`),
    );

    if (!blade.top_combos.length) {
      drawer.append(
        element("p", "small-note", "No complete reported builds in this window (incomplete builds are excluded here)."),
      );
    } else {
      const comboList = element("div", "meta-combo-list");
      for (const combo of blade.top_combos) {
        const item = element("div", "meta-combo-item");
        const partsWrap = element("div", "meta-combo-parts");
        if (combo.assembly_status && combo.assembly_status !== "conventional") {
          partsWrap.append(
            element("span", "meta-combo-badge", combo.assembly_status.replace("_", " ").toUpperCase()),
          );
        }
        for (const comp of combo.components) {
          const chip = element("span", "meta-part-chip");
          chip.append(renderPartSprite(comp.role, comp.name, 34));
          const textWrap = element("span");
          textWrap.append(
            element("small", "", ROLE_LABELS[comp.role] || comp.role),
            document.createTextNode(comp.name),
          );
          chip.append(textWrap);
          partsWrap.append(chip);
        }
        const statsText = `${combo.observation_count} obs (${combo.within_blade_share_pct}% of blade) · ${combo.distinct_events} events · ${combo.first_place_observations} 1st-place`;
        const summary = element("div", "meta-combo-summary");
        const shareTrack = element("div", "meta-bar-track");
        const shareFill = element("div", "meta-bar-fill");
        shareFill.style.width = `${Math.max(0, Math.min(100, combo.within_blade_share_pct))}%`;
        shareTrack.setAttribute("aria-hidden", "true");
        shareTrack.append(shareFill);
        summary.append(shareTrack, element("div", "meta-combo-stats", statsText));
        item.append(partsWrap, summary);
        comboList.append(item);
      }
      drawer.append(comboList);
    }

    btn.addEventListener("click", () => {
      const next = metaState.expandedBladeId === blade.part_id ? null : blade.part_id;
      metaState.expandedBladeId = next;
      for (const other of list.querySelectorAll(".meta-card")) {
        const b = other.querySelector(".meta-row-btn");
        const d = other.querySelector(".meta-drawer");
        const open = other === card && next !== null;
        b.setAttribute("aria-expanded", String(open));
        d.hidden = !open;
        const chev = b.querySelector(".meta-chevron");
        if (chev) chev.textContent = open ? "▲" : "▼";
      }
    });

    card.append(btn, drawer);
    list.append(card);
  }
}

async function loadMetaBlades(force = false) {
  const key = `${metaState.dataset}|${metaState.window}|${metaState.sort}`;
  if (!force && metaState.loadedKey === key) return;
  const seq = ++metaState.requestSeq;
  metaState.loadedKey = null;
  const list = $("meta-list");
  const status = $("meta-status");
  list.replaceChildren();
  resetMetaSummary("Loading…");
  list.setAttribute("aria-busy", "true");
  status.replaceChildren(element("p", "notice", "Loading Blade Meta statistics…"));
  try {
    const params = new URLSearchParams({
      window: metaState.window,
      dataset: metaState.dataset,
      sort: metaState.sort,
    });
    const data = await api(`/api/meta/blades?${params.toString()}`);
    if (seq !== metaState.requestSeq) return;
    metaState.loadedKey = key;
    renderMetaBlades(data);
  } catch (error) {
    if (seq !== metaState.requestSeq) return;
    list.replaceChildren();
    resetMetaSummary("Unavailable");
    const errBox = element("div", "notice error");
    errBox.append(element("p", "", error.message));
    const retry = element("button", "button secondary", "Retry Meta");
    retry.type = "button";
    retry.addEventListener("click", () => loadMetaBlades(true));
    errBox.append(retry);
    status.replaceChildren(errBox);
  } finally {
    if (seq === metaState.requestSeq) list.setAttribute("aria-busy", "false");
  }
}

function setActiveTab(tab, { updateHash = true } = {}) {
  const next = tab === "meta" ? "meta" : "builder";
  activeTab = next;
  $("builder-view").hidden = next !== "builder";
  $("meta-view").hidden = next !== "meta";
  for (const [id, name] of [["nav-builder", "builder"], ["nav-meta", "meta"]]) {
    const link = $(id);
    const active = next === name;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (updateHash) {
    const targetHash = next === "meta" ? "#meta" : "#builder";
    if (location.hash !== targetHash) history.pushState(null, "", targetHash);
  }
  if (next === "meta") loadMetaBlades();
}

function syncTabFromHash() {
  if (location.hash === "#meta") setActiveTab("meta", { updateHash: false });
  else setActiveTab("builder", { updateHash: false });
}

$("nav-builder").addEventListener("click", (event) => {
  event.preventDefault();
  setActiveTab("builder");
});
$("nav-meta").addEventListener("click", (event) => {
  event.preventDefault();
  setActiveTab("meta");
});
document.querySelector(".skip-link").addEventListener("click", () => {
  if (activeTab !== "builder") setActiveTab("builder", { updateHash: false });
});
window.addEventListener("hashchange", syncTabFromHash);

$("meta-dataset").addEventListener("change", (event) => {
  metaState.dataset = event.target.value;
  metaState.expandedBladeId = null;
  loadMetaBlades(true);
});
$("meta-window").addEventListener("change", (event) => {
  metaState.window = event.target.value;
  metaState.expandedBladeId = null;
  loadMetaBlades(true);
});
for (const pill of document.querySelectorAll(".sort-pills .pill-button")) {
  pill.addEventListener("click", () => {
    const nextSort = pill.dataset.sort;
    if (!nextSort || metaState.sort === nextSort) return;
    metaState.sort = nextSort;
    metaState.expandedBladeId = null;
    for (const p of document.querySelectorAll(".sort-pills .pill-button")) {
      const active = p === pill;
      p.classList.toggle("is-active", active);
      p.setAttribute("aria-pressed", String(active));
    }
    loadMetaBlades(true);
  });
}

syncTabFromHash();
initialize();
