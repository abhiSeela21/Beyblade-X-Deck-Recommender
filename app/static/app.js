"use strict";

const rules = JSON.parse(document.getElementById("rules-config").textContent);
const draftRules = JSON.parse(document.getElementById("draft-rules-config").textContent);
const hosted = document.body.hasAttribute("data-hosted");
const storageKey = hosted ? "deck-scout-guest-inventory-v1" : "deck-scout-inventory-v1";
const guestPrefix = hosted ? "/api/guest" : "";
const lanSync = document.body.hasAttribute("data-lan-sync");
let parts = [];
let quantities = new Map();
let unresolvedRows = [];
let pendingBackup = null;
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
let inspectedBuild = null;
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
const bladeDetailsState = {
  partId: null,
  window: "1m",
  dataset: "eligible",
  sort: "share",
  interval: "auto",
  requestSeq: 0,
  pendingKey: null,
  loadedKey: null,
  lastData: null,
};
const comboState = {
  roleTab: "blade",
  dataset: "eligible",
  window: "1m",
  sort: "observations",
  partId: null,
  partName: "",
  search: "",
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

function checkRetry(response) {
  if (response.status !== 429) return;
  const seconds = Number(response.headers.get("Retry-After"));
  const message = Number.isSafeInteger(seconds) && seconds > 0
    ? `Too many requests. Try again in ${seconds} ${seconds === 1 ? "second" : "seconds"}.`
    : "Too many requests. Try again shortly.";
  const error = new Error(message);
  error.status = 429;
  throw error;
}

async function api(url, options = {}) {
  let response;
  try { response = await fetch(url, hosted ? { ...options, credentials: "omit" } : options); }
  catch { throw new Error("Could not reach Deck Scout. Check your connection, then try again."); }
  checkRetry(response);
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
  for (const id of ["import-csv", "clear-inventory"]) $(id).disabled = value;
  if (!hosted) $("load-sample").disabled = value;
  $("import-backup").disabled = value || !ready;
  updateBuildAvailability();
}

function updateBuildAvailability() {
  $("build-button").disabled = inventoryLoading || working || !ready
    || (lanSync && !accountSession)
    || Boolean(accountSession && (!accountInventory || accountBusy || pendingEdit));
}

function savedRows() {
  return JSON.parse(localStorage.getItem(storageKey) || "[]");
}

function writeInventory(amounts, unresolved) {
  const rows = parts.filter((part) => amounts.has(part.id)).map((part) => ({
    kind: part.kind, name: part.name, quantity: amounts.get(part.id),
  }));
  localStorage.setItem(storageKey, JSON.stringify(rows.concat(unresolved)));
}

function saveInventory() {
  try { writeInventory(quantities, unresolvedRows); }
  catch { toast("Browser storage is unavailable. Keep this tab open to retain your quantities."); }
}

function readInventoryRows(rows) {
  if (!Array.isArray(rows)) throw new Error("The backup must contain inventory rows.");
  const amounts = new Map();
  const unresolved = [];
  const candidates = new Map();
  for (const part of parts) {
    const key = identity(part);
    if (!candidates.has(key)) candidates.set(key, []);
    candidates.get(key).push(part);
  }
  const matched = new Map();
  for (const row of rows) {
    if (!row || typeof row.kind !== "string" || !row.kind.trim() ||
        typeof row.name !== "string" || !row.name.trim() ||
        !Number.isInteger(row.quantity) || row.quantity < 0 || row.quantity > 99) {
      throw new Error("Each inventory row needs a kind, a name and a whole quantity from 0 to 99.");
    }
    const possible = candidates.get(identity(row)) || [];
    const exact = possible.filter((part) => part.name === row.name);
    const matches = exact.length ? exact : normalize(row.name) ? possible : [];
    if (row.unresolved || matches.length !== 1) {
      unresolved.push(row);
      continue;
    }
    const id = matches[0].id;
    if (!matched.has(id)) matched.set(id, []);
    matched.get(id).push(row);
  }
  for (const [id, entries] of matched) {
    if (entries.length === 1) amounts.set(id, entries[0].quantity);
    else for (const entry of entries) unresolved.push(entry);
  }
  return { amounts, unresolved: unresolved.map(({ kind, name, quantity }) => ({ kind, name, quantity, unresolved: true })) };
}

function renderUnresolvedRows(list, rows) {
  list.replaceChildren();
  for (const row of rows) list.append(element("li", "", `${row.name} · ${row.kind} × ${row.quantity}`));
}

function showInventoryRows(inventory) {
  quantities = inventory.amounts;
  unresolvedRows = inventory.unresolved;
  $("unresolved-inventory").hidden = !unresolvedRows.length;
  $("unresolved-count").textContent = `Unresolved rows (${unresolvedRows.length})`;
  renderUnresolvedRows($("unresolved-list"), unresolvedRows);
}

function restoreInventory() {
  try { showInventoryRows(readInventoryRows(savedRows())); }
  catch { toast("The saved inventory could not be read. Import a CSV or enter your parts."); }
}

function downloadBackup(backup, filename) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

$("export-backup").addEventListener("click", () => {
  try {
    const backup = { format: "deck-scout-guest-inventory", version: 1, rows: savedRows() };
    downloadBackup(backup, "deck-scout-inventory.json");
  } catch { inventoryFeedback("Could not read the saved inventory for export.", true); }
});

function reviewInventory(rows, source, version) {
  const account = source === "account";
  const inventory = account ? {
    amounts: new Map(rows.filter((row) => row.part_id !== null).map((row) => [row.part_id, row.quantity])),
    unresolved: rows.filter((row) => row.part_id === null),
  } : readInventoryRows(rows);
  const owned = [...inventory.amounts.values()].filter((quantity) => quantity > 0);
  const copies = rows.reduce((total, row) => total + row.quantity, 0);
  $("backup-heading").textContent = account ? "Review account import"
    : source === "csv" ? "Review CSV import" : "Review inventory backup";
  $("backup-target").textContent = account
    ? "Replace your entire account inventory? Omitted parts will be removed. Unresolved rows stay excluded from lineups."
    : "Replace the guest inventory saved in this browser?";
  $("apply-backup").textContent = account ? "Confirm account import" : "Replace inventory";
  $("backup-summary").textContent = `${copies} total copies · ${owned.length} matched owned parts · ${inventory.unresolved.length} unresolved rows`;
  if (hosted) {
    $("matched-inventory").hidden = !inventory.amounts.size;
    $("matched-inventory").open = account;
    const matched = parts.filter((part) => inventory.amounts.has(part.id))
      .map((part) => ({ ...part, quantity: inventory.amounts.get(part.id) }));
    renderUnresolvedRows($("matched-list"), matched);
  }
  $("backup-unresolved").hidden = !inventory.unresolved.length;
  $("backup-unresolved").open = account;
  renderUnresolvedRows($("backup-unresolved-list"), inventory.unresolved);
  pendingBackup = account ? { source, rows, version } : { ...inventory, source };
  $("backup-review").showModal();
}

$("import-backup").addEventListener("click", () => $("backup-file").click());
$("backup-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file || !ready || inventoryLoading) return;
  setInventoryLoading(true);
  try {
    const backup = JSON.parse(await file.text());
    if (backup?.format !== "deck-scout-guest-inventory" || backup.version !== 1) {
      throw new Error("Choose a Deck Scout version 1 inventory backup.");
    }
    reviewInventory(backup.rows, "backup");
  } catch (error) { inventoryFeedback(error.message, true); }
  finally {
    event.target.value = "";
    setInventoryLoading(false);
  }
});
$("cancel-backup").addEventListener("click", () => $("backup-review").close());
$("backup-review").addEventListener("close", () => {
  pendingBackup = null;
  if (hosted) {
    $("backup-status").textContent = "";
    $("matched-list").replaceChildren();
    $("backup-unresolved-list").replaceChildren();
    $("backup-summary").textContent = "";
  }
});
$("apply-backup").addEventListener("click", () => {
  if (!pendingBackup) return;
  if (pendingBackup.source === "account") {
    const { rows, version } = pendingBackup;
    accountAction(async () => {
      $("apply-backup").disabled = true;
      try {
        await replaceAccountInventory(rows, version);
      } catch (error) {
        if (error.status === 429 && $("backup-review").open) {
          $("backup-status").textContent = error.message;
          return;
        }
        $("backup-review").close();
        throw error;
      } finally {
        $("apply-backup").disabled = false;
      }
      $("backup-review").close();
      $("owned-only").checked = [...quantities.values()].some((quantity) => quantity > 0);
      $("part-search").value = "";
      renderCatalog();
      syncStatus("Account inventory imported.");
    });
    return;
  }
  try { writeInventory(pendingBackup.amounts, pendingBackup.unresolved); }
  catch {
    $("backup-review").close();
    inventoryFeedback("Could not save this backup in browser storage. Your previous inventory is still active.", true);
    return;
  }
  showInventoryRows(pendingBackup);
  const fromCsv = pendingBackup.source === "csv";
  if (fromCsv) {
    $("owned-only").checked = [...quantities.values()].some((quantity) => quantity > 0);
    $("part-search").value = "";
  }
  $("backup-review").close();
  renderCatalog();
  invalidateResults();
  inventoryFeedback(fromCsv ? "Inventory imported on this device." : "Guest inventory restored from backup.");
});

let accountSession = null;
let accountInventory = null;
let accountDraft = null;
let accountBusy = false;
let pendingEdit = null;

function syncStatus(message) {
  if (hosted) {
    for (const id of ["account-copy", "account-export", "account-import", "account-data-export", "account-delete"]) {
      $(id).disabled = !accountInventory || Boolean(pendingEdit);
    }
  }
  $("account-sync-status").textContent = message;
  $("account-retry").hidden = !pendingEdit || $("account-conflict").open;
  updateBuildAvailability();
}

