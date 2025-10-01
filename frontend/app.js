const BACKEND_URL = "http://127.0.0.1:8000";
const $ = (id) => document.getElementById(id);
const tabButtons = Array.from(document.querySelectorAll(".tab-button"));
const tabPanels = Array.from(document.querySelectorAll(".tab-panel"));
const formatDisplay = (value) => {
  if (value === "" || value == null) return "-";
  if (typeof value === "number") {
    return Number.isFinite(value)
      ? value.toLocaleString("en-US", { maximumFractionDigits: 8 })
      : "-";
  }
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (value instanceof Date) return value.toISOString();
  if (typeof value === "object") {
    if (Array.isArray(value)) {
      if (!value.length) return "-";
      if (value.every((item) => typeof item !== "object")) {
        return value.join(", ");
      }
    }
    try {
      return JSON.stringify(value);
    } catch {
      return String(value);
    }
  }
  return String(value);
};
const setStatus = (t, cls = "muted") => {
  const el = $("status");
  if (!el) return;
  el.textContent = t;
  el.className = `status-badge ${cls}`;
};

const setStatusDetails = (message = "") => {
  const el = $("statusDetails");
  if (!el) return;
  el.textContent = message;
};

const activateTab = (name) => {
  if (!name) return;
  tabButtons.forEach((button) => {
    const isActive = button.dataset.tab === name;
    button.classList.toggle("active", isActive);
    button.setAttribute("aria-selected", isActive ? "true" : "false");
  });
  tabPanels.forEach((panel) => {
    const isActive = panel.id === `tab-${name}`;
    panel.classList.toggle("active", isActive);
    panel.hidden = !isActive;
  });
};

tabButtons.forEach((button) => {
  button.addEventListener("click", () => activateTab(button.dataset.tab));
});

if (tabButtons.length) {
  const current = tabButtons.find((btn) => btn.classList.contains("active"));
  activateTab(current ? current.dataset.tab : tabButtons[0].dataset.tab);
}

const createCell = (value, options = {}) => {
  const td = document.createElement("td");
  if (options.className) td.className = options.className;
  td.textContent = formatDisplay(value);
  return td;
};

const createPillCell = (value, variant, options = {}) => {
  const td = document.createElement("td");
  if (options.className) td.className = options.className;
  const pill = document.createElement("span");
  pill.className = `pill ${variant || "pill-muted"}`;
  pill.textContent = formatDisplay(value);
  td.appendChild(pill);
  return td;
};

const renderEmptyRow = (tbody, cols, message) => {
  const tr = document.createElement("tr");
  const td = document.createElement("td");
  td.colSpan = cols;
  td.className = "empty";
  td.textContent = message;
  tr.appendChild(td);
  tbody.appendChild(tr);
};

const getSideVariant = (value) => {
  const v = (value || "").toString().toLowerCase();
  if (v === "long" || v === "buy") return "pill-success";
  if (v === "short" || v === "sell") return "pill-danger";
  return "pill-muted";
};

const getStatusVariant = (value) => {
  const v = (value || "").toString().toLowerCase();
  if (!v || v === "-") return "pill-muted";
  if (v.includes("open")) return "pill-info";
  if (v.includes("cancel") || v.includes("reject")) return "pill-warning";
  if (v.includes("fail") || v.includes("error")) return "pill-danger";
  if (v.includes("close") || v.includes("filled") || v.includes("done")) return "pill-success";
  return "pill-muted";
};

const extractRows = (raw) => {
  if (Array.isArray(raw)) return raw;
  if (raw && typeof raw === "object") {
    const keys = ["results", "data", "orders", "items", "entries", "balances"];
    for (const key of keys) {
      if (Array.isArray(raw[key])) return raw[key];
    }
    for (const key of keys) {
      const candidate = raw[key];
      if (candidate && typeof candidate === "object" && !Array.isArray(candidate)) {
        const nested = extractRows(candidate);
        if (nested.length) return nested;
      }
    }
  }
  return [];
};

const pickFirst = (row, keys) => {
  for (const key of keys) {
    if (typeof key === "function") {
      const value = key(row);
      if (value !== undefined && value !== null && value !== "") return value;
      continue;
    }
    const value = row?.[key];
    if (value !== undefined && value !== null && value !== "") return value;
  }
  return undefined;
};

const renderTable = ({ bodyId, rows, columns, emptyMessage }) => {
  const body = $(bodyId);
  if (!body) return;
  body.replaceChildren();
  const list = extractRows(rows);
  if (!list.length) {
    renderEmptyRow(body, columns.length || 1, emptyMessage);
    return;
  }
  for (const row of list) {
    const tr = document.createElement("tr");
    for (const column of columns) {
      const className =
        typeof column.className === "function" ? column.className(row) : column.className;
      const value = column.value ? column.value(row) : undefined;
      if (column.pill) {
        const variant = column.variant ? column.variant(row, value) : null;
        tr.appendChild(createPillCell(value, variant, { className }));
      } else {
        tr.appendChild(createCell(value, { className }));
      }
    }
    body.appendChild(tr);
  }
};

