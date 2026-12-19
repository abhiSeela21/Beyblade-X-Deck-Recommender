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
const comboState = {
  roleTab: "blade",
  dataset: "eligible",
  window: "1m",
  sort: "observations",
  partId: null,
  partName: "",
  role: "blade",
  ratchetId: "",
  bitId: "",
  limit: 10,
  offset: 0,
  pickerSeq: 0,
  combosSeq: 0,
  pickerParts: [],
  pickerLoadedKey: null,
  secondaryLoadedDataset: null,
  secondarySeq: 0,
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

    const actions = element("div", "meta-drawer-actions");
    const openFinder = element("a", "meta-combo-link", `Open ${blade.name} in Combo Finder →`);
    openFinder.href = "#combos";
    openFinder.addEventListener("click", (event) => {
      event.preventDefault();
      openComboFinderForPart({
        partId: blade.part_id,
        name: blade.name,
        role: "blade",
        dataset: metaState.dataset,
        window: metaState.window,
      });
    });
    actions.append(openFinder);
    drawer.append(actions);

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

function resetComboSummary(label = "—") {
  $("combo-dataset-badge").textContent = comboState.dataset === "broader" ? "BROADER X REPORTS" : "ELIGIBLE 3ON3";
  $("combo-selected-label").textContent = comboState.partId
    ? `${ROLE_LABELS[comboState.role] || comboState.role}: ${comboState.partName || "Selected part"}`
    : "Choose a part";
  $("combo-date-bounds").textContent = label;
  $("combo-denominator").textContent = label;
  $("combo-events-count").textContent = label;
  $("combo-denominator-note").textContent = "";
  $("combo-coverage-label").textContent = "";
}

function renderComboPicker() {
  if (comboState.pickerLoadedKey !== `${comboState.roleTab}|${comboState.dataset}`) return;
  const list = $("combo-picker-list");
  list.replaceChildren();
  const query = normalize($("combo-part-search").value);
  const matches = comboState.pickerParts.filter((part) => {
    if (!query) return true;
    if (normalize(part.name).includes(query)) return true;
    return (part.aliases || []).some((alias) => normalize(alias).includes(query));
  });
  if (!matches.length) {
    list.append(element("p", "small-note", "No matching parts for this search."));
    return;
  }
  for (const part of matches) {
    const selected = comboState.partId === part.part_id && comboState.role === part.role;
    const btn = element("button", `combo-picker-item${selected ? " is-selected" : ""}`);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(selected));
    btn.append(renderPartSprite(part.role, part.name, 34));
    const meta = element("span", "combo-picker-meta");
    meta.append(element("strong", "", part.name));
    const detailParts = [];
    if (comboState.roleTab === "cx") detailParts.push(ROLE_LABELS[part.role] || part.role);
    detailParts.push(`${part.observation_count} obs · ${part.distinct_events} ev`);
    if (part.aliases && part.aliases.length) detailParts.push(part.aliases[0]);
    meta.append(element("small", "", detailParts.join(" · ")));
    btn.append(meta);
    btn.addEventListener("click", () => {
      comboState.partId = part.part_id;
      comboState.partName = part.name;
      comboState.role = part.role;
      comboState.offset = 0;
      renderComboPicker();
      loadCombos();
    });
    list.append(btn);
  }
}

function fillSecondarySelect(selectEl, items, anyLabel, currentValue) {
  selectEl.replaceChildren();
  const anyOpt = element("option", "", anyLabel);
  anyOpt.value = "";
  selectEl.append(anyOpt);
  for (const part of items) {
    const opt = element("option", "", `${part.name} (${part.observation_count} obs)`);
    opt.value = String(part.part_id);
    selectEl.append(opt);
  }
  selectEl.value = items.some((p) => String(p.part_id) === String(currentValue)) ? String(currentValue) : "";
}