async function accountRequest(path, method = "GET", body) {
  const headers = { "X-Deck-Scout": "account" };
  if (accountSession) headers["X-CSRF-Token"] = accountSession.csrf_token;
  if (hosted && accountSession) headers["X-Account-ID"] = accountSession.username;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const result = await fetch(path ? `/api/account/${path}` : "/api/account", {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (result.status === 204) return null;
  checkRetry(result);
  const data = await result.json();
  if (!result.ok) {
    if (result.status === 401 && path !== "login" && (accountSession || !hosted)) showAccount(null);
    if (hosted && result.status === 409 && !data.inventory && path === "inventory" && method === "GET") {
      showAccount(null);
    }
    const error = new Error(typeof data.detail === "string" ? data.detail : "Check the account input and try again.");
    error.status = result.status;
    error.data = data;
    throw error;
  }
  return data;
}

function showAccount(login) {
  const wasSignedIn = Boolean(accountSession);
  accountSession = login?.username ? login : null;
  accountInventory = null;
  accountDraft = null;
  pendingEdit = null;
  $(hosted ? "google-login" : "account-login").hidden = Boolean(accountSession);
  $("account-inventory").hidden = !accountSession;
  $("account-name").textContent = !accountSession ? "" : hosted
    ? `Google account · ${accountSession.username.slice(0, 8)}`
    : `Signed in as ${accountSession.username}`;
  if (hosted) {
    $("account-conflict").close();
    $("account-conflict-summary").textContent = "";
    closeComparison();
    $("backup-review").close();
    pendingBackup = null;
    $("inventory-feedback").hidden = true;
    $("result-message").replaceChildren();
    $("results").replaceChildren();
    $("matched-list").replaceChildren();
    $("backup-unresolved-list").replaceChildren();
    $("backup-summary").textContent = "";
    $("account-row-details").open = false;
    $("account-data").open = false;
    $("sign-in-review").close();
    $("approval-code").value = "";
    $("delete-review").close();
    $("delete-status").textContent = "";
    $("unresolved-inventory").open = false;
    $("inventory-feedback").textContent = "";
    $("account-feedback").textContent = "";
    $("account-sync-status").textContent = "";
    $("owned-only").checked = false;
    $("import-csv").hidden = Boolean(accountSession);
    document.querySelector(".workspace-label").lastChild.textContent =
      accountSession ? " Account workspace" : " Guest workspace";
  }
  $("account-sync").hidden = !accountSession;
  for (const id of ["load-sample", "export-backup", "import-backup"]) {
    if ($(id)) $(id).hidden = Boolean(accountSession) || lanSync;
  }
  $("clear-inventory").hidden = lanSync && !accountSession;
  if (!hosted) $("import-csv").hidden = lanSync && !accountSession;
  $("guest-inventory-note").hidden = lanSync || Boolean(accountSession);
  if (wasSignedIn || accountSession) {
    if (accountSession) showInventoryRows({ amounts: new Map(), unresolved: [] });
    else if (lanSync) showInventoryRows({ amounts: new Map(), unresolved: [] });
    else {
      showInventoryRows({ amounts: new Map(), unresolved: [] });
      restoreInventory();
    }
    renderCatalog();
    invalidateResults();
  }
  renderAccountInventory();
  syncStatus(accountSession ? "Loading account inventory…" : "");
}

function renderAccountInventory() {
  const rows = (accountDraft?.rows || accountInventory?.rows || [])
    .filter((row) => row.quantity > 0 || row.part_id === null);
  const total = rows.reduce((sum, row) => sum + row.quantity, 0);
  const unresolved = rows.filter((row) => row.part_id === null).length;
  const label = accountDraft?.label || "Saved account inventory";
  $("account-summary").textContent = accountInventory
    ? `${label} · ${total} copies · ${unresolved} unresolved rows` : "";
  const list = $("account-rows");
  list.replaceChildren();
  $("account-row-details").hidden = !rows.length;
  if (!hosted) $("account-copy").disabled = !accountInventory || Boolean(pendingEdit);
  if (accountDraft) $("account-row-details").open = true;
  for (const row of rows) {
    list.append(element("li", "", `${row.name} · ${row.kind} × ${row.quantity}${row.part_id === null ? " (unresolved)" : ""}`));
  }
  if (hosted) return;
  $("account-save").disabled = !accountDraft;
  $("account-save").textContent = accountInventory?.version
    ? "Replace saved account inventory" : "Save inventory to account";
}

async function loadAccountInventory() {
  const loaded = await accountRequest("inventory");
  applyAccountInventory(loaded);
  syncStatus("Account inventory is up to date.");
}

function applyAccountInventory(loaded, keepDraft = false) {
  if (loaded.username !== accountSession?.username) {
    showAccount(null);
    throw new Error("The browser account changed. Reload the page to continue.");
  }
  const firstLoad = !accountInventory;
  const changed = firstLoad || accountInventory.version !== loaded.version;
  accountInventory = loaded;
  if (!keepDraft) accountDraft = null;
  renderAccountInventory();
  if (!changed) return;
  const known = new Set(parts.map((part) => part.id));
  const amounts = new Map();
  const unresolved = [];
  for (const row of loaded.rows) {
    if (known.has(row.part_id)) amounts.set(row.part_id, row.quantity);
    else if (row.quantity > 0 || row.part_id === null) unresolved.push(row);
  }
  if (firstLoad) $("owned-only").checked = [...amounts.values()].some((quantity) => quantity > 0);
  showInventoryRows({ amounts, unresolved });
  invalidateResults();
  renderCatalog();
}

async function accountAction(action) {
  if (accountBusy) return;
  accountBusy = true;
  const controls = $("account-controls");
  controls.disabled = true;
  $("account-feedback").textContent = "";
  updateBuildAvailability();
  try { await action(); }
  catch (error) { $("account-feedback").textContent = error.message; }
  finally {
    controls.disabled = false;
    accountBusy = false;
    updateBuildAvailability();
  }
}

function bindLocalAccount() {
  $("account-login").addEventListener("submit", (event) => {
    event.preventDefault();
    if (accountBusy) return;
    const password = $("account-password").value;
    $("account-password").value = "";
    accountAction(async () => {
      showAccount(await accountRequest("login", "POST", { username: $("account-username").value, password }));
      await loadAccountInventory();
    });
  });
  $("account-reload").addEventListener("click", () => accountAction(async () => {
    if (pendingEdit) await checkPendingEdit();
    else await loadAccountInventory();
  }));
  $("account-logout").addEventListener("click", () => accountAction(async () => {
    await accountRequest("logout", "POST");
    showAccount(null);
  }));
  $("account-copy").addEventListener("click", () => accountAction(() => {
    if (!ready || inventoryLoading || !accountInventory) throw new Error("Wait for the catalog and account inventory to load.");
    const guest = readInventoryRows(savedRows());
    const matched = parts.filter((part) => guest.amounts.get(part.id) > 0).map((part) => ({
      part_id: part.id, kind: part.kind, name: part.name, quantity: guest.amounts.get(part.id),
    }));
    const unresolved = guest.unresolved.map(({ kind, name, quantity }) => ({ part_id: null, kind, name, quantity }));
    accountDraft = { rows: matched.concat(unresolved), version: accountInventory.version, label: "Guest copy preview" };
    renderAccountInventory();
  }));
  $("account-save").addEventListener("click", () => accountAction(async () => {
    if (!accountDraft || !accountInventory || pendingEdit) return;
    await replaceAccountInventory(accountDraft.rows, accountDraft.version);
    $("account-feedback").textContent = "Inventory saved to your account.";
  }));
}

async function replaceAccountInventory(rows, version) {
  try {
    const saved = await accountRequest("inventory", "PUT", { version, rows });
    applyAccountInventory(hosted ? saved : { ...saved, username: accountSession.username });
    syncStatus("Saved to your account.");
  } catch (error) {
    if (error.status === 409) {
      await loadAccountInventory();
      syncStatus("Another device changed the inventory. Review the current inventory before replacing it.");
    } else if (!error.status || error.status >= 500) {
      if (hosted && accountSession) {
        accountInventory = null;
        renderAccountInventory();
      }
      syncStatus("Replacement unconfirmed. Reload saved inventory before trying again.");
    }
    throw error;
  }
}

function showQuantityConflict(rowVersion, quantity) {
  pendingEdit.rowVersion = rowVersion;
  $("account-conflict-summary").textContent =
    `${pendingEdit.part.name} · saved quantity ${quantity} · your quantity ${pendingEdit.quantity}`;
  $("account-conflict").showModal();
  syncStatus("Choose which quantity to keep.");
}

async function sendPendingEdit() {
  const edit = pendingEdit;
  syncStatus("Saving quantity…");
  try {
    const saved = await accountRequest(`inventory/${edit.part.id}`, "PATCH", {
      row_version: edit.rowVersion, quantity: edit.quantity,
    });
    applyAccountInventory(saved, true);
    pendingEdit = null;
    syncStatus("Saved to your account.");
  } catch (error) {
    if (error.status === 409 && error.data.inventory && pendingEdit) {
      applyAccountInventory(error.data.inventory, true);
      showQuantityConflict(error.data.row_version, error.data.current_quantity);
    } else if (error.status === 429 && pendingEdit) {
      syncStatus(`${edit.part.name} × ${edit.quantity} pending. ${error.message} Then check the pending edit.`);
    } else if ((!error.status || error.status >= 500 || error.status === 409 || error.status === 408) && pendingEdit) {
      syncStatus("Save unconfirmed. Check the pending edit when connected.");
    } else {
      pendingEdit = null;
      syncStatus(error.message);
    }
  }
}

async function checkPendingEdit() {
  if (!pendingEdit) return;
  try {
    applyAccountInventory(await accountRequest("inventory"), true);
    const row = accountInventory.rows.find((entry) => entry.part_id === pendingEdit.part.id);
    if ((row?.quantity || 0) === pendingEdit.quantity) {
      pendingEdit = null;
      syncStatus("Quantity confirmed on your account.");
    } else if ((row?.version || 0) !== pendingEdit.rowVersion) {
      showQuantityConflict(row?.version || 0, row?.quantity || 0);
    } else await sendPendingEdit();
  } catch (error) {
    syncStatus(pendingEdit && error.status !== 429
      ? "Save unconfirmed. Check the pending edit when connected." : error.message);
  }
}

function bindLocalSync() {
  $("account-retry").addEventListener("click", () => accountAction(checkPendingEdit));
  $("account-keep-mine").addEventListener("click", () => {
    $("account-conflict").close();
    accountAction(sendPendingEdit);
  });
  function keepSavedQuantity() {
    pendingEdit = null;
    syncStatus("Kept the saved quantity.");
  }
  $("account-keep-server").addEventListener("click", () => {
    $("account-conflict").close();
    keepSavedQuantity();
  });
  $("account-conflict").addEventListener("cancel", keepSavedQuantity);
}

async function googleSignIn(challenge) {
  const config = JSON.parse($("firebase-config").textContent);
  if (!config) throw new Error("Google sign-in is unavailable.");
  const sdk = "https://www.gstatic.com/firebasejs/13.5.1";
  const [firebase, auth] = await Promise.all([
    import(`${sdk}/firebase-app.js`), import(`${sdk}/firebase-auth.js`),
  ]);
  const app = firebase.initializeApp(config);
  try {
    const session = auth.initializeAuth(app, {
      persistence: auth.inMemoryPersistence,
      popupRedirectResolver: auth.browserPopupRedirectResolver,
    });
    try {
      const provider = new auth.GoogleAuthProvider();
      provider.setCustomParameters({ prompt: "select_account" });
      const result = await auth.signInWithPopup(session, provider);
      const response = await fetch("/api/account/session", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": challenge.csrf_token },
        body: JSON.stringify({ id_token: await result.user.getIdToken() }),
      });
      checkRetry(response);
      if (!response.ok) throw new Error("Sign-in failed.");
      return await response.json();
    } finally {
      await auth.signOut(session);
    }
  } finally {
    await firebase.deleteApp(app);
  }
}

async function restoreHostedSession() {
  let login;
  try { login = await accountRequest("session"); }
  catch (error) {
    if (error.status === 401) return;
    throw error;
  }
  if (login.username === accountSession?.username && login.csrf_token === accountSession.csrf_token) {
    if (pendingEdit || $("account-compare").open) return;
  } else showAccount(login);
  await loadAccountInventory();
}

function closeComparison() {
  $("account-compare").close();
  $("compare-rows").replaceChildren();
  $("compare-rows").onchange = null;
  $("compare-replace").onclick = null;
  $("compare-save").onclick = null;
  $("compare-status").textContent = "";
}

function compareGuest() {
  const guest = readInventoryRows(savedRows());
  const matched = parts.filter((part) => guest.amounts.get(part.id) > 0).map((part) => ({
    part_id: part.id, kind: part.kind, name: part.name, quantity: guest.amounts.get(part.id),
  }));
  const unresolved = guest.unresolved.map(({ kind, name, quantity }) => ({
    part_id: null, kind, name, quantity,
  }));
  const differences = new Map();
  function collect(rows, source) {
    const occurrences = new Map();
    for (const { part_id, kind, name, quantity } of rows) {
      if (part_id !== null && !quantity) continue;
      const key = JSON.stringify([part_id, kind, name]);
      const index = occurrences.get(key) || 0;
      occurrences.set(key, index + 1);
      const id = part_id ?? `${key}:${index}`;
      if (!differences.has(id)) differences.set(id, {});
      differences.get(id)[source] = { part_id, kind, name, quantity };
    }
  }
  collect(accountInventory.rows, "account");
  collect(matched.concat(unresolved), "guest");
  const version = accountInventory.version;
  const list = $("compare-rows");
  list.replaceChildren();
  for (const entry of differences.values()) {
    const row = entry.account || entry.guest;
    if (entry.account?.quantity === entry.guest?.quantity) continue;
    const label = element("label", "", `${row.name} · ${row.kind}${row.part_id === null ? " (unresolved)" : ""}`);
    const choice = document.createElement("select");
    for (const source of ["account", "guest"]) {
      const value = entry[source]?.quantity ?? "Remove";
      choice.add(new Option(`${source === "account" ? "Account" : "Guest"} · ${value}`, source));
    }
    entry.choice = choice;
    label.append(choice);
    list.append(label);
  }
  $("compare-status").textContent = list.childElementCount ? "" : "Both copies match.";
  const save = $("compare-save");
  const update = () => {
    save.disabled = !list.querySelector("select") ||
      ![...list.querySelectorAll("select")].some((choice) => choice.value === "guest");
  };
  list.onchange = update;
  $("compare-replace").onclick = () => {
    for (const choice of list.querySelectorAll("select")) choice.value = "guest";
    update();
  };
  save.onclick = () => accountAction(async () => {
    const rows = [...differences.values()]
      .map((entry) => entry[entry.choice?.value || "account"]).filter(Boolean);
    try {
      await replaceAccountInventory(rows, version);
    } catch (error) {
      if (error.status === 429 && $("account-compare").open) {
        $("compare-status").textContent = error.message;
        return;
      }
      closeComparison();
      throw error;
    }
    closeComparison();
  });
  update();
  $("account-compare").showModal();
}

function bindHostedAccount() {
  const channel = new BroadcastChannel("deck-scout-session");
  const login = $("google-login");
  let logoutPending = false;
  async function logout() {
    try {
      if (!accountSession) accountSession = await accountRequest("session");
      await accountRequest("logout", "POST");
    } catch (error) {
      if (error.status !== 401) {
        logoutPending = true;
        login.textContent = "Retry sign-out";
        throw new Error("Sign-out unconfirmed. Retry before leaving this device.");
      }
    } finally {
      showAccount(null);
      channel.postMessage("changed");
    }
    logoutPending = false;
    login.textContent = "Sign in with Google";
  }
  const signInReview = $("sign-in-review");
  const code = $("approval-code");
  const submit = $("approval-submit");
  const cancelApproval = $("approval-cancel");
  login.onclick = () => {
    if (logoutPending) return accountAction(logout);
    $("approval-status").textContent = "";
    signInReview.showModal();
  };
  cancelApproval.onclick = () => signInReview.close();
  signInReview.onclose = () => { code.value = ""; };
  signInReview.oncancel = (event) => {
    if (accountBusy) event.preventDefault();
  };
  $("sign-in-approval").onsubmit = (event) => {
    event.preventDefault();
    accountAction(async () => {
      submit.disabled = cancelApproval.disabled = true;
      $("approval-status").textContent = "Checking approval…";
      let challenge;
      try {
        challenge = await accountRequest("csrf", "POST", { code: code.value });
      } catch (error) {
        $("approval-status").textContent = error.status ? error.message : "Could not check approval. Try again.";
        return;
      } finally {
        submit.disabled = cancelApproval.disabled = false;
        code.value = "";
      }
      signInReview.close();
      let signedIn;
      try { signedIn = await googleSignIn(challenge); }
      catch (error) {
        if (error.status === 429) throw error;
        throw new Error("Reload to check your session. If sign-in failed, use a new approval code.");
      }
      showAccount(signedIn);
      channel.postMessage("changed");
      await loadAccountInventory();
      if (savedRows().length) compareGuest();
    });
  };
  $("account-logout").onclick = () => accountAction(logout);
  $("account-reload").onclick = () => accountAction(pendingEdit ? checkPendingEdit : restoreHostedSession);
  $("account-copy").onclick = () => accountAction(compareGuest);
  $("account-export").onclick = () => accountAction(async () => {
    const backup = await accountRequest("inventory/export");
    downloadBackup(backup, "deck-scout-account-inventory.json");
  });
  $("account-data-export").onclick = () => accountAction(async () => {
    const data = await accountRequest("export");
    downloadBackup(data, "deck-scout-account-data.json");
  });
  const review = $("delete-review");
  const confirm = $("delete-confirm");
  const cancel = $("delete-cancel");
  $("account-delete").onclick = () => {
    $("delete-status").textContent = "";
    review.showModal();
  };
  cancel.onclick = () => review.close();
  review.oncancel = (event) => {
    if (accountBusy) event.preventDefault();
  };
  confirm.onclick = () => accountAction(async () => {
    cancel.disabled = confirm.disabled = true;
    $("delete-status").textContent = "Deleting account…";
    try {
      await accountRequest("", "DELETE");
      showAccount(null);
      channel.postMessage("changed");
      $("account-feedback").textContent = "Account deleted. All devices signed out.";
    } catch (error) {
      if (error.status === 401) {
        channel.postMessage("changed");
        throw new Error("Session ended. Contact Support to confirm deletion.");
      }
      $("delete-status").textContent = error.status
        ? error.message : "Deletion unconfirmed. Reload to check your session or contact Support.";
    } finally {
      cancel.disabled = confirm.disabled = false;
    }
  });
  $("account-import").onclick = () => $("account-file").click();
  $("account-file").onchange = (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file || !accountInventory || pendingEdit) return;
    accountAction(async () => {
      if (file.size > 4 * 1024 * 1024) throw new Error("Choose a backup of 4 MiB or less.");
      let backup;
      try { backup = JSON.parse(await file.text()); }
      catch { throw new Error("Choose a valid Deck Scout account inventory JSON file."); }
      const preview = await accountRequest("inventory/preview", "POST", backup);
      if (preview.version !== accountInventory.version) {
        await loadAccountInventory();
        throw new Error("Your account changed. Review the updated inventory and import again.");
      }
      reviewInventory(preview.rows, "account", preview.version);
    });
  };
  $("compare-keep").onclick = $("compare-cancel").onclick = closeComparison;
  $("account-compare").oncancel = closeComparison;
  channel.onmessage = () => {
    if (accountBusy) {
      window.location.reload();
      return;
    }
    if (accountSession) showAccount(null);
    if (!logoutPending && ready) accountAction(restoreHostedSession);
  };
  window.addEventListener("pageshow", (event) => {
    if (event.persisted) {
      showAccount(null);
      if (!logoutPending) accountAction(restoreHostedSession);
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && ready && accountSession && !pendingEdit &&
        !$("account-compare").open && !$("backup-review").open) {
      accountAction(restoreHostedSession);
    }
  });
}

