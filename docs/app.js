const demoKey = "amikas-demo-state";
const API_BASE =
  location.hostname === "bukeni.github.io"
    ? "https://amikas-hostel-api.onrender.com"
    : "http://127.0.0.1:8000";
const demoMode = () =>
  sessionStorage.getItem("amikas-demo") === "true" ||
  location.port === "4173";

const seedDemo = () => ({
  rooms: Array.from({ length: 28 }, (_, index) => ({
    id: `room-${index + 1}`,
    number: String(index + 1),
    rent_amount: 10000,
    status: index < 5 ? "occupied" : "available",
  })),
  tenants: [
    ["tenant-1", "Amina Yusuf", "0712345678", "12345678", "1", true, "tenant-account-1"],
    ["tenant-2", "Brian Otieno", "0712345679", "23456789", "2", false, null],
    ["tenant-3", "Faith Njeri", "0712345680", "34567890", "3", true, "tenant-account-3"],
    ["tenant-4", "John Kamau", "0712345681", "45678901", "4", true, null],
    ["tenant-5", "Mercy Wanjiku", "0712345682", "56789012", "5", true, null],
  ].map(([id, full_name, phone, id_number, room_number, account_approved, account_id], index) => ({
    id,
    full_name,
    phone,
    id_number,
    email: `${full_name.toLowerCase().replace(" ", ".")}@example.com`,
    room_number,
    move_in_date: "2026-12-01",
    move_out_date: null,
    rent_amount: 10000,
    status: "active",
    terms_accepted_at: index === 0 ? null : "2026-12-01T10:00:00Z",
    account_approved,
    account_id,
  })),
  accounts: [
    { id: "tenant-account-1", tenant_id: "tenant-1", username: "amina", password: "demo1234" },
    { id: "tenant-account-3", tenant_id: "tenant-3", username: "faith", password: "demo1234" },
  ],
  charges: [
    ["charge-1", "tenant-1", "2026-12", 10000, "2026-12-05", "paid", "QAX123456"],
    ["charge-2", "tenant-2", "2026-12", 10000, "2026-12-05", "overdue", ""],
    ["charge-3", "tenant-3", "2026-12", 10000, "2026-12-05", "pending", ""],
    ["charge-4", "tenant-4", "2026-11", 10000, "2026-11-05", "overdue", ""],
  ].map(([id, tenant_id, period, amount, due_date, status, mpesa_receipt]) => ({
    id, tenant_id, period, amount, due_date, status, mpesa_receipt,
  })),
  notices: [
    {
      id: "notice-1",
      title: "December rent reminder",
      body: "December rent is due on the 5th. Please settle any arrears before the due date.",
      audience: "all",
      created_at: "2026-12-01T08:00:00Z",
    },
    {
      id: "notice-2",
      title: "Water maintenance",
      body: "The east-side washroom will be inspected between 10:00 and 12:00 on Friday.",
      audience: "tenants",
      created_at: "2026-12-03T10:00:00Z",
    },
  ],
  messages: [
    {
      id: "message-1",
      tenant_id: "tenant-3",
      kind: "complaint",
      subject: "Bathroom tap is leaking",
      message: "The tap in the washroom area has been leaking since yesterday.",
      status: "new",
      created_at: "2026-12-04T11:20:00Z",
    },
    {
      id: "message-2",
      tenant_id: "tenant-1",
      kind: "review",
      subject: "Friendly management",
      message: "The admission process was quick and the room was clean.",
      status: "resolved",
      created_at: "2026-12-02T14:10:00Z",
    },
  ],
});

const getDemo = () => {
  const saved = sessionStorage.getItem(demoKey);
  if (saved) {
    const state = JSON.parse(saved);
    const fresh = seedDemo();
    return {
      ...fresh,
      ...state,
      rooms: state.rooms || fresh.rooms,
      tenants: state.tenants || fresh.tenants,
      accounts: state.accounts || fresh.accounts,
      charges: state.charges || fresh.charges,
      notices: state.notices || fresh.notices,
      messages: state.messages || fresh.messages,
    };
  }
  const state = seedDemo();
  sessionStorage.setItem(demoKey, JSON.stringify(state));
  return state;
};

const saveDemo = (state) => sessionStorage.setItem(demoKey, JSON.stringify(state));

const passwordHash = async (password) => {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(password));
  return [...new Uint8Array(digest)].map(byte => byte.toString(16).padStart(2, "0")).join("");
};