async function loadComboSecondaryFilters(force = false) {
  if (!force && comboState.secondaryLoadedDataset === comboState.dataset) return;
  const dataset = comboState.dataset;
  const seq = ++comboState.secondarySeq;
  comboState.secondaryLoadedDataset = null;
  $("combo-filter-ratchet").disabled = true;
  $("combo-filter-bit").disabled = true;
  $("combo-filter-status").replaceChildren(element("p", "small-note", "Loading secondary filters…"));
  try {
    const [ratchetsData, bitsData] = await Promise.all([
      api(`/api/meta/parts?role=ratchet&dataset=${encodeURIComponent(dataset)}`),
      api(`/api/meta/parts?role=bit&dataset=${encodeURIComponent(dataset)}`),
    ]);
    if (seq !== comboState.secondarySeq) return;
    comboState.secondaryLoadedDataset = dataset;
    fillSecondarySelect($("combo-filter-ratchet"), ratchetsData.parts || [], "Any ratchet", comboState.ratchetId);
    fillSecondarySelect($("combo-filter-bit"), bitsData.parts || [], "Any bit", comboState.bitId);
    comboState.ratchetId = $("combo-filter-ratchet").value;
    comboState.bitId = $("combo-filter-bit").value;
    $("combo-filter-ratchet").disabled = false;
    $("combo-filter-bit").disabled = false;
    $("combo-filter-status").replaceChildren();
  } catch (error) {
    if (seq !== comboState.secondarySeq) return;
    const box = element("div", "notice error");
    box.append(element("p", "", `Secondary filters unavailable. Existing selections still apply. ${error.message}`));
    const retry = element("button", "button secondary", "Retry filters");
    retry.type = "button";
    retry.addEventListener("click", () => loadComboSecondaryFilters(true));
    box.append(retry);
    $("combo-filter-status").replaceChildren(box);
  }
}

async function loadComboPicker(force = false) {
  const key = `${comboState.roleTab}|${comboState.dataset}`;
  if (!force && comboState.pickerLoadedKey === key) return;
  const seq = ++comboState.pickerSeq;
  comboState.pickerLoadedKey = null;
  comboState.pickerParts = [];
  $("combo-picker-note").textContent = "Loading all-imported complete-build counts…";
  const list = $("combo-picker-list");
  list.setAttribute("aria-busy", "true");
  list.replaceChildren(element("p", "loading", "Loading parts…"));
  try {
    const roles = comboState.roleTab === "cx" ? ["lockChip", "overBlade", "assistBlade"] : [comboState.roleTab];
    const responses = await Promise.all(
      roles.map((r) => api(`/api/meta/parts?role=${encodeURIComponent(r)}&dataset=${encodeURIComponent(comboState.dataset)}`)),
    );
    if (seq !== comboState.pickerSeq) return;
    comboState.pickerLoadedKey = key;
    const merged = responses.flatMap((resp) => resp.parts || []);
    merged.sort((a, b) => (b.observation_count - a.observation_count)
      || (b.distinct_events - a.distinct_events)
      || a.name.localeCompare(b.name)
      || (a.part_id - b.part_id));
    comboState.pickerParts = merged;
    const firstResp = responses[0];
    $("combo-picker-note").textContent = firstResp && firstResp.window_start && firstResp.window_end
      ? `All-imported complete-build counts (${firstResp.window_start} – ${firstResp.window_end})`
      : "All-imported complete-build counts";
    renderComboPicker();
  } catch (error) {
    if (seq !== comboState.pickerSeq) return;
    const errBox = element("div", "notice error");
    errBox.append(element("p", "", error.message));
    const retry = element("button", "button secondary", "Retry parts");
    $("combo-picker-note").textContent = "All-imported counts unavailable";
    retry.type = "button";
    retry.addEventListener("click", () => loadComboPicker(true));
    errBox.append(retry);
    list.replaceChildren(errBox);
  } finally {
    if (seq === comboState.pickerSeq) list.setAttribute("aria-busy", "false");
  }
}