function refreshAccountOnReturn() {
  if (!accountSession || !ready || accountDraft || $("account-conflict").open) return;
  accountAction(async () => {
    if (pendingEdit) await checkPendingEdit();
    else {
      try { await loadAccountInventory(); }
      catch (error) { syncStatus(error.message); }
    }
  });
}
if (hosted) {
  bindHostedAccount();
  bindLocalSync();
} else {
  bindLocalAccount();
  bindLocalSync();
  window.addEventListener("focus", refreshAccountOnReturn);
  window.addEventListener("online", refreshAccountOnReturn);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) refreshAccountOnReturn();
  });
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

function componentRoleLabel(component) {
  const role = ROLE_LABELS[component.role] || component.role;
  const configurations = { simple: "Simple", simple_only: "Simple only", combined: "Combined" };
  const configuration = configurations[component.configuration];
  return configuration ? `${role} · ${configuration}` : role;
}

function openBuildInspection(target) {
  inspectedBuild = target;
  setActiveTab("builder");
  renderCatalog();
  $("inspection-title").focus();
}

function makeInspectButton(target) {
  const inspect = element("button", "button secondary inspect-build-button", "Inspect in Builder");
  inspect.type = "button";
  inspect.setAttribute("aria-label", `Inspect ${target.label} in Builder`);
  inspect.addEventListener("click", () => openBuildInspection(target));
  return inspect;
}