const escapeHTML = (value) => String(value ?? "")
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;");

const demoApi = async (path, options = {}) => {
  const state = getDemo();
  const method = options.method || "GET";
  const body = options.body ? JSON.parse(options.body) : {};

  if (path === "/api/auth/login") {
    if (await passwordHash(body.password) !== "9188debfe785850daeec55a741044e45ac5b26400216dc1f3ebe5c711171c77f") {
      throw new Error("Invalid admin password.");
    }
    return { access_token: "admin-preview", expires_in: 28800 };
  }
  if (path === "/api/tenant/login") {
    const account = state.accounts.find(item => item.username === body.username && item.password === body.password);
    if (!account) throw new Error("Invalid tenant username or password.");
    sessionStorage.setItem("amikas-tenant-id", account.tenant_id);
    return { access_token: "tenant-preview", expires_in: 28800 };
  }
  if (path === "/api/tenant/register") {
    const tenant = state.tenants.find(item =>
      item.room_number === body.room_number &&
      item.id_number === body.id_number &&
      item.phone === body.phone
    );
    if (!tenant) throw new Error("No approved tenant matches those details.");
    if (!tenant.account_approved) throw new Error("Your account is waiting for admin approval.");
    if (tenant.account_id) throw new Error("An account already exists for this tenant.");
    if (state.accounts.some(item => item.username === body.username)) throw new Error("That username is already taken.");
    const account = {
      id: `tenant-account-${Date.now()}`,
      tenant_id: tenant.id,
      username: body.username,
      password: body.password,
    };
    state.accounts.push(account);
    tenant.account_id = account.id;
    saveDemo(state);
    sessionStorage.setItem("amikas-tenant-id", tenant.id);
    return { access_token: "tenant-preview", expires_in: 28800 };
  }
  if (path === "/api/dashboard") {
    return {
      total_rooms: state.rooms.length,
      available_rooms: state.rooms.filter(room => room.status === "available").length,
      occupied_rooms: state.rooms.filter(room => room.status === "occupied").length,
      active_tenants: state.tenants.filter(tenant => tenant.status === "active").length,
      outstanding_amount: state.charges.filter(charge => charge.status !== "paid").reduce((sum, charge) => sum + charge.amount, 0),
      overdue_charges: state.charges.filter(charge => charge.status === "overdue").length,
    };
  }
  if (path === "/api/rooms") return state.rooms;
  if (path === "/api/tenants" && method === "GET") return state.tenants;
  if (path === "/api/tenants" && method === "POST") {
    const tenant = {
      id: `tenant-${Date.now()}`,
      ...body,
      move_out_date: null,
      status: "active",
      account_approved: false,
      account_id: null,
      terms_accepted_at: body.terms_accepted ? new Date().toISOString() : null,
    };
    delete tenant.terms_accepted;
    state.tenants.push(tenant);
    state.rooms.find(room => room.number === body.room_number).status = "occupied";
    saveDemo(state);
    return tenant;
  }
  if (path.startsWith("/api/admin/tenants/") && path.endsWith("/approve")) {
    const tenant = state.tenants.find(item => item.id === path.split("/")[4]);
    tenant.account_approved = true;
    saveDemo(state);
    return { approved: true };
  }
  if (path.startsWith("/api/tenants/") && path.endsWith("/release")) {
    const tenant = state.tenants.find(item => item.id === path.split("/")[3]);
    tenant.status = "released";
    tenant.move_out_date = body.move_out_date;
    state.rooms.find(room => room.number === tenant.room_number).status = "available";
    saveDemo(state);
    return tenant;
  }
  if (path === "/api/rent-charges" && method === "GET") {
    return state.charges.map(charge => {
      const tenant = state.tenants.find(item => item.id === charge.tenant_id);
      return { ...charge, tenant_name: tenant.full_name, room_number: tenant.room_number };
    });
  }
  if (path === "/api/rent-charges" && method === "POST") {
    const charge = { id: `charge-${Date.now()}`, ...body, status: "pending", mpesa_receipt: "" };
    state.charges.push(charge);
    saveDemo(state);
    return charge;
  }
  if (path.startsWith("/api/rent-charges/") && path.endsWith("/mpesa")) {
    const charge = state.charges.find(item => item.id === path.split("/")[3]);
    charge.status = "pending";
    saveDemo(state);
    return { submitted: true };
  }
  if (path === "/api/admin/notices" && method === "GET") return state.notices;
  if (path === "/api/admin/notices" && method === "POST") {
    const notice = { id: `notice-${Date.now()}`, ...body, created_at: new Date().toISOString() };
    state.notices.unshift(notice);
    saveDemo(state);
    return notice;
  }
  if (path === "/api/admin/messages") {
    return state.messages.map(message => {
      const tenant = state.tenants.find(item => item.id === message.tenant_id);
      return { ...message, tenant_name: tenant.full_name, room_number: tenant.room_number };
    });
  }
  if (path.startsWith("/api/admin/messages/") && path.endsWith("/resolve")) {
    state.messages.find(item => item.id === path.split("/")[4]).status = "resolved";
    saveDemo(state);
    return { resolved: true };
  }
  if (path === "/api/tenant/me") {
    const tenant = state.tenants.find(item => item.id === sessionStorage.getItem("amikas-tenant-id"));
    return {
      tenant: {
        id: tenant.id,
        full_name: tenant.full_name,
        room_number: tenant.room_number,
        phone: tenant.phone,
        rent_amount: tenant.rent_amount,
        status: tenant.status,
        move_in_date: tenant.move_in_date,
        terms_accepted_at: tenant.terms_accepted_at,
      },
      charges: state.charges.filter(charge => charge.tenant_id === tenant.id),
      notices: state.notices,
    };
  }
  if (path === "/api/tenant/messages" && method === "POST") {
    const tenant = state.tenants.find(item => item.id === sessionStorage.getItem("amikas-tenant-id"));
    const message = {
      id: `message-${Date.now()}`,
      tenant_id: tenant.id,
      ...body,
      status: "new",
      created_at: new Date().toISOString(),
    };
    state.messages.unshift(message);
    saveDemo(state);
    return { ...message, tenant_name: tenant.full_name, room_number: tenant.room_number };
  }
  if (path === "/api/tenant/terms/accept" && method === "POST") {
    const tenant = state.tenants.find(item => item.id === sessionStorage.getItem("amikas-tenant-id"));
    tenant.terms_accepted_at = new Date().toISOString();
    saveDemo(state);
    return { accepted: true, accepted_at: tenant.terms_accepted_at };
  }
  throw new Error("Preview action is not available.");
};