const formatKeyLabel = (label) => {
  if (label == null) return label;
  return String(label).replace(/_/g, " ");
};

const renderKeyValueTable = (bodyId, raw, emptyMessage) => {
  const body = $(bodyId);
  if (!body) return;
  body.replaceChildren();

  const entries = [];
  if (Array.isArray(raw)) {
    raw.forEach((item, index) => {
      if (item && typeof item === "object" && !Array.isArray(item)) {
        for (const [key, value] of Object.entries(item)) {
          entries.push({ label: `#${index + 1} ${key}`, value });
        }
      } else {
        entries.push({ label: `#${index + 1}`, value: item });
      }
    });
  } else if (raw && typeof raw === "object") {
    for (const [key, value] of Object.entries(raw)) {
      entries.push({ label: key, value });
    }
  } else if (raw != null) {
    entries.push({ label: "value", value: raw });
  }

  if (!entries.length) {
    renderEmptyRow(body, 2, emptyMessage);
    return;
  }

  for (const entry of entries) {
    const tr = document.createElement("tr");
    tr.appendChild(createCell(formatKeyLabel(entry.label), { className: "key-cell" }));
    tr.appendChild(createCell(entry.value));
    body.appendChild(tr);
  }
};

function renderAccount(raw) {
  renderKeyValueTable("accountBody", raw, "No account data");
}