function renderInspectedBuild(catalog) {
  $("inspection-title").textContent = inspectedBuild.label;
  let ownedCount = 0;
  for (const component of inspectedBuild.components) {
    const quantity = quantities.get(component.part_id) || 0;
    if (quantity > 0) ownedCount += 1;
    const row = element("div", `part-row inspection-part${quantity > 0 ? " owned" : ""}`);
    row.dataset.partId = component.part_id;
    row.dataset.role = component.role;
    const main = element("div", "part-row-main");
    const name = element("div", "part-name", component.name);
    name.append(element("small", "", componentRoleLabel(component)));
    main.append(renderPartSprite(component.role, component.name, 40), name);
    const status = parts.length
      ? (quantity > 0 ? `Owned · ${quantity}` : "Missing")
      : (inventoryLoading ? "Loading…" : "Unavailable");
    row.append(main, element("span", "inspection-status", status));
    catalog.append(row);
  }
  $("inspection-summary").textContent = parts.length
    ? `${ownedCount} of ${inspectedBuild.components.length} components owned`
    : (inventoryLoading ? "Loading inventory…" : "Inventory unavailable");
}

function renderCatalog() {
  const catalog = $("catalog");
  catalog.replaceChildren();
  $("inventory-editing").hidden = Boolean(inspectedBuild);
  $("build-inspection").hidden = !inspectedBuild;
  catalog.setAttribute("aria-label", inspectedBuild ? "Inspected build components" : "Part catalog");
  if (inspectedBuild) {
    renderInspectedBuild(catalog);
    updateCount();
    return;
  }
  const groups = [
    ["blade", "Blades"], ["ratchet", "Ratchets"], ["bit", "Bits"],
    ["lockChip", "Lock chips"], ["overBlade", "Over blades"], ["assistBlade", "Assist blades"],
  ];
  if (!parts.length) {
    catalog.append(element("p", "small-note", hosted ? "No catalog parts are available yet." : "Import your CSV to add parts, or seed the sample catalog using the README."));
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
      if (lanSync && !accountSession) {
        minus.disabled = plus.disabled = input.disabled = true;
      }
      const update = (next) => {
        const value = Math.max(0, Math.min(99, Math.floor(Number(next) || 0)));
        if (accountSession) {
          input.value = String(amount);
          if (accountBusy || !accountInventory || pendingEdit) return;
          const current = accountInventory.rows.find((entry) => entry.part_id === part.id);
          if (value === amount) return;
          pendingEdit = { part, quantity: value, rowVersion: current?.version || 0 };
          accountAction(sendPendingEdit);
          return;
        }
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

$("close-inspection").addEventListener("click", () => {
  inspectedBuild = null;
  renderCatalog();
  $("part-search").focus();
});

function invalidateResults(message = "Inventory changed. Run the builder again to update these results.") {
  inventoryRevision += 1;
  if ($("results").dataset.generated === "true") {
    if (hosted) $("results").replaceChildren();
    $("result-message").replaceChildren(element("p", "notice", message));
  }
}

function dateLabel(value) {
  return value ? new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : null;
}

async function refreshCoverage() {
  const data = await api(`${guestPrefix}/evidence`);
  eligibleEvents = data.eligible_events;
  if (!working) resetBuildButton();
  $("eligible-count").textContent = data.eligible_events;
  $("evidence-window").textContent = data.first_event
    ? `${dateLabel(data.first_event)} – ${dateLabel(data.last_event)}` : "No eligible reports imported";
  $("last-sync").textContent = dateLabel(hosted ? data.last_event : data.last_sync) || "Not yet imported";
  const failed = ["failed", "partial"].includes(data.last_attempt_status)
    || data.coverage.pending > 0 || data.coverage.upstream_failure > 0;
  $("coverage-note").textContent = failed
    ? `Partial coverage: ${Object.entries(data.coverage).map(([state, count]) => `${count} ${state.replaceAll("_", " ")}`).join(", ")}.`
    : `${data.broader_events} X events with usable reports; only confirmed 3on3 stages affect ranking.`;
}

function evidenceDetails(events, label) {
  const details = element("details", "report-evidence");
  details.append(element("summary", "", `${label} (${events.length})`));
  for (const event of events) {
    const source = { wbo: "WBO", "ai-athlete-cup": "Ai no Athlete Cup" }[event.source] || event.source;
    const link = element("a", "source-link", [
      event.title, event.event_date || dateLabel(event.date), source,
    ].filter(Boolean).join(" · "));
    link.href = event.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    details.append(link);
    if ((hosted || event.observations?.length) && event.stage_source_url && event.stage_source_url !== event.url) {
      const stageLink = element("a", "report-stage-link", "Stage format source");
      stageLink.href = event.stage_source_url;
      stageLink.target = "_blank";
      stageLink.rel = "noopener noreferrer";
      details.append(stageLink);
    }
    if (event.observations?.length) {
      const rows = element("ul", "report-observations");
      for (const observation of event.observations) {
        const stages = [];
        if (observation.first) {
          stages.push(reportStageLabel(event, "First stage", event.first_battle_type, event.stage_verification?.first_stage_label));
        }
        if (observation.finals) {
          stages.push(reportStageLabel(event, "Finals", event.finals_battle_type, event.stage_verification?.finals_stage_label));
        }
        const placement = observation.placement == null ? "Placement unreported" : `Place ${observation.placement}`;
        rows.append(element("li", "", `Row ${observation.source_row_id} · ${placement} · ${stages.join(" / ") || "Stage usage unreported"}`));
      }
      details.append(rows);
    } else if (event.stage_verification?.verified_on) {
      details.append(element("p", "", `Stage formats reviewed ${event.stage_verification.verified_on}.`));
    }
  }
  return details;
}

function reportStageLabel(event, stage, battleType, sourceLabel) {
  if (!event.stage_source_url || battleType == null) return `${stage} (format unverified)`;
  const format = sourceLabel || (battleType === 1 ? "3on3" : "non-3on3");
  return `${stage} (${format})`;
}

function renderResults(data, request) {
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
  const catalog = new Map(parts.map((part) => [part.id, part]));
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
      const components = combo.components || (hosted ? combo.part_ids.map((id) => {
        const part = catalog.get(id);
        return { role: part.kind, name: part.name };
      }) : []);
      const bladePart = components.find((part) => part.role === "blade");
      const heroRole = bladePart ? bladePart.role : "blade";
      const heroName = bladePart ? bladePart.name : combo.label;
      const hero = element("div", "bey-hero");
      hero.append(renderPartSprite(heroRole, heroName, 64));
      slotRow.append(hero);
      const title = element("div", "combo-title");
      title.append(element("h4", "", combo.label));
      row.append(slotRow, title);
      if (components.length) {
        const compList = element("div", "bey-components");
        for (const part of components) {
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
    if (hosted) {
      const check = element("button", "button secondary", "Check lineup");
      check.type = "button";
      const status = element("p", "small-note");
      status.setAttribute("role", "status");
      check.addEventListener("click", async () => {
        check.disabled = true;
        try {
          const combos = lineup.combos.map((combo) => combo.part_ids);
          const validation = await api("/api/guest/validate", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...request, combos }),
          });
          status.textContent = validation.errors.join(" ") || (validation.legal
            ? "Passed base deck checks." : "Provisional lineup. Check event rules before play.");
        } catch (error) { status.textContent = error.message; }
        finally { check.disabled = false; }
      });
      const controls = element("div", "result-footnote");
      controls.append(check, status);
      card.append(controls);
    }
    card.append(element("div", "result-footnote", `${lineup.event_support} total combo-event supports. Reports do not show that these three combos were used together.`));
    results.append(card);
  });
  const method = element("div", "explanation");
  method.append(element("strong", "", "WHY THESE LINEUPS?"), element("span", "", data.explanation?.text || data.message));
  results.append(method);
  if (!data.evidence.eligible_events) {
    message.prepend(element("p", "notice", "No eligible tournament evidence has been imported. These previews use a stable ordering, not predicted performance."));
  } else if (!data.lineups[0].reported_combos) {
    message.prepend(element("p", "notice", "No eligible reports match your buildable combos. These lineups tie at zero and use a stable ordering."));
  } else {
    message.prepend(element("p", "notice evidence-ready", `Ranked using ${data.evidence.eligible_events} source-verified 3on3 events. Scores measure tournament reporting, not win rates.`));
  }
}