const api = async (path, options = {}) => {
  if (demoMode()) return demoApi(path, options);
  const token = sessionStorage.getItem("amikas-token");
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || "Request failed.");
  }
  return response.json();
};

const toast = (message) => {
  const element = document.querySelector("#toast");
  element.textContent = message;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 2600);
};

const renderTable = (container, columns, rows) => {
  container.innerHTML = rows.length ? `<table><thead><tr>${columns.map(([, label]) => `<th>${escapeHTML(label)}</th>`).join("")}</tr></thead><tbody>${rows.map(row =>
    `<tr>${columns.map(([key]) => `<td>${row[key] ?? ""}</td>`).join("")}</tr>`
  ).join("")}</tbody></table>` : '<div class="empty-state">Nothing to show yet.</div>';
};

const statusPill = (value) => `<span class="status-pill ${escapeHTML(value)}">${escapeHTML(value)}</span>`;

const showRole = (role) => {
  document.querySelectorAll(".role-button").forEach(button => button.classList.toggle("active", button.dataset.role === role));
  document.querySelector("#admin-login").hidden = role !== "admin";
  document.querySelector("#tenant-login").hidden = role !== "tenant";
  document.querySelector("#login-error").textContent = "";
};

document.querySelectorAll(".role-button").forEach(button => button.addEventListener("click", () => showRole(button.dataset.role)));
document.querySelector("#show-registration").addEventListener("click", () => {
  document.querySelector("#tenant-registration").hidden = !document.querySelector("#tenant-registration").hidden;
});

const enterAdmin = async () => {
  document.querySelector("#portal").hidden = true;
  document.querySelector("#admin-app").hidden = false;
  document.querySelector("#tenant-app").hidden = true;
  document.querySelector(".preview-label").hidden = !demoMode();
  await refreshAdmin();
};

const enterTenant = async () => {
  document.querySelector("#portal").hidden = true;
  document.querySelector("#admin-app").hidden = true;
  document.querySelector("#tenant-app").hidden = false;
  document.querySelector("#tenant-app .preview-label").hidden = !demoMode();
  await refreshTenant();
};