function renderCombos(data) {
  const list = $("combo-list");
  const status = $("combo-status");
  const pagination = $("combo-pagination");
  list.replaceChildren();
  status.replaceChildren();

  $("combo-dataset-badge").textContent = data.dataset === "broader" ? "BROADER X REPORTS" : "ELIGIBLE 3ON3";
  $("combo-selected-label").textContent = data.part
    ? `${ROLE_LABELS[data.part.role] || data.part.role}: ${data.part.name}`
    : "Choose a part";
  $("combo-date-bounds").textContent = data.window_start && data.window_end
    ? `${data.window_start} – ${data.window_end} (anchor ${data.anchor_date})`
    : "No qualifying dates";
  $("combo-denominator").textContent = String(data.denominator_observations ?? 0);
  $("combo-events-count").textContent = String(data.distinct_events ?? 0);
  $("combo-denominator-note").textContent = `${data.dataset_label}. ${data.denominator_definition} Dataset complete: ${data.complete_observations} · excluded incomplete: ${data.excluded_incomplete_observations}.`;
  $("combo-coverage-label").textContent = `Coverage: ${formatCoverageSummary(data.coverage)}`;

  if (!data.combos || !data.combos.length) {
    pagination.hidden = true;
    const empty = element("div", "meta-empty-card");
    empty.append(
      element("h3", "", "No complete matching builds in this window."),
      element("p", "small-note", "Try clearing secondary filters, expanding the date window (e.g. All imported), or switching to Broader imported X reports."),
    );
    list.append(empty);
    return;
  }

  for (const combo of data.combos) {
    const card = element("article", "combo-result-card");
    const head = element("div", "combo-result-head");
    const titleWrap = element("div", "combo-result-title");
    titleWrap.append(
      element("span", "meta-rank", `#${combo.rank}`),
      element("h3", "", combo.label),
    );
    if (combo.assembly_status && combo.assembly_status !== "conventional") {
      titleWrap.append(
        element("span", "meta-combo-badge", combo.assembly_status.replace("_", " ").toUpperCase()),
      );
    }
    const placementText = combo.placement_known_observations > 0
      ? `${combo.first_place_observations} 1st-place (${combo.placement_known_observations} placed)`
      : "Placement unrecorded";
    const statsText = `${combo.observation_count} obs (${combo.share_pct}%) · ${combo.distinct_events} events · ${placementText}`;
    const summary = element("div", "meta-combo-summary");
    const track = element("div", "meta-bar-track");
    const fill = element("div", "meta-bar-fill");
    fill.style.width = `${Math.max(0, Math.min(100, combo.share_pct))}%`;
    track.setAttribute("aria-hidden", "true");
    track.append(fill);
    summary.append(track, element("div", "meta-combo-stats", statsText));
    head.append(titleWrap, summary);
    card.append(head);

    const partsWrap = element("div", "meta-combo-parts");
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
    card.append(partsWrap);
    if (combo.events && combo.events.length) {
      card.append(evidenceDetails(combo.events, "Reported event evidence"));
    }
    list.append(card);
  }

  const total = data.total_combos || 0;
  const start = total ? data.offset + 1 : 0;
  const end = Math.min(total, data.offset + data.combos.length);
  $("combo-page-info").textContent = `Showing ${start}–${end} of ${total} matching builds`;
  $("combo-prev").disabled = data.offset <= 0;
  $("combo-next").disabled = !data.has_more;
  pagination.hidden = total <= data.limit && data.offset === 0;
}

async function loadCombos() {
  const seq = ++comboState.combosSeq;
  if (!comboState.partId) {
    $("combo-list").replaceChildren();
    $("combo-list").setAttribute("aria-busy", "false");
    $("combo-pagination").hidden = true;
    $("combo-selected-label").textContent = "Choose a part";
    resetComboSummary("—");
    $("combo-status").replaceChildren(
      element("p", "notice", "Select a physical part above to explore matching complete reported builds."),
    );
    return;
  }
  const list = $("combo-list");
  const status = $("combo-status");
  list.replaceChildren();
  $("combo-pagination").hidden = true;
  resetComboSummary("Loading…");
  list.setAttribute("aria-busy", "true");
  status.replaceChildren(element("p", "notice", "Loading matching reported builds…"));
  try {
    const params = new URLSearchParams({
      part_id: String(comboState.partId),
      role: comboState.role,
      window: comboState.window,
      dataset: comboState.dataset,
      sort: comboState.sort,
      limit: String(comboState.limit),
      offset: String(comboState.offset),
    });
    if (comboState.ratchetId) params.set("ratchet_id", comboState.ratchetId);
    if (comboState.bitId) params.set("bit_id", comboState.bitId);
    const data = await api(`/api/meta/combos?${params.toString()}`);
    if (seq !== comboState.combosSeq) return;
    renderCombos(data);
  } catch (error) {
    if (seq !== comboState.combosSeq) return;
    list.replaceChildren();
    resetComboSummary("Unavailable");
    const errBox = element("div", "notice error");
    errBox.append(element("p", "", error.message));
    const retry = element("button", "button secondary", "Retry Combo Finder");
    retry.type = "button";
    retry.addEventListener("click", loadCombos);
    errBox.append(retry);
    status.replaceChildren(errBox);
  } finally {
    if (seq === comboState.combosSeq) list.setAttribute("aria-busy", "false");
  }
}