function renderPositions(raw) {
  renderTable({
    bodyId: "positionsBody",
    rows: raw,
    columns: [
      { value: (row) => pickFirst(row, ["market", "symbol"]) },
      { value: (row) => pickFirst(row, ["side", "position_side"]), pill: true, variant: (_, value) => getSideVariant(value) },
      { value: (row) => pickFirst(row, ["size", "size_usd", "size_base"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["entry_price", "avg_entry_price", "price"]), className: "numeric" },
      {
        value: (row) => pickFirst(row, ["unrealized_pnl", "unrealized_pnl_usd", "pnl"]),
        className: (row) => {
          const pnl = pickFirst(row, ["unrealized_pnl", "unrealized_pnl_usd", "pnl"]);
          if (typeof pnl === "number") return pnl >= 0 ? "numeric pnl-positive" : "numeric pnl-negative";
          return "numeric";
        },
      },
    ],
    emptyMessage: "No positions",
  });
}

function renderOrders(raw) {
  renderTable({
    bodyId: "ordersBody",
    rows: raw,
    columns: [
      { value: (row) => row?.market },
      { value: (row) => row?.side, pill: true, variant: (_, value) => getSideVariant(value) },
      { value: (row) => pickFirst(row, ["type", "order_type"]), className: "uppercase" },
      { value: (row) => pickFirst(row, ["size", "size_usd", "base_size"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["price", "price_usd", "limit_price"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["status"]), pill: true, variant: (_, value) => getStatusVariant(value) },
    ],
    emptyMessage: "No open orders",
  });
}

function renderOrdersHistory(raw) {
  renderTable({
    bodyId: "ordersHistoryBody",
    rows: raw,
    columns: [
      { value: (row) => row?.market },
      { value: (row) => row?.side, pill: true, variant: (_, value) => getSideVariant(value) },
      { value: (row) => pickFirst(row, ["type", "order_type"]), className: "uppercase" },
      { value: (row) => pickFirst(row, ["size", "size_usd", "base_size"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["status"]), pill: true, variant: (_, value) => getStatusVariant(value) },
      {
        value: (row) => pickFirst(row, ["avg_fill_price", "average_fill_price", "price"]),
        className: "numeric",
      },
    ],
    emptyMessage: "No orders history",
  });
}

function renderFills(raw) {
  renderTable({
    bodyId: "fillsBody",
    rows: raw,
    columns: [
      { value: (row) => row?.market },
      { value: (row) => row?.side, pill: true, variant: (_, value) => getSideVariant(value) },
      { value: (row) => pickFirst(row, ["size", "fill_size", "base_size"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["price", "fill_price", "price_usd"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["fee", "fee_paid", "fee_usd"]), className: "numeric" },
      {
        value: (row) => pickFirst(row, ["liquidity", "liquidity_flag", "taker_or_maker"]),
        className: "uppercase",
      },
    ],
    emptyMessage: "No fills",
  });
}

function renderVaultsBalance(raw) {
  renderTable({
    bodyId: "vaultsBalanceBody",
    rows: raw,
    columns: [
      { value: (row) => pickFirst(row, ["vault_id", "vaultId", "id", "vault"]) },
      { value: (row) => pickFirst(row, ["asset", "token", "symbol"]) },
      { value: (row) => pickFirst(row, ["total_balance", "total", "balance", "amount"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["available_balance", "available", "free_balance"]), className: "numeric" },
      { value: (row) => pickFirst(row, ["locked_balance", "reserved_balance", "reserved", "locked"]), className: "numeric" },
    ],
    emptyMessage: "No vault balances",
  });
}

function renderBalance(raw) {
  const rows = extractRows(raw);
  if (rows.length) {
    renderTable({
      bodyId: "balanceBody",
      rows,
      columns: [
        { value: (row) => pickFirst(row, ["asset", "token", "symbol"]) },
        {
          value: (row) => pickFirst(row, ["total_balance", "total", "balance", "amount", "size"]),
          className: "numeric",
        },
        {
          value: (row) =>
            pickFirst(row, [
              "available_balance",
              "available",
              "free_balance",
              "free_collateral",
              "available_size",
            ]),
          className: "numeric",
        },
        {
          value: (row) =>
            pickFirst(row, [
              "locked_balance",
              "reserved_balance",
              "reserved",
              "in_order_balance",
              "reserved_size",
            ]),
          className: "numeric",
        },
      ],
      emptyMessage: "No balance data",
    });
    return;
  }
  renderKeyValueTable("balanceBody", raw, "No balance data");
}

let SESSION_ID = null;
let AUTH_DETAILS = "";

async function safeJSON(path, fallback) {
  try {
    const response = await fetch(`${BACKEND_URL}${path}`);
    const text = await response.text();
    try {
      return JSON.parse(text);
    } catch {
      return fallback;
    }
  } catch (err) {
    console.error(err);
    return fallback;
  }
}

function updateFromPayload(payload) {
  if (!payload || typeof payload !== "object") return;
  if ("account" in payload) renderAccount(payload.account);
  if ("positions" in payload) renderPositions(payload.positions);
  if ("orders_history" in payload) renderOrdersHistory(payload.orders_history);
  if ("vaults_balance" in payload) renderVaultsBalance(payload.vaults_balance);
  if ("balance" in payload) renderBalance(payload.balance);
  if ("open_orders" in payload) renderOrders(payload.open_orders);
  if ("fills" in payload) renderFills(payload.fills);
}

async function refreshData() {
  if (!SESSION_ID) throw new Error("No session. Authenticate first.");
  try {
    setStatus("Loading data…");
    setStatusDetails(AUTH_DETAILS);
    const q = `?session_id=${encodeURIComponent(SESSION_ID)}`;
    const [acct, pos, ordHistRaw, vBal, bal, ord, fil] = await Promise.all([
      safeJSON(`/api/account${q}`, {}),
      safeJSON(`/api/positions${q}`, []),
      safeJSON(`/api/orders-history${q}`, []),
      safeJSON(`/api/vaults/balance${q}`, []),
      safeJSON(`/api/balance${q}`, {}),
      safeJSON(`/api/orders${q}`, []),
      safeJSON(`/api/fills${q}`, []),
    ]);

    renderAccount(acct);
    renderPositions(pos);
    renderOrdersHistory(ordHistRaw);
    renderVaultsBalance(vBal);
    renderBalance(bal);
    renderOrders(ord);
    renderFills(fil);

    setStatus("Data loaded ✓", "ok");
    setStatusDetails(AUTH_DETAILS);
  } catch (err) {
    setStatus("Load failed", "err");
    setStatusDetails(err?.message || String(err));
    console.error(err);
  }
}

$("forgetBtn").onclick = () => {
  $("paradexPriv").value = "";
  setStatus("Key cleared from UI", "ok");
  setStatusDetails(AUTH_DETAILS);
};

$("authBtn").onclick = async () => {
  try {
    const paradexPriv = $("paradexPriv").value.trim();
    if (!paradexPriv) throw new Error("Fill your private key.");

    setStatus("Auth in progress…");
    setStatusDetails("");

    const response = await fetch(`${BACKEND_URL}/api/auth`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ paradex_private_key: paradexPriv }),
    });
    const text = await response.text();
    let data;
    try {
      data = JSON.parse(text);
    } catch {
      data = {};
    }
    if (!response.ok) {
      const message = data?.error || data?.message || text || response.statusText;
      throw new Error(message);
    }

    SESSION_ID = data.session_id;
    if (!SESSION_ID) throw new Error("Invalid backend response: session missing.");

    AUTH_DETAILS = [data?.l2_address ? `L2: ${data.l2_address}` : null].filter(Boolean).join(" · ");
    setStatusDetails(AUTH_DETAILS);

    updateFromPayload(data);
    await refreshData();
  } catch (e) {
    setStatus("Auth failed", "err");
    setStatusDetails(e?.message || String(e));
    console.error(e);
  }
};