document.querySelector("#admin-login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    const response = await api("/api/auth/login", { method: "POST", body: JSON.stringify(data) });
    sessionStorage.setItem("amikas-token", response.access_token);
    sessionStorage.setItem("amikas-role", "admin");
    await enterAdmin();
    if (response.must_change_password) activateAdminView("admin-settings");
  } catch (error) {
    document.querySelector("#login-error").textContent = error.message;
  }
});

document.querySelector("#tenant-login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    const response = await api("/api/tenant/login", { method: "POST", body: JSON.stringify(data) });
    sessionStorage.setItem("amikas-token", response.access_token);
    sessionStorage.setItem("amikas-role", "tenant");
    await enterTenant();
    if (response.must_change_password) activateTenantView("tenant-settings");
  } catch (error) {
    document.querySelector("#login-error").textContent = error.message;
  }
});

document.querySelector("#tenant-registration").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    const response = await api("/api/tenant/register", { method: "POST", body: JSON.stringify(data) });
    sessionStorage.setItem("amikas-token", response.access_token);
    sessionStorage.setItem("amikas-role", "tenant");
    await enterTenant();
    if (response.must_change_password) activateTenantView("tenant-settings");
  } catch (error) {
    document.querySelector("#login-error").textContent = error.message;
  }
});

document.querySelectorAll(".logout").forEach(button => button.addEventListener("click", () => {
  ["amikas-token", "amikas-role", "amikas-demo", "amikas-tenant-id"].forEach(key => sessionStorage.removeItem(key));
  location.reload();
}));

const activateAdminView = (view) => {
  document.querySelectorAll(".admin-tab").forEach(tab => tab.classList.toggle("active", tab.dataset.view === view));
  document.querySelectorAll(".admin-view").forEach(section => section.hidden = section.id !== view);
  document.querySelector("#admin-page-title").textContent = document.querySelector(`.admin-tab[data-view="${view}"]`).textContent.replace(/\d+$/, "").trim();
};

document.querySelectorAll(".admin-tab").forEach(tab => tab.addEventListener("click", () => activateAdminView(tab.dataset.view)));
document.querySelectorAll("[data-go]").forEach(button => button.addEventListener("click", () => activateAdminView(button.dataset.go)));

const activateTenantView = (view) => {
  document.querySelectorAll(".tenant-tab").forEach(tab => tab.classList.toggle("active", tab.dataset.view === view));
  document.querySelectorAll(".tenant-view").forEach(section => section.hidden = section.id !== view);
  document.querySelector("#tenant-page-title").textContent = document.querySelector(`.tenant-tab[data-view="${view}"]`).textContent;
};

document.querySelectorAll(".tenant-tab").forEach(tab => tab.addEventListener("click", () => activateTenantView(tab.dataset.view)));

const loadAdminDashboard = async () => {
  const data = await api("/api/dashboard");
  document.querySelector("#admin-metrics").innerHTML = [
    ["Total rooms", data.total_rooms, ""],
    ["Available rooms", data.available_rooms, "green"],
    ["Occupied rooms", data.occupied_rooms, ""],
    ["Active tenants", data.active_tenants, ""],
    ["Outstanding rent", `KES ${data.outstanding_amount.toLocaleString()}`, "red"],
    ["Overdue charges", data.overdue_charges, "red"],
  ].map(([label, value, color]) => `<article class="metric ${color}"><span>${escapeHTML(label)}</span><strong>${escapeHTML(value)}</strong></article>`).join("");
};

const loadAdminRooms = async () => {
  const rooms = await api("/api/rooms");
  const filter = document.querySelector("#room-filter").value;
  const visible = filter === "all" ? rooms : rooms.filter(room => room.status === filter);
  document.querySelector("#room-grid").innerHTML = visible.map(room =>
    `<article class="room ${escapeHTML(room.status)}"><strong>Room ${escapeHTML(room.number)}</strong><p>${escapeHTML(room.status)}</p><p>KES ${Number(room.rent_amount).toLocaleString()}</p></article>`
  ).join("");
  document.querySelector('[name="room_number"]').innerHTML = rooms
    .filter(room => room.status === "available")
    .map(room => `<option>${escapeHTML(room.number)}</option>`).join("");
};

