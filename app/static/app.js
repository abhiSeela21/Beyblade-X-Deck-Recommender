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

function updateCount() {
  const count = [...quantities.values()].reduce((sum, amount) => sum + amount, 0);
  $("inventory-count").textContent = `${count} ${count === 1 ? "part" : "parts"}`;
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
      const name = element("div", "part-name", part.name);
      const configurationLabel = { simple: "Simple ratchet", simple_only: "Requires Simple ratchet" }[part.configuration] || part.configuration;
      if (part.configuration !== "conventional") name.append(element("small", "", `${configurationLabel}${part.assembly_supported ? "" : " · unsupported"}`));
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
      row.append(name, stepper);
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
    lineup.combos.forEach((combo, comboIndex) => {
      const row = element("div", "combo-row");
      const title = element("div", "combo-title");
      title.append(element("span", "combo-index", String(comboIndex + 1).padStart(2, "0")), element("h4", "", combo.label));
      row.append(title);
      if (combo.components) {
        const roles = { blade: "Blade", ratchet: "Ratchet", bit: "Bit", lockChip: "Lock chip", overBlade: "Over blade", assistBlade: "Assist blade" };
        row.append(element("p", "small-note", combo.components.map((part) => `${roles[part.role]}: ${part.name}`).join(" · ")));
      }
      row.append(element("span", `evidence-tag${combo.event_support ? " reported" : ""}`, combo.event_support
        ? `${combo.event_support} / ${data.evidence.eligible_events} eligible events`
        : "NO REPORTS IN ELIGIBLE IMPORTED DATA"));
      if (!combo.event_support) row.append(element("p", "", "Generated from your parts. Performance has not been established by this dataset."));
      if (combo.events.length) row.append(evidenceDetails(combo.events, "Eligible event evidence"));
      if (combo.broader_events.length) row.append(evidenceDetails(combo.broader_events, "Broader X evidence · excluded from score"));
      card.append(row);
    });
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
$("preview-consent").addEventListener("change", () => {
  if (!working && ready) resetBuildButton();
  invalidateResults("Rule profile changed. Run the builder again to update these results.");
});
$("retry-connection").addEventListener("click", initialize);
initialize();