if (!hosted) $("load-sample").addEventListener("click", async () => {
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
  if (accountSession) {
    if (accountBusy || !accountInventory || pendingEdit) return;
    const version = accountInventory.version;
    if (window.confirm("Clear the saved inventory on this account, including unresolved rows?")) {
      accountAction(async () => {
        try { await replaceAccountInventory([], version); }
        catch (error) { inventoryFeedback(error.message, true); }
      });
    }
    return;
  }
  if (hosted) {
    try { localStorage.removeItem(storageKey); }
    catch { inventoryFeedback("Could not clear browser storage. Try again.", true); return; }
  }
  showInventoryRows({ amounts: new Map(), unresolved: [] });
  $("owned-only").checked = false;
  renderCatalog();
  if (!hosted) saveInventory();
  invalidateResults();
  inventoryFeedback(hosted ? "Guest inventory cleared from this device." : "Inventory cleared. Import a CSV, load the sample, or set quantities below.");
});

$("import-csv").addEventListener("click", () => $("csv-file").click());
$("csv-file").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file || inventoryLoading) return;
  if (accountSession) {
    event.target.value = "";
    if (!accountInventory || accountBusy || pendingEdit) return;
    const version = accountInventory.version;
    $("local-account").open = true;
    await accountAction(async () => {
      if (file.size > 100_000) throw new Error("Inventory CSV must be smaller than 100 KB.");
      const preview = await accountRequest("inventory/csv-preview", "POST", { csv_text: await file.text() });
      accountDraft = { rows: preview.rows, version, label: "CSV replacement preview" };
      renderAccountInventory();
    });
    return;
  }
  setInventoryLoading(true);
  try {
    if (file.size > 100_000) throw new Error("Inventory CSV must be smaller than 100 KB.");
    const data = await api(hosted ? "/api/guest/csv-preview" : "/inventory/import", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ csv_text: await file.text() }),
    });
    if (hosted) {
      const catalog = new Map(parts.map((part) => [part.id, part]));
      reviewInventory(data.rows.map((row) => {
        const part = catalog.get(row.part_id);
        return part ? { kind: part.kind, name: part.name, quantity: row.quantity }
          : { ...row, unresolved: true };
      }), "csv");
      return;
    }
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
  if ($("build-button").disabled) return;
  working = true;
  const revision = inventoryRevision;
  $("build-button").disabled = true;
  $("results").setAttribute("aria-busy", "true");
  $("result-message").replaceChildren(element("p", "notice", "Building lineups from your current inventory…"));
  $("build-button").textContent = eligibleEvents ? "Ranking lineups…" : "Building previews…";
  try {
    const preview = $("preview-consent").checked;
    const request = {
      inventory: [...quantities].filter(([, quantity]) => quantity > 0)
        .map(([part_id, quantity]) => ({ part_id, quantity })),
      ruleset: preview ? draftRules.id : rules.id, allow_provisional: preview,
    };
    const data = accountSession && !hosted
      ? await accountRequest("recommendations", "POST", request)
      : await api(`${guestPrefix}/recommendations`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
      });
    eligibleEvents = data.evidence?.eligible_events ?? eligibleEvents;
    if (revision !== inventoryRevision) {
      $("result-message").replaceChildren(element("p", "notice", "Inventory or rule profile changed while building. Run the builder again for current results."));
    } else {
      renderResults(data, request);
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
    updateBuildAvailability();
    resetBuildButton();
  }
});

async function initialize() {
  ready = false;
  setInventoryLoading(true);
  $("retry-connection").disabled = true;
  $("catalog").setAttribute("aria-busy", "true");
  try {
    const data = await api(`${guestPrefix}/parts`);
    parts = data.parts;
    if (accountInventory) {
      const existing = accountInventory;
      accountInventory = null;
      applyAccountInventory(existing, true);
    } else if (!accountSession && !lanSync) restoreInventory();
    if (!inspectedBuild) {
      $("owned-only").checked = [...quantities.values()].some((quantity) => quantity > 0);
    }
    renderCatalog();
    await refreshCoverage();
    ready = true;
    $("connection-status").hidden = true;
    if (hosted && !accountSession) {
      await accountAction(restoreHostedSession);
    } else if (!accountSession) {
      await accountAction(async () => {
        showAccount(await accountRequest("session"));
        if (accountSession) await loadAccountInventory();
      });
    }
  } catch (error) {
    if (!parts.length && !inspectedBuild) {
      $("catalog").replaceChildren(element("p", "notice", "Catalog unavailable. Retry the connection above."));
    }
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
    if (inspectedBuild && !parts.length) renderCatalog();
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
    card.dataset.bladeId = blade.part_id;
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
        if (combo.events?.length) {
          item.append(evidenceDetails(combo.events, "Reported event evidence"));
        }
        comboList.append(item);
      }
      drawer.append(comboList);
    }

    const actions = element("div", "meta-drawer-actions");
    const openDetails = element("a", "meta-details-link", "View Blade details →");
    openDetails.href = bladeDetailsHash({
      partId: blade.part_id,
      dataset: metaState.dataset,
      window: metaState.window,
      sort: metaState.sort,
      interval: "auto",
    });
    openDetails.addEventListener("click", (event) => {
      event.preventDefault();
      openBladeDetails({
        partId: blade.part_id,
        dataset: metaState.dataset,
        window: metaState.window,
        sort: metaState.sort,
        interval: "auto",
      });
    });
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
    actions.append(openDetails, openFinder);
    drawer.append(actions);

    btn.addEventListener("click", () => {
      metaState.expandedBladeId = metaState.expandedBladeId === blade.part_id ? null : blade.part_id;
      saveExplorerLocation("meta");
      syncMetaDrawers();
    });

    card.append(btn, drawer);
    list.append(card);
  }
}

function syncMetaDrawers() {
  for (const card of $("meta-list").querySelectorAll(".meta-card")) {
    const open = Number(card.dataset.bladeId) === metaState.expandedBladeId;
    const button = card.querySelector(".meta-row-btn");
    button.setAttribute("aria-expanded", String(open));
    button.querySelector(".meta-chevron").textContent = open ? "▲" : "▼";
    card.querySelector(".meta-drawer").hidden = !open;
  }
}

async function loadMetaBlades(force = false) {
  const key = `${metaState.dataset}|${metaState.window}|${metaState.sort}`;
  if (!force && metaState.loadedKey === key) {
    syncMetaDrawers();
    return;
  }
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
  const query = normalize(comboState.search);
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
      saveExplorerLocation("combos");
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
  selectSecondaryValue(selectEl, currentValue);
}

function selectSecondaryValue(selectEl, value) {
  selectEl.querySelector("[data-unavailable]")?.remove();
  if (value && !Array.from(selectEl.options).some((option) => option.value === value)) {
    const option = element("option", "", "Unavailable saved part");
    option.value = value;
    option.dataset.unavailable = "";
    selectEl.append(option);
  }
  selectEl.value = value;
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
  if (!force && comboState.pickerLoadedKey === key) {
    renderComboPicker();
    return;
  }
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
  if (data.part) comboState.partName = data.part.name;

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
    card.append(makeInspectButton(combo));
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
    const lastOffset = Math.max(0, Math.ceil(data.total_combos / comboState.limit) - 1)
      * comboState.limit;
    if (activeTab === "combos" && comboState.offset > lastOffset) {
      comboState.offset = lastOffset;
      saveExplorerLocation("combos", { replace: true });
      return loadCombos();
    }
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
  comboState.search = "";
  comboState.offset = 0;
  setActiveTab("combos");
}

const BLADE_SORT_LABELS = {
  share: "share",
  events: "events",
  first_place_count: "1st-place reports",
};

function bladeDatasetBadgeText(dataset) {
  return dataset === "broader" ? "BROADER X REPORTS" : "ELIGIBLE 3ON3";
}

function boolSpecLabel(value) {
  if (value === true) return "Yes";
  if (value === false) return "No";
  return "Unknown";
}

function formatSharePct(value) {
  return value === null || value === undefined ? "—" : `${value}%`;
}

function formatPeriodLabel(point) {
  const base = point.start_date === point.end_date
    ? point.start_date
    : `${point.start_date} – ${point.end_date}`;
  return point.partial_period ? `${base} (partial)` : base;
}

function formatCoverageStatus(status) {
  if (status === "no_reports") return "No reports";
  if (status === "sparse") return "Sparse";
  return "Sufficient";
}

function resolveTrendGranularity(trends, interval) {
  if (interval === "weekly" || interval === "monthly") return interval;
  const weekly = (trends && trends.weekly) || [];
  return weekly.length > 0 && weekly.length <= 12 ? "weekly" : "monthly";
}