const loadAdminTenants = async () => {
  const tenants = await api("/api/tenants");
  renderTable(document.querySelector("#tenant-list"), [
    ["full_name", "Tenant"], ["room_number", "Room"], ["phone", "Phone"],
    ["status", "Status"], ["approval", "Account approval"], ["terms", "Rules"], ["action", "Action"],
  ], tenants.map(tenant => ({
    full_name: escapeHTML(tenant.full_name),
    room_number: escapeHTML(tenant.room_number),
    phone: escapeHTML(tenant.phone),
    status: statusPill(tenant.status),
    approval: statusPill(tenant.account_approved ? "approved" : "waiting"),
    terms: statusPill(tenant.terms_accepted_at ? "accepted" : "pending"),
    action: tenant.status === "active"
      ? `${tenant.account_approved ? "" : `<button class="approve" data-approve="${tenant.id}">Approve account</button>`}<button class="release" data-release="${tenant.id}">Release</button>`
      : "Released",
  })));
  document.querySelector('[name="tenant_id"]').innerHTML = tenants
    .filter(tenant => tenant.status === "active")
    .map(tenant => `<option value="${tenant.id}">${escapeHTML(tenant.full_name)} — Room ${escapeHTML(tenant.room_number)}</option>`).join("");
  document.querySelector("#recent-tenants").innerHTML = tenants.slice(0, 5).map(tenant =>
    `<div class="list-row"><strong>${escapeHTML(tenant.full_name)}</strong><span>Room ${escapeHTML(tenant.room_number)}</span><small>${tenant.account_approved ? "Approved" : "Approval needed"}</small></div>`
  ).join("");
};

const loadAdminCharges = async () => {
  const charges = await api("/api/rent-charges");
  renderTable(document.querySelector("#charge-list"), [
    ["tenant_name", "Tenant"], ["room_number", "Room"], ["period", "Period"],
    ["amount", "Amount"], ["due_date", "Due"], ["status", "Status"], ["action", "Action"],
  ], charges.map(charge => ({
    tenant_name: escapeHTML(charge.tenant_name),
    room_number: escapeHTML(charge.room_number),
    period: escapeHTML(charge.period),
    amount: `KES ${Number(charge.amount).toLocaleString()}`,
    due_date: escapeHTML(charge.due_date),
    status: statusPill(charge.status),
    action: charge.status === "paid"
      ? escapeHTML(charge.mpesa_receipt || "Paid")
      : `<button class="mpesa" data-charge="${charge.id}">Send M-Pesa prompt</button>`,
  })));
};

const loadAdminMessages = async () => {
  const messages = await api("/api/admin/messages");
  document.querySelector("#message-count").textContent = messages.filter(message => message.status === "new").length;
  document.querySelector("#message-list").innerHTML = messages.length ? messages.map(message =>
    `<article class="message-card ${escapeHTML(message.kind)}">
      <header><div><small>${escapeHTML(message.kind)} · Room ${escapeHTML(message.room_number)}</small><h3>${escapeHTML(message.subject)}</h3></div><span>${statusPill(message.status)}</span></header>
      <p>${escapeHTML(message.message)}</p>
      <small>From ${escapeHTML(message.tenant_name)} · ${new Date(message.created_at).toLocaleDateString()}</small>
      ${message.status === "new" ? `<button class="resolve" data-resolve="${message.id}">Mark resolved</button>` : ""}
    </article>`
  ).join("") : '<div class="empty-state">No tenant messages yet.</div>';
  document.querySelector("#recent-messages").innerHTML = messages.slice(0, 3).map(message =>
    `<div class="list-row"><strong>${escapeHTML(message.subject)}</strong><span>Room ${escapeHTML(message.room_number)}</span><small>${escapeHTML(message.kind)}</small></div>`
  ).join("") || '<div class="empty-state">No messages yet.</div>';
};

const loadAdminNotices = async () => {
  const notices = await api("/api/admin/notices");
  document.querySelector("#notice-list").innerHTML = notices.length ? notices.map(notice =>
    `<article class="notice-card"><header><div><small>${escapeHTML(notice.audience)}</small><h3>${escapeHTML(notice.title)}</h3></div><small>${new Date(notice.created_at).toLocaleDateString()}</small></header><p>${escapeHTML(notice.body)}</p></article>`
  ).join("") : '<div class="empty-state">No notices published yet.</div>';
};

const refreshAdmin = async () => {
  await Promise.all([
    loadAdminDashboard(),
    loadAdminRooms(),
    loadAdminTenants(),
    loadAdminCharges(),
    loadAdminMessages(),
    loadAdminNotices(),
    loadAdminAccounts(),
  ]);
};