function openComboFinderForPart({ partId, name, role = "blade", dataset, window: win }) {
  if (dataset) comboState.dataset = dataset;
  if (win) comboState.window = win;
  comboState.roleTab = CX_ROLES.has(role) ? "cx" : role;
  comboState.role = role;
  comboState.partId = partId;
  comboState.partName = name || "Selected part";
  comboState.ratchetId = "";
  comboState.bitId = "";
  $("combo-filter-ratchet").value = "";
  $("combo-filter-bit").value = "";
  $("combo-part-search").value = "";
  comboState.offset = 0;
  $("combo-dataset").value = comboState.dataset;
  $("combo-window").value = comboState.window;
  for (const p of document.querySelectorAll(".combo-role-pills .pill-button")) {
    const active = p.dataset.roleTab === comboState.roleTab;
    p.classList.toggle("is-active", active);
    p.setAttribute("aria-pressed", String(active));
  }
  setActiveTab("combos");
}

function setActiveTab(tab, { updateHash = true } = {}) {
  const next = tab === "meta" ? "meta" : (tab === "combos" ? "combos" : "builder");
  activeTab = next;
  $("builder-view").hidden = next !== "builder";
  $("meta-view").hidden = next !== "meta";
  $("combos-view").hidden = next !== "combos";
  for (const [id, name] of [["nav-builder", "builder"], ["nav-meta", "meta"], ["nav-combos", "combos"]]) {
    const link = $(id);
    const active = next === name;
    link.classList.toggle("is-active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (updateHash) {
    const targetHash = next === "meta" ? "#meta" : (next === "combos" ? "#combos" : "#builder");
    if (location.hash !== targetHash) history.pushState(null, "", targetHash);
  }
  if (next === "meta") loadMetaBlades();
  if (next === "combos") {
    loadComboSecondaryFilters();
    loadComboPicker();
    loadCombos();
  }
}

function syncTabFromHash() {
  if (location.hash === "#meta") setActiveTab("meta", { updateHash: false });
  else if (location.hash === "#combos") setActiveTab("combos", { updateHash: false });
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
$("nav-combos").addEventListener("click", (event) => {
  event.preventDefault();
  setActiveTab("combos");
});
document.querySelector(".skip-link").addEventListener("click", () => {
  if (activeTab !== "builder") setActiveTab("builder", { updateHash: false });
});
window.addEventListener("hashchange", syncTabFromHash);

$("combo-part-search").addEventListener("input", renderComboPicker);
$("combo-dataset").addEventListener("change", (event) => {
  comboState.dataset = event.target.value;
  comboState.offset = 0;
  comboState.pickerLoadedKey = null;
  comboState.secondaryLoadedDataset = null;
  loadComboSecondaryFilters(true);
  loadComboPicker(true);
  loadCombos();
});
$("combo-window").addEventListener("change", (event) => {
  comboState.window = event.target.value;
  comboState.offset = 0;
  loadCombos();
});
$("combo-filter-ratchet").addEventListener("change", (event) => {
  comboState.ratchetId = event.target.value;
  comboState.offset = 0;
  loadCombos();
});
$("combo-filter-bit").addEventListener("change", (event) => {
  comboState.bitId = event.target.value;
  comboState.offset = 0;
  loadCombos();
});
for (const pill of document.querySelectorAll(".combo-role-pills .pill-button")) {
  pill.addEventListener("click", () => {
    const nextRole = pill.dataset.roleTab;
    if (!nextRole || comboState.roleTab === nextRole) return;
    comboState.roleTab = nextRole;
    comboState.partId = null;
    comboState.partName = "";
    comboState.role = nextRole === "cx" ? "lockChip" : nextRole;
    comboState.offset = 0;
    comboState.pickerLoadedKey = null;
    for (const p of document.querySelectorAll(".combo-role-pills .pill-button")) {
      const active = p === pill;
      p.classList.toggle("is-active", active);
      p.setAttribute("aria-pressed", String(active));
    }
    loadComboPicker(true);
    loadCombos();
  });
}
for (const pill of document.querySelectorAll(".combo-sort-pills .pill-button")) {
  pill.addEventListener("click", () => {
    const nextSort = pill.dataset.comboSort;
    if (!nextSort || comboState.sort === nextSort) return;
    comboState.sort = nextSort;
    comboState.offset = 0;
    for (const p of document.querySelectorAll(".combo-sort-pills .pill-button")) {
      const active = p === pill;
      p.classList.toggle("is-active", active);
      p.setAttribute("aria-pressed", String(active));
    }
    loadCombos();
  });
}
$("combo-prev").addEventListener("click", () => {
  comboState.offset = Math.max(0, comboState.offset - comboState.limit);
  loadCombos();
});
$("combo-next").addEventListener("click", () => {
  comboState.offset += comboState.limit;
  loadCombos();
});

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