function renderTrendSparkline(data, interval = bladeDetailsState.interval) {
  const trends = data.trends || {};
  const granularity = resolveTrendGranularity(trends, interval);
  const points = trends[granularity] || [];
  const minEvents = trends.minimum_distinct_events ?? 2;
  const minObs = trends.minimum_observations ?? 10;
  const hasLimited = points.some((p) => p.coverage_status !== "sufficient");

  const card = element("article", "panel blade-trend-card");
  const head = element("div", "blade-trend-head");
  head.append(element("h3", "", `Reported share trend (${granularity})`));
  if (hasLimited) {
    head.append(element("span", "meta-combo-badge blade-sparse-badge", "LIMITED COVERAGE"));
  }
  card.append(head);

  const noteText = `Descriptive coverage thresholds: ≥${minEvents} dataset events and ≥${minObs} dataset observations per period. Periods with no qualifying reports appear as gaps; sparse periods retain observed shares for disclosure and do not establish direction or performance.`;

  if (!points.length) {
    card.append(
      element("p", "small-note", "No qualifying observations in this window to plot."),
      element("p", "small-note blade-trend-note", noteText),
    );
    return card;
  }

  const width = 640;
  const height = 180;
  const padL = 42;
  const padR = 18;
  const padT = 18;
  const padB = 34;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;
  const numericShares = points.map((p) => p.share_pct).filter((v) => v !== null && v !== undefined);
  const maxShare = Math.max(10, ...numericShares);
  const yMax = Math.min(100, Math.ceil(maxShare / 10) * 10);

  const xPos = (idx) => (points.length === 1 ? padL + innerW / 2 : padL + (idx / (points.length - 1)) * innerW);
  const yPos = (val) => padT + innerH - (Math.max(0, Math.min(yMax, val)) / yMax) * innerH;

  const chartWrap = element("div", "blade-sparkline-wrap");
  const svg = svgElement("svg", {
    viewBox: `0 0 ${width} ${height}`,
    class: "blade-sparkline",
    role: "img",
    "aria-label": `${granularity} reported observation share trend across ${points.length} periods`,
  });

  for (const frac of [0, 0.5, 1]) {
    const val = Math.round(yMax * frac);
    const y = yPos(val);
    svg.append(svgElement("line", {
      x1: padL, y1: y, x2: width - padR, y2: y,
      stroke: "#e2e2d9", "stroke-width": 1, "stroke-dasharray": frac === 0 ? "none" : "4 4",
    }));
    const tick = svgElement("text", {
      x: padL - 8, y: y + 4, "text-anchor": "end", fill: "#59635d",
      "font-size": 10, "font-family": "ui-monospace, SFMono-Regular, Consolas, monospace",
    });
    tick.textContent = `${val}%`;
    svg.append(tick);
  }

  // Split into contiguous non-null segments so no_reports gaps break the line.
  const segments = [];
  let currentSegment = [];
  points.forEach((p, idx) => {
    if (p.share_pct === null || p.share_pct === undefined) {
      if (currentSegment.length) {
        segments.push(currentSegment);
        currentSegment = [];
      }
      return;
    }
    currentSegment.push({ p, idx });
  });
  if (currentSegment.length) segments.push(currentSegment);

  for (const seg of segments) {
    if (seg.length < 2) continue;
    const linePath = seg
      .map((item, i) => `${i === 0 ? "M" : "L"}${xPos(item.idx).toFixed(1)},${yPos(item.p.share_pct).toFixed(1)}`)
      .join(" ");
    const firstX = xPos(seg[0].idx).toFixed(1);
    const lastX = xPos(seg[seg.length - 1].idx).toFixed(1);
    const areaPath = `${linePath} L${lastX},${(padT + innerH).toFixed(1)} L${firstX},${(padT + innerH).toFixed(1)} Z`;
    svg.append(svgElement("path", { d: areaPath, fill: "#174f42", opacity: "0.1" }));
    svg.append(svgElement("path", { d: linePath, fill: "none", stroke: "#174f42", "stroke-width": 2.4 }));
  }

  points.forEach((p, idx) => {
    const cx = xPos(idx);
    const periodLabel = formatPeriodLabel(p);
    if (p.share_pct === null || p.share_pct === undefined) {
      const gapLine = svgElement("line", {
        x1: cx.toFixed(1),
        y1: (padT + innerH - 6).toFixed(1),
        x2: cx.toFixed(1),
        y2: (padT + innerH).toFixed(1),
        stroke: "#b5b8af",
        "stroke-width": 2,
        "stroke-dasharray": "2 2",
      });
      const tip = svgElement("title");
      tip.textContent = `${periodLabel}: No reports (0 / 0 obs, 0 events)`;
      gapLine.append(tip);
      svg.append(gapLine);
    } else {
      const cy = yPos(p.share_pct);
      const isSparse = p.coverage_status === "sparse";
      const circle = svgElement("circle", {
        cx: cx.toFixed(1),
        cy: cy.toFixed(1),
        r: isSparse ? 5 : 4.5,
        fill: isSparse ? "#fffefa" : "#174f42",
        stroke: isSparse ? "#bd653e" : "#174f42",
        "stroke-width": 2,
      });
      const tip = svgElement("title");
      tip.textContent = `${periodLabel}: ${p.share_pct}% (${p.observation_count}/${p.denominator_observations} obs, ${p.distinct_events}/${p.denominator_distinct_events} events, ${formatCoverageStatus(p.coverage_status).toLowerCase()})`;
      circle.append(tip);
      svg.append(circle);
    }

    const step = Math.max(1, Math.ceil(points.length / 6));
    if (idx === 0 || idx === points.length - 1 || idx % step === 0) {
      const label = svgElement("text", {
        x: cx.toFixed(1), y: height - 10, "text-anchor": "middle", fill: "#59635d",
        "font-size": 10, "font-family": "ui-monospace, SFMono-Regular, Consolas, monospace",
      });
      label.textContent = p.start_date.slice(5);
      svg.append(label);
    }
  });

  chartWrap.append(svg);
  card.append(chartWrap);
  card.append(element("p", `small-note blade-trend-note${hasLimited ? " is-sparse" : ""}`, noteText));

  const tableWrap = element("div", "blade-trend-table-wrap");
  const table = element("table", "blade-trend-table");
  const thead = element("thead");
  const headRow = element("tr");
  for (const h of ["Period", "Share", "Blade / Dataset obs", "Blade / Dataset events", "Coverage"]) {
    headRow.append(element("th", "", h));
  }
  thead.append(headRow);
  const tbody = element("tbody");
  for (const p of points) {
    const tr = element("tr");
    const covClass = p.coverage_status === "sparse"
      ? "blade-cell-sparse"
      : (p.coverage_status === "no_reports" ? "blade-cell-gap" : "");
    tr.append(
      element("td", "", formatPeriodLabel(p)),
      element("td", "", formatSharePct(p.share_pct)),
      element("td", "", `${p.observation_count} / ${p.denominator_observations}`),
      element("td", "", `${p.distinct_events} / ${p.denominator_distinct_events}`),
      element("td", covClass, formatCoverageStatus(p.coverage_status)),
    );
    tbody.append(tr);
  }
  table.append(thead, tbody);
  tableWrap.append(table);
  card.append(tableWrap);
  return card;
}