const loadAdminAccounts = async () => {
  const accounts = await api("/api/admin/accounts");
  document.querySelector("#admin-account-list").innerHTML = accounts.length
    ? accounts.map(account => `
      <div class="list-row">
        <strong>${escapeHTML(account.display_name)}</strong>
        <span>@${escapeHTML(account.username)} · ${account.is_primary ? "Primary admin" : "Administrator"}</span>
        <small>${account.password_changed ? "Password changed" : "Default password"}</small>
      </div>
    `).join("")
    : '<div class="empty-state">No administrator accounts.</div>';
};

document.querySelector("#admin-password-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    await api("/api/admin/password/change", { method: "POST", body: JSON.stringify(data) });
    event.target.reset();
    await loadAdminAccounts();
    toast("Admin password changed");
  } catch (error) { toast(error.message); }
});

document.querySelector("#add-admin-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    await api("/api/admin/accounts", { method: "POST", body: JSON.stringify(data) });
    event.target.reset();
    await loadAdminAccounts();
    toast("Administrator account created");
  } catch (error) { toast(error.message); }
});

document.querySelector("#room-filter").addEventListener("change", loadAdminRooms);
document.querySelector("#show-admit").addEventListener("click", () => {
  document.querySelector("#tenant-form").hidden = !document.querySelector("#tenant-form").hidden;
});
document.querySelector("#show-charge").addEventListener("click", () => {
  document.querySelector("#rent-form").hidden = !document.querySelector("#rent-form").hidden;
});

document.querySelector("#tenant-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.target;
  const data = Object.fromEntries(new FormData(form));
  data.rent_amount = Number(data.rent_amount);
  data.terms_accepted = form.terms_accepted.checked;
  try {
    await api("/api/tenants", { method: "POST", body: JSON.stringify(data) });
    form.reset();
    await refreshAdmin();
    toast("Tenant admitted. Account approval is pending.");
  } catch (error) { toast(error.message); }
});

document.querySelector("#rent-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  data.amount = Number(data.amount);
  try {
    await api("/api/rent-charges", { method: "POST", body: JSON.stringify(data) });
    event.target.reset();
    await refreshAdmin();
    toast("Rent charge created");
  } catch (error) { toast(error.message); }
});

document.querySelector("#notice-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    await api("/api/admin/notices", { method: "POST", body: JSON.stringify(data) });
    event.target.reset();
    await loadAdminNotices();
    toast("Notice published to tenants");
  } catch (error) { toast(error.message); }
});

document.querySelector("#tenant-list").addEventListener("click", async event => {
  const approve = event.target.closest("[data-approve]");
  const release = event.target.closest("[data-release]");
  try {
    if (approve) {
      await api(`/api/admin/tenants/${approve.dataset.approve}/approve`, { method: "POST" });
      await refreshAdmin();
      toast("Tenant account approved");
    }
    if (release) {
      const move_out_date = prompt("Move-out date (YYYY-MM-DD)", new Date().toISOString().slice(0, 10));
      if (!move_out_date) return;
      await api(`/api/tenants/${release.dataset.release}/release`, { method: "POST", body: JSON.stringify({ move_out_date }) });
      await refreshAdmin();
      toast("Tenant released");
    }
  } catch (error) { toast(error.message); }
});

document.querySelector("#charge-list").addEventListener("click", async event => {
  const button = event.target.closest(".mpesa");
  if (!button) return;
  try {
    await api(`/api/rent-charges/${button.dataset.charge}/mpesa`, { method: "POST" });
    toast("M-Pesa prompt sent");
  } catch (error) { toast(error.message); }
});

document.querySelector("#message-list").addEventListener("click", async event => {
  const button = event.target.closest("[data-resolve]");
  if (!button) return;
  try {
    await api(`/api/admin/messages/${button.dataset.resolve}/resolve`, { method: "POST" });
    await loadAdminMessages();
    toast("Message marked resolved");
  } catch (error) { toast(error.message); }
});

const refreshTenant = async () => {
  const data = await api("/api/tenant/me");
  const tenant = data.tenant;
  document.querySelector("#tenant-chip-name").textContent = tenant.full_name;
  document.querySelector("#tenant-chip-room").textContent = `Room ${tenant.room_number}`;
  document.querySelector("#tenant-avatar").textContent = tenant.full_name.charAt(0);
  document.querySelector("#tenant-welcome").innerHTML = `
    <div><p>YOUR HOSTEL ACCOUNT</p><h2>Welcome home, ${escapeHTML(tenant.full_name.split(" ")[0])}.</h2>
    <span>Room ${escapeHTML(tenant.room_number)} · Monthly rent KES ${Number(tenant.rent_amount).toLocaleString()}</span>
    <div class="room-badge">${escapeHTML(tenant.status)} resident</div></div>`;
  const unpaid = data.charges.filter(charge => charge.status !== "paid");
  document.querySelector("#tenant-summary").innerHTML = [
    ["Room", tenant.room_number, ""],
    ["Outstanding rent", `KES ${unpaid.reduce((sum, charge) => sum + charge.amount, 0).toLocaleString()}`, "red"],
    ["Open charges", unpaid.length, ""],
  ].map(([label, value, color]) => `<article class="metric ${color}"><span>${escapeHTML(label)}</span><strong>${escapeHTML(value)}</strong></article>`).join("");
  document.querySelector("#tenant-latest-notice").innerHTML = data.notices.length
    ? `<div class="notice-card"><small>Latest notice</small><h3>${escapeHTML(data.notices[0].title)}</h3><p>${escapeHTML(data.notices[0].body)}</p></div>`
    : '<div class="empty-state">No notices from management.</div>';
  renderTable(document.querySelector("#tenant-rent-list"), [
    ["period", "Period"], ["amount", "Amount"], ["due_date", "Due date"], ["status", "Status"], ["receipt", "Receipt"],
  ], data.charges.map(charge => ({
    period: escapeHTML(charge.period),
    amount: `KES ${Number(charge.amount).toLocaleString()}`,
    due_date: escapeHTML(charge.due_date),
    status: statusPill(charge.status),
    receipt: escapeHTML(charge.mpesa_receipt || "—"),
  })));
  document.querySelector("#tenant-notice-list").innerHTML = data.notices.length
    ? data.notices.map(notice => `<article class="notice-card"><header><div><small>${escapeHTML(notice.audience)}</small><h3>${escapeHTML(notice.title)}</h3></div><small>${new Date(notice.created_at).toLocaleDateString()}</small></header><p>${escapeHTML(notice.body)}</p></article>`).join("")
    : '<div class="empty-state">No notices from management.</div>';
  const rulesStatus = document.querySelector("#rules-status");
  const rulesForm = document.querySelector("#rules-form");
  const rulesAccepted = Boolean(tenant.terms_accepted_at);
  rulesStatus.innerHTML = rulesAccepted
    ? '<span class="status-pill approved">Rules accepted</span>'
    : '<span class="status-pill waiting">Acceptance required</span>';
  rulesForm.querySelectorAll("input[type=checkbox]").forEach(input => {
    input.disabled = rulesAccepted;
    input.checked = rulesAccepted;
  });
  rulesForm.querySelector('button[type="submit"]').disabled = rulesAccepted;
};

document.querySelector("#rules-form").addEventListener("submit", async event => {
  event.preventDefault();
  const checkboxes = [...event.target.querySelectorAll('input[type="checkbox"]')];
  if (!checkboxes.every(input => input.checked)) {
    toast("Please accept every rule.");
    return;
  }
  try {
    await api("/api/tenant/terms/accept", { method: "POST" });
    await refreshTenant();
    toast("Rules and regulations accepted");
  } catch (error) {
    toast(error.message);
  }
});

document.querySelector("#feedback-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    await api("/api/tenant/messages", { method: "POST", body: JSON.stringify(data) });
    event.target.reset();
    toast("Message sent to Amikas management");
  } catch (error) { toast(error.message); }
});

document.querySelector("#tenant-password-form").addEventListener("submit", async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  try {
    await api("/api/tenant/password/change", { method: "POST", body: JSON.stringify(data) });
    event.target.reset();
    await refreshTenant();
    toast("Tenant password changed");
  } catch (error) { toast(error.message); }
});

const restoreSession = async () => {
  const role = sessionStorage.getItem("amikas-role");
  if (!sessionStorage.getItem("amikas-token") || !role) return;
  if (role === "admin") await enterAdmin();
  if (role === "tenant") await enterTenant();
};

restoreSession().catch(() => {
  ["amikas-token", "amikas-role", "amikas-demo", "amikas-tenant-id"].forEach(key => sessionStorage.removeItem(key));
  location.reload();
});