function renderBladeDetails(data) {
  const body = $("blade-details-body");
  const status = $("blade-details-status");
  body.replaceChildren();
  status.replaceChildren();

  const blade = data.blade;
  const rankScope = data.rank_scope;
  const ws = data.window_stats;
  const allStats = data.all_imported_stats;
  const breakdown = data.build_breakdown;
  const builds = breakdown.builds || [];

  $("blade-details-title").textContent = blade.name;
  $("blade-dataset-badge").textContent = bladeDatasetBadgeText(data.dataset);
  $("blade-date-bounds").textContent = data.window_start && data.window_end
    ? `${data.dataset_label} · ${data.window_start} – ${data.window_end} (anchor ${data.anchor_date})`
    : `${data.dataset_label} · No qualifying dates`;
  $("blade-coverage-label").textContent = `Coverage: ${formatCoverageSummary(data.coverage)}`;

  const topGrid = element("div", "blade-details-top");

  const specsCard = element("article", "panel blade-specs-card");
  const spriteBox = element("div", "blade-hero-sprite");
  spriteBox.append(renderPartSprite("blade", blade.name, 150));
  const specsInfo = element("div", "blade-specs-info");
  specsInfo.append(element("p", "step-label", "BLADE SPECS"));
  const badgeRow = element("div", "blade-spec-badges");
  if (blade.system) badgeRow.append(element("span", "meta-sys-badge", blade.system));
  badgeRow.append(element("span", "meta-sys-badge", (blade.configuration || "unknown").replaceAll("_", " ").toUpperCase()));
  specsInfo.append(badgeRow);

  const dl = element("dl", "blade-spec-list");
  const rows = [
    ["Aliases", blade.aliases && blade.aliases.length ? blade.aliases.join(", ") : "None recorded"],
    ["Ratchet integrated", boolSpecLabel(blade.ratchet_integrated)],
    ["Simple ratchets only", boolSpecLabel(blade.simple_ratchets_only)],
    ["CX modular", boolSpecLabel(blade.cx_modular)],
    [
      "First observed in imported data",
      allStats.first_observed_event_date
        ? `${allStats.first_observed_event_date} (${data.dataset_label})`
        : `None in ${data.dataset_label}`,
    ],
  ];
  for (const [k, v] of rows) {
    const pair = element("div", "blade-spec-row");
    pair.append(element("dt", "", k), element("dd", "", v));
    dl.append(pair);
  }
  const sourcePair = element("div", "blade-spec-row");
  sourcePair.append(element("dt", "", "Catalog source"));
  const sourceVal = element("dd", "");
  if (blade.source_url && /^https?:\/\//.test(blade.source_url)) {
    const link = element("a", "blade-spec-link", "WBO parts catalog");
    link.href = blade.source_url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    sourceVal.append(link);
  } else {
    sourceVal.textContent = "Unavailable";
  }
  sourcePair.append(sourceVal);
  dl.append(sourcePair);
  specsInfo.append(dl);

  const bladeActions = element("div", "meta-drawer-actions");
  const openFinder = element("a", "meta-combo-link", `Open ${blade.name} in Combo Finder →`);
  openFinder.href = "#combos";
  openFinder.addEventListener("click", (event) => {
    event.preventDefault();
    openComboFinderForPart({
      partId: blade.part_id,
      name: blade.name,
      role: "blade",
      dataset: data.dataset,
      window: data.window,
    });
  });
  bladeActions.append(
    openFinder,
    makeInspectButton({
      label: blade.name,
      components: [{
        role: "blade",
        part_id: blade.part_id,
        name: blade.name,
        configuration: blade.configuration,
      }],
    }),
  );
  specsInfo.append(bladeActions);
  specsCard.append(spriteBox, specsInfo);

  const kpiGrid = element("div", "blade-kpi-grid");
  const sortLabel = BLADE_SORT_LABELS[rankScope.sort] || rankScope.sort;
  const kpiCards = [
    {
      label: "WINDOW RANK & SHARE",
      value: ws.rank !== null && ws.rank !== undefined
        ? `#${ws.rank} · ${formatSharePct(ws.share_pct)}`
        : `Unranked · ${formatSharePct(ws.share_pct)}`,
      sub: ws.rank !== null && ws.rank !== undefined
        ? `of ${rankScope.ranked_blades} blades (by ${sortLabel}) · ${ws.observation_count} / ${data.denominator_observations} qualifying obs`
        : `${ws.observation_count} / ${data.denominator_observations} qualifying obs`,
    },
    {
      label: "DISTINCT EVENTS",
      value: String(ws.distinct_events),
      sub: `of ${data.distinct_events} distinct events in window`,
    },
    {
      label: "1ST-PLACE REPORTS",
      value: ws.placement_known_observations > 0 ? String(ws.first_place_observations) : "—",
      sub: ws.placement_known_observations > 0
        ? `${ws.placement_known_observations} placed obs · finisher association`
        : "Placement unrecorded in window",
    },
    {
      label: "ALL IMPORTED (DATASET)",
      value: `${allStats.observation_count} obs`,
      sub: `${allStats.distinct_events} distinct events · ${data.dataset_label}`,
    },
  ];
  for (const item of kpiCards) {
    const c = element("article", "panel blade-kpi-card");
    c.append(
      element("span", "metric-label", item.label),
      element("strong", "blade-kpi-value", item.value),
      element("span", "small-note", item.sub),
    );
    kpiGrid.append(c);
  }
  topGrid.append(specsCard, kpiGrid);
  body.append(topGrid);

  const trendSlot = element("div", "blade-trend-slot");
  trendSlot.id = "blade-trend-slot";
  trendSlot.append(renderTrendSparkline(data, bladeDetailsState.interval));
  body.append(trendSlot);

  const buildsSection = element("section", "blade-builds-section");
  const buildsHead = element("div", "panel blade-builds-header");
  buildsHead.append(
    element("p", "step-label", `COMPLETE REPORTED BUILDS (${builds.length})`),
    element(
      "p",
      "small-note",
      `Complete obs: ${breakdown.complete_observations} · excluded incomplete for this blade: ${breakdown.excluded_incomplete_observations} · Blade window denominator: ${breakdown.denominator_observations} obs. ${breakdown.denominator_definition}`,
    ),
  );
  buildsSection.append(buildsHead);

  if (!builds.length) {
    const empty = element("div", "meta-empty-card");
    empty.append(
      element("h3", "", "No complete reported builds in this window."),
      element("p", "small-note", "Try expanding the date window (e.g. 12 months or All imported) or switching to Broader imported X reports."),
    );
    buildsSection.append(empty);
  } else {
    const comboList = element("div", "meta-list");
    builds.forEach((combo, idx) => {
      const card = element("article", "combo-result-card");
      const head = element("div", "combo-result-head");
      const titleWrap = element("div", "combo-result-title");
      titleWrap.append(
        element("span", "meta-rank", `#${idx + 1}`),
        element("h3", "", combo.label),
      );
      if (combo.assembly_status && combo.assembly_status !== "conventional") {
        titleWrap.append(
          element("span", "meta-combo-badge", combo.assembly_status.replaceAll("_", " ").toUpperCase()),
        );
      }
      const placementText = combo.placement_known_observations > 0
        ? `${combo.first_place_observations} 1st-place (${combo.placement_known_observations} placed)`
        : "Placement unrecorded";
      const sharePct = combo.within_blade_share_pct;
      const statsText = `${combo.observation_count} obs (${formatSharePct(sharePct)} of blade) · ${combo.distinct_events} events · ${placementText}`;
      const summary = element("div", "meta-combo-summary");
      const track = element("div", "meta-bar-track");
      const fill = element("div", "meta-bar-fill");
      fill.style.width = `${sharePct === null || sharePct === undefined ? 0 : Math.max(0, Math.min(100, sharePct))}%`;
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
        const baseRole = ROLE_LABELS[comp.role] || comp.role;
        const roleLabel = comp.role === "ratchet" && comp.configuration === "simple"
          ? `${baseRole} · simple`
          : (comp.role === "bit" && comp.configuration === "combined" ? `${baseRole} · combined` : baseRole);
        textWrap.append(
          element("small", "", roleLabel),
          document.createTextNode(comp.name),
        );
        chip.append(textWrap);
        partsWrap.append(chip);
      }
      card.append(partsWrap);
      card.append(makeInspectButton(combo));
      if (combo.events && combo.events.length) {
        card.append(evidenceDetails(combo.events, "Reported event evidence"));
      }
      comboList.append(card);
    });
    buildsSection.append(comboList);
  }
  body.append(buildsSection);
}

function renderBladeTrendSlot() {
  if (!bladeDetailsState.lastData) return;
  const slot = $("blade-trend-slot");
  if (slot) slot.replaceChildren(renderTrendSparkline(bladeDetailsState.lastData, bladeDetailsState.interval));
}

async function loadBladeDetails(force = false) {
  const partId = bladeDetailsState.partId;
  const body = $("blade-details-body");
  const status = $("blade-details-status");
  if (!partId) {
    ++bladeDetailsState.requestSeq;
    bladeDetailsState.pendingKey = null;
    bladeDetailsState.loadedKey = null;
    bladeDetailsState.lastData = null;
    body.replaceChildren();
    body.setAttribute("aria-busy", "false");
    $("blade-details-title").textContent = "Blade Details";
    $("blade-dataset-badge").textContent = bladeDatasetBadgeText(bladeDetailsState.dataset);
    $("blade-date-bounds").textContent = "Unavailable";
    $("blade-coverage-label").textContent = "";
    status.replaceChildren(element("p", "notice error", "Invalid Blade ID."));
    return;
  }
  const key = `${partId}|${bladeDetailsState.dataset}|${bladeDetailsState.window}|${bladeDetailsState.sort}`;
  if (!force && bladeDetailsState.loadedKey === key) {
    renderBladeTrendSlot();
    return;
  }
  if (!force && bladeDetailsState.pendingKey === key) return;
  const seq = ++bladeDetailsState.requestSeq;
  bladeDetailsState.pendingKey = key;
  bladeDetailsState.loadedKey = null;
  bladeDetailsState.lastData = null;
  body.replaceChildren();
  body.setAttribute("aria-busy", "true");
  $("blade-details-title").textContent = "Loading Blade…";
  $("blade-dataset-badge").textContent = bladeDatasetBadgeText(bladeDetailsState.dataset);
  $("blade-date-bounds").textContent = "Loading…";
  $("blade-coverage-label").textContent = "";
  status.replaceChildren(element("p", "notice", "Loading Blade Details…"));
  try {
    const params = new URLSearchParams({
      window: bladeDetailsState.window,
      dataset: bladeDetailsState.dataset,
      sort: bladeDetailsState.sort,
    });
    const data = await api(`/api/meta/blades/${encodeURIComponent(String(partId))}?${params.toString()}`);
    if (seq !== bladeDetailsState.requestSeq) return;
    bladeDetailsState.pendingKey = null;
    bladeDetailsState.loadedKey = key;
    bladeDetailsState.lastData = data;
    renderBladeDetails(data);
  } catch (error) {
    if (seq !== bladeDetailsState.requestSeq) return;
    bladeDetailsState.pendingKey = null;
    bladeDetailsState.lastData = null;
    body.replaceChildren();
    $("blade-details-title").textContent = "Blade Details";
    $("blade-date-bounds").textContent = "Unavailable";
    const errBox = element("div", "notice error");
    errBox.append(element("p", "", error.message));
    const retry = element("button", "button secondary", "Retry Blade details");
    retry.type = "button";
    retry.addEventListener("click", () => loadBladeDetails(true));
    errBox.append(retry);
    status.replaceChildren(errBox);
  } finally {
    if (seq === bladeDetailsState.requestSeq) {
      bladeDetailsState.pendingKey = null;
      body.setAttribute("aria-busy", "false");
    }
  }
}

function syncBladeControls() {
  $("blade-dataset").value = bladeDetailsState.dataset;
  $("blade-window").value = bladeDetailsState.window;
  $("blade-dataset-badge").textContent = bladeDatasetBadgeText(bladeDetailsState.dataset);
  for (const p of document.querySelectorAll(".blade-interval-pills .pill-button")) {
    const active = p.dataset.bladeInterval === bladeDetailsState.interval;
    p.classList.toggle("is-active", active);
    p.setAttribute("aria-pressed", String(active));
  }
}

function openBladeDetails({ partId, dataset, window: win, sort, interval = "auto" }) {
  bladeDetailsState.partId = Number(partId);
  bladeDetailsState.dataset = dataset || "eligible";
  bladeDetailsState.window = win || "1m";
  bladeDetailsState.sort = sort || "share";
  bladeDetailsState.interval = interval || "auto";
  bladeDetailsState.loadedKey = null;
  bladeDetailsState.lastData = null;
  syncBladeControls();
  setActiveTab("blade");
}

function bladeDetailsHash(state = bladeDetailsState) {
  const params = new URLSearchParams();
  if (state.dataset !== "eligible") params.set("dataset", state.dataset);
  if (state.window !== "1m") params.set("window", state.window);
  if (state.sort !== "share") params.set("sort", state.sort);
  if (state.interval !== "auto") params.set("interval", state.interval);
  const base = `#blade/${state.partId}`;
  return params.size ? `${base}?${params}` : base;
}

function restoreBladeLocation(rawId, params) {
  const partId = positiveInt(rawId);
  if (bladeDetailsState.partId !== partId) {
    bladeDetailsState.loadedKey = null;
    bladeDetailsState.lastData = null;
  }
  Object.assign(bladeDetailsState, {
    partId,
    dataset: enumParam(params, "dataset", ["eligible", "broader"], "eligible"),
    window: enumParam(params, "window", ["1m", "3m", "6m", "12m", "all"], "1m"),
    sort: enumParam(params, "sort", ["share", "events", "first_place_count"], "share"),
    interval: enumParam(params, "interval", ["auto", "weekly", "monthly"], "auto"),
  });
}

function enumParam(params, key, allowed, fallback) {
  const value = params.get(key);
  return allowed.includes(value) ? value : fallback;
}

function positiveInt(value) {
  if (!/^[1-9]\d*$/.test(value || "")) return null;
  const number = Number(value);
  return number <= 2147483647 ? number : null;
}

function restoreExplorerLocation(tab, params) {
  const dataset = enumParam(params, "dataset", ["eligible", "broader"], "eligible");
  const window = enumParam(params, "window", ["1m", "3m", "6m", "12m", "all"], "1m");
  if (tab === "meta") {
    Object.assign(metaState, {
      dataset,
      window,
      sort: enumParam(params, "sort", ["share", "events", "first_place_count"], "share"),
      expandedBladeId: positiveInt(params.get("blade_id")),
    });
    return;
  }

  const role = enumParam(params, "role", [...Object.keys(ROLE_LABELS), "cx"], "blade");
  const partId = role === "cx" ? null : positiveInt(params.get("part_id"));
  const page = partId ? positiveInt(params.get("page")) || 1 : 1;
  Object.assign(comboState, {
    dataset,
    window,
    role: role === "cx" ? "lockChip" : role,
    roleTab: role === "cx" || CX_ROLES.has(role) ? "cx" : role,
    partId,
    partName: partId === comboState.partId && role === comboState.role ? comboState.partName : "",
    ratchetId: String(positiveInt(params.get("ratchet_id")) || ""),
    bitId: String(positiveInt(params.get("bit_id")) || ""),
    sort: enumParam(params, "sort", ["observations", "events"], "observations"),
    offset: (page - 1) * comboState.limit,
    search: params.get("q") || "",
  });
}

function explorerHash(tab) {
  if (tab === "blade") return bladeDetailsHash(bladeDetailsState);
  const state = tab === "meta" ? metaState : comboState;
  const params = new URLSearchParams();
  if (state.dataset !== "eligible") params.set("dataset", state.dataset);
  if (state.window !== "1m") params.set("window", state.window);
  if (tab === "meta") {
    if (state.sort !== "share") params.set("sort", state.sort);
    if (state.expandedBladeId) params.set("blade_id", state.expandedBladeId);
  } else {
    const role = state.partId ? state.role : state.roleTab;
    if (role !== "blade") params.set("role", role);
    if (state.partId) params.set("part_id", state.partId);
    if (state.ratchetId) params.set("ratchet_id", state.ratchetId);
    if (state.bitId) params.set("bit_id", state.bitId);
    if (state.sort !== "observations") params.set("sort", state.sort);
    if (state.offset) params.set("page", state.offset / state.limit + 1);
    if (state.search) params.set("q", state.search);
  }
  return params.size ? `#${tab}?${params}` : `#${tab}`;
}

function saveExplorerLocation(tab, { replace = false } = {}) {
  if (tab === "blade" && !bladeDetailsState.partId) return;
  const hash = explorerHash(tab);
  if (location.hash === hash) return;
  if (replace) history.replaceState(null, "", hash);
  else history.pushState(null, "", hash);
}

function syncPressedPills(selector, key, value) {
  for (const pill of document.querySelectorAll(selector)) {
    const active = pill.dataset[key] === value;
    pill.classList.toggle("is-active", active);
    pill.setAttribute("aria-pressed", String(active));
  }
}

function syncMetaControls() {
  $("meta-dataset").value = metaState.dataset;
  $("meta-window").value = metaState.window;
  syncPressedPills(".sort-pills .pill-button", "sort", metaState.sort);
}

function syncComboControls() {
  $("combo-dataset").value = comboState.dataset;
  $("combo-window").value = comboState.window;
  $("combo-part-search").value = comboState.search;
  selectSecondaryValue($("combo-filter-ratchet"), comboState.ratchetId);
  selectSecondaryValue($("combo-filter-bit"), comboState.bitId);
  syncPressedPills(".combo-role-pills .pill-button", "roleTab", comboState.roleTab);
  syncPressedPills(".combo-sort-pills .pill-button", "comboSort", comboState.sort);
}

function setActiveTab(tab, { updateHash = true } = {}) {
  const next = tab === "meta" ? "meta"
    : (tab === "combos" ? "combos" : (tab === "blade" ? "blade" : "builder"));
  activeTab = next;
  $("builder-view").hidden = next !== "builder";
  $("meta-view").hidden = next !== "meta";
  $("combos-view").hidden = next !== "combos";
  $("blade-details-view").hidden = next !== "blade";
  for (const [id, name] of [["nav-builder", "builder"], ["nav-meta", "meta"], ["nav-combos", "combos"]]) {
    const link = $(id);
    const active = next === name || (next === "blade" && name === "meta");
    link.classList.toggle("is-active", active);
    if (next === name) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (updateHash) {
    if (next === "meta" || next === "combos" || next === "blade") saveExplorerLocation(next);
    else if (location.hash !== "#builder") history.pushState(null, "", "#builder");
  }
  if (next === "meta") {
    syncMetaControls();
    loadMetaBlades();
  }
  if (next === "combos") {
    syncComboControls();
    loadComboSecondaryFilters();
    loadComboPicker();
    loadCombos();
  }
  if (next === "blade") {
    syncBladeControls();
    loadBladeDetails();
  }
}

function syncTabFromHash() {
  const [tab, query] = location.hash.slice(1).split("?", 2);
  const bladeMatch = tab.match(/^blade\/(\d+)$/);
  if (bladeMatch) {
    restoreBladeLocation(bladeMatch[1], new URLSearchParams(query));
    setActiveTab("blade", { updateHash: false });
    return;
  }
  if (tab === "meta" || tab === "combos") {
    restoreExplorerLocation(tab, new URLSearchParams(query));
    setActiveTab(tab, { updateHash: false });
  } else {
    setActiveTab("builder", { updateHash: false });
  }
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

$("combo-part-search").addEventListener("input", (event) => {
  comboState.search = event.target.value;
  saveExplorerLocation("combos", { replace: true });
  renderComboPicker();
});
$("combo-dataset").addEventListener("change", (event) => {
  comboState.dataset = event.target.value;
  comboState.offset = 0;
  comboState.pickerLoadedKey = null;
  comboState.secondaryLoadedDataset = null;
  saveExplorerLocation("combos");
  loadComboSecondaryFilters(true);
  loadComboPicker(true);
  loadCombos();
});
$("combo-window").addEventListener("change", (event) => {
  comboState.window = event.target.value;
  comboState.offset = 0;
  saveExplorerLocation("combos");
  loadCombos();
});
$("combo-filter-ratchet").addEventListener("change", (event) => {
  comboState.ratchetId = event.target.value;
  selectSecondaryValue(event.target, comboState.ratchetId);
  comboState.offset = 0;
  saveExplorerLocation("combos");
  loadCombos();
});
$("combo-filter-bit").addEventListener("change", (event) => {
  comboState.bitId = event.target.value;
  selectSecondaryValue(event.target, comboState.bitId);
  comboState.offset = 0;
  saveExplorerLocation("combos");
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
    saveExplorerLocation("combos");
    syncPressedPills(".combo-role-pills .pill-button", "roleTab", nextRole);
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
    saveExplorerLocation("combos");
    syncPressedPills(".combo-sort-pills .pill-button", "comboSort", nextSort);
    loadCombos();
  });
}
$("combo-prev").addEventListener("click", () => {
  comboState.offset = Math.max(0, comboState.offset - comboState.limit);
  saveExplorerLocation("combos");
  loadCombos();
});
$("combo-next").addEventListener("click", () => {
  comboState.offset += comboState.limit;
  saveExplorerLocation("combos");
  loadCombos();
});

$("meta-dataset").addEventListener("change", (event) => {
  metaState.dataset = event.target.value;
  metaState.expandedBladeId = null;
  saveExplorerLocation("meta");
  loadMetaBlades(true);
});
$("meta-window").addEventListener("change", (event) => {
  metaState.window = event.target.value;
  metaState.expandedBladeId = null;
  saveExplorerLocation("meta");
  loadMetaBlades(true);
});
for (const pill of document.querySelectorAll(".sort-pills .pill-button")) {
  pill.addEventListener("click", () => {
    const nextSort = pill.dataset.sort;
    if (!nextSort || metaState.sort === nextSort) return;
    metaState.sort = nextSort;
    metaState.expandedBladeId = null;
    saveExplorerLocation("meta");
    syncPressedPills(".sort-pills .pill-button", "sort", nextSort);
    loadMetaBlades(true);
  });
}

$("blade-back-to-meta").addEventListener("click", (event) => {
  event.preventDefault();
  setActiveTab("meta");
});
$("blade-dataset").addEventListener("change", (event) => {
  bladeDetailsState.dataset = event.target.value;
  saveExplorerLocation("blade");
  loadBladeDetails(true);
});
$("blade-window").addEventListener("change", (event) => {
  bladeDetailsState.window = event.target.value;
  saveExplorerLocation("blade");
  loadBladeDetails(true);
});
for (const pill of document.querySelectorAll(".blade-interval-pills .pill-button")) {
  pill.addEventListener("click", () => {
    const nextInterval = pill.dataset.bladeInterval;
    if (!nextInterval || bladeDetailsState.interval === nextInterval) return;
    bladeDetailsState.interval = nextInterval;
    saveExplorerLocation("blade");
    syncBladeControls();
    renderBladeTrendSlot();
  });
}

syncTabFromHash();
initialize();
