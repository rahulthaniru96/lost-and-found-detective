"use strict";
// Every string from the API or the user goes in through h() (text nodes / setAttribute), never markup strings.

const main = document.getElementById("main");
const statusBox = document.getElementById("status");
const alertBox = document.getElementById("alert");
const KEY = "lf_reports"; // [{id, token, kind, label}] kept in this browser only, sent only to this origin

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "on") for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat().filter((x) => x != null && x !== false));
  return el;
}

const say = (msg) => { alertBox.textContent = ""; statusBox.textContent = msg; };
const fail = (msg) => { statusBox.textContent = ""; alertBox.textContent = msg; };
const clearMsgs = () => { statusBox.textContent = ""; alertBox.textContent = ""; };
const when = (iso) => new Date(iso).toLocaleString();

// ---- saved reports -------------------------------------------------------------------------
function mine() {
  try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch { return []; }
}
const saved = (id) => mine().find((r) => r.id === id);
const remember = (r) => localStorage.setItem(KEY, JSON.stringify([...mine().filter((x) => x.id !== r.id), r]));
const forget = (id) => localStorage.setItem(KEY, JSON.stringify(mine().filter((r) => r.id !== id)));

// ---- API -----------------------------------------------------------------------------------
class ApiError extends Error {
  constructor(status, message, aborted = false) { super(message); this.status = status; this.aborted = aborted; }
}
let routeAbort = new AbortController(); // reads of a page we already left are cancelled, so they cannot repaint over the new page
const FRIENDLY = {
  404: "Not found, or this report is not yours on this device.",
  422: "Some details were not accepted. Please check the form.",
  423: "Verification is locked for this match.",
  429: "Too many requests. Wait a minute and try again.",
};

async function api(path, { method = "GET", token, json, body } = {}) {
  const headers = {};
  if (token) headers["X-Manage-Token"] = token;
  if (json) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch(path, { method, headers, body: json ? JSON.stringify(json) : body, signal: method === "GET" ? routeAbort.signal : undefined });
  } catch (e) {
    if (e.name === "AbortError") throw new ApiError(0, "", true);
    throw new ApiError(0, "Network problem. Check your connection and try again.");
  }
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* non-JSON error body */ }
  if (!res.ok) {
    const own = res.status === 409 && typeof data?.detail === "string" ? data.detail : null; // server texts are generic
    throw new ApiError(res.status, own || FRIENDLY[res.status] || "Something went wrong. Please try again.");
  }
  return data;
}

// ---- shared pieces -------------------------------------------------------------------------
const sampleBadge = (item) => (item.is_sample ? h("span", { class: "badge" }, "SAMPLE") : null);
const kindWord = (k) => (k === "lost" ? "Lost" : "Found");

function photo(item) {
  if (item.attributes?.contains_pii) {
    return h("p", { class: "notice" }, "This photo may show personal information, so it is routed to the office instead of being shown here.");
  }
  const label = item.is_sample ? `Generated sample image of ${item.title}` : `Photo of ${item.title}`;
  const img = h("img", { class: "photo", src: `/api/items/${item.id}/image`, alt: label, width: 320 });
  img.addEventListener("error", () => img.replaceWith(h("p", { class: "meta" }, "No photo for this item.")));
  return img;
}

function card(item) {
  return h("li", { class: "card" },
    h("h2", {}, h("a", { href: `#/item/${item.id}` }, item.title)), " ", sampleBadge(item),
    h("p", { class: "meta" }, `${kindWord(item.kind)} · ${item.location_text || "place not given"} · ${when(item.event_time)} · status: ${item.status}`),
  );
}

function page(title, ...kids) {
  document.title = `${title} · Lost & Found Matcher`;
  const heading = h("h1", { tabindex: "-1" }, title);
  main.replaceChildren(heading, ...kids.flat().filter((k) => k != null && k !== false));
  heading.focus();
}

const field = (id, label, control, hint) =>
  h("div", {}, h("label", { for: id }, label, hint ? h("span", { class: "hint" }, hint) : null), control);

// ---- views ---------------------------------------------------------------------------------
async function browse() {
  const items = await api("/api/items");
  const q = h("input", { type: "search", id: "q" });
  const kind = h("select", { id: "kind" }, h("option", { value: "" }, "Lost and found"),
    h("option", { value: "lost" }, "Lost only"), h("option", { value: "found" }, "Found only"));
  const list = h("ul", { class: "cards", "aria-label": "Items" });
  const draw = () => {
    const needle = q.value.trim().toLowerCase();
    const shown = items.filter((i) => (!kind.value || i.kind === kind.value) &&
      (!needle || `${i.title} ${i.description} ${i.location_text}`.toLowerCase().includes(needle)));
    list.replaceChildren(...(shown.length ? shown.map(card) : [h("li", {}, "No items match.")]));
    say(`${shown.length} item${shown.length === 1 ? "" : "s"} shown`);
  };
  q.addEventListener("input", draw);
  kind.addEventListener("change", draw);
  page("Browse items", field("q", "Search by words", q), field("kind", "Show", kind), list);
  draw();
}

async function itemDetail(id) {
  const item = await api(`/api/items/${id}`);
  const own = saved(id);
  const facts = Object.entries(item.attributes || {})
    .filter(([k, v]) => k !== "contains_pii" && (typeof v === "string" || Array.isArray(v)) && v.length)
    .map(([k, v]) => [k.replaceAll("_", " "), [].concat(v).join(", ")]);
  const actions = own ? [
    h("a", { class: "button", href: `#/matches/${id}` }, "Find matches"),
    h("a", { class: "button secondary", href: `#/notes/${id}` }, "Notifications"),
    deleteButton(id),
  ] : [h("p", { class: "meta" }, "Reported this item? Open it on the device where you filed the report to manage it.")];
  page(item.title,
    sampleBadge(item), photo(item),
    h("p", { class: "meta" }, `${kindWord(item.kind)} · ${item.location_text || "place not given"} · ${when(item.event_time)} · status: ${item.status}`),
    h("p", {}, item.description),
    facts.length ? h("dl", {}, facts.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])) : null,
    ...actions);
}

function deleteButton(id) {
  const btn = h("button", { type: "button", class: "secondary" }, "Delete this report");
  let armed = false;
  btn.addEventListener("click", async () => {
    if (!armed) { armed = true; btn.textContent = "Really delete? Press again to confirm"; return; }
    try {
      await api(`/api/items/${id}`, { method: "DELETE", token: saved(id).token });
      forget(id);
      location.hash = "#/mine";
      setTimeout(() => say("Report deleted, with its matches and notifications."), 100); // after route() clears messages
    } catch (e) { fail(e.message); }
  });
  return btn;
}

async function shrink(file) {
  if (file.size > 15 * 1024 * 1024) throw new Error("That image is larger than 15 MB.");
  let bmp;
  try { bmp = await createImageBitmap(file); } catch { throw new Error("That file is not a readable image."); }
  const scale = Math.min(1, 1024 / Math.max(bmp.width, bmp.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bmp.width * scale);
  canvas.height = Math.round(bmp.height * scale);
  canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
  return new Promise((ok) => canvas.toBlob(ok, "image/jpeg", 0.85)); // re-encoding also drops EXIF/GPS
}

function reportForm() {
  const radio = (v, text, checked) => h("label", {}, h("input", { type: "radio", name: "kind", value: v, checked }), ` ${text}`);
  const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const form = h("form", {},
    h("fieldset", {}, h("legend", {}, "What happened?"), radio("lost", "I lost something", true), radio("found", "I found something", false)),
    field("description", "Describe the item", h("textarea", { id: "description", name: "description", rows: 4, minlength: 10, maxlength: 1000, required: true }),
      "10 to 1000 characters: colour, brand, size, where exactly."),
    field("location_text", "Where (area or building, not a full address)", h("input", { type: "text", id: "location_text", name: "location_text", minlength: 2, maxlength: 120, required: true })),
    field("event_time", "When", h("input", { type: "datetime-local", id: "event_time", name: "event_time", max: now, value: now, required: true })),
    field("hidden_details", "Private detail (optional)", h("textarea", { id: "hidden_details", name: "hidden_details", rows: 2, maxlength: 500 }),
      "Something only the real owner would know, such as a sticker, scratch or what is inside. It is never shown to anyone; it is used to check ownership."),
    field("contact_email", "Contact email (optional)", h("input", { type: "email", id: "contact_email", name: "contact_email", maxlength: 254, autocomplete: "email" }),
      "Shown to the other person only after ownership is verified."),
    field("image", "Photo (optional)", h("input", { type: "file", id: "image", name: "image", accept: "image/*" }),
      "Resized in your browser before upload. Location data in the photo is removed."),
    h("p", { class: "notice" }, "Privacy: we store what you enter here, and the photo, to match items and check ownership. Contact details stay hidden until ownership is verified. Reports are deleted after the retention period (30 days by default) or whenever you delete them."),
    h("button", { type: "submit" }, "Submit report"),
  );
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const data = new FormData(form);
    const kind = data.get("kind");
    const body = new FormData();
    body.set("kind", kind);
    for (const k of ["description", "location_text", "hidden_details", "contact_email"]) if (data.get(k)?.trim()) body.set(k, data.get(k).trim());
    body.set("event_time", new Date(data.get("event_time")).toISOString());
    const button = form.querySelector("button");
    button.disabled = true;
    say("Saving. The description is read by AI, so this can take up to 30 seconds.");
    try {
      const file = data.get("image");
      if (file && file.size) body.set("image", await shrink(file), "photo.jpg");
      const made = await api("/api/items", { method: "POST", body });
      remember({ id: made.id, token: made.manage_token, kind, label: data.get("description").trim().slice(0, 60) });
      reportDone(made, kind);
    } catch (e) { fail(e.message); button.disabled = false; }
  });
  page("Report a lost or found item", form);
}

function reportDone(made, kind) {
  const next = kind === "found" ? "Next: report the matching lost item, or find matches for this one." : "Next: find matches for this report.";
  page("Report saved",
    h("p", {}, next),
    h("p", { class: "notice" }, "Your private key is saved in this browser only. Keep this device and browser to manage the report; it is not shown again:"),
    h("p", {}, h("code", {}, made.manage_token)),
    h("a", { class: "button", href: `#/matches/${made.id}` }, "Find matches"),
    h("a", { class: "button secondary", href: `#/item/${made.id}` }, "View report"),
    h("a", { class: "button secondary", href: "#/report" }, "Report another"));
  say("Report saved.");
}

async function myReports() {
  const rows = mine();
  const live = await Promise.all(rows.map((r) => api(`/api/items/${r.id}`).catch((e) => { if (e.aborted) throw e; return null; })));
  page("My reports",
    h("p", { class: "meta" }, "Reports you filed in this browser. Their private keys never leave this device except to this site."),
    h("ul", { class: "cards" }, rows.length ? rows.map((r, i) => h("li", { class: "card" },
      h("h2", {}, `${kindWord(r.kind)}: ${r.label}`),
      h("p", { class: "meta" }, live[i]
        ? `${kindWord(live[i].kind)} · status: ${live[i].status} · reported ${when(live[i].created_at)}`
        : `${kindWord(r.kind)} · no longer on the server (expired or deleted)`),
      h("a", { href: `#/item/${r.id}` }, "View"), " · ", h("a", { href: `#/matches/${r.id}` }, "Matches"), " · ", h("a", { href: `#/notes/${r.id}` }, "Notifications"),
    )) : [h("li", {}, "No reports yet. ", h("a", { href: "#/report" }, "Report an item"), ".")]));
}

const BAND = {
  high: "Strong match: one item clearly stands out.",
  medium: "Possible match: worth a look, but not certain.",
  low: "No convincing match yet. New reports are checked each time you open this page.",
};
const LIKELY = { matched: "Likely match", possible: "Possible match" };
const STATE = { possible: "Possible match", matched: "Likely match", verified: "Ownership verified", rejected: "Verification locked", returned: "Returned to owner" };

async function matches(id) {
  const own = saved(id);
  if (!own) return page("Matches", h("p", {}, "This report is not saved in this browser, so its matches cannot be shown."));
  say("Looking for matches. This can take up to a minute.");
  const res = await api(`/api/items/${id}/matches`, { token: own.token });
  const claimant = own.kind === "lost";
  const open = res.candidates.map((c) => h("li", { class: "card" },
    h("h3", {}, c.title), h("p", { class: "meta" }, `${LIKELY[c.status]} · ${c.location_text || "place not given"} · ${when(c.event_time)}`),
    c.pii_withheld ? h("p", { class: "notice" }, "Details withheld: this item may contain personal data and is routed to the office.") : null,
    c.reasons.length ? h("ul", {}, c.reasons.map((r) => h("li", {}, r))) : null,
    c.distinguishing_differences.length ? h("p", { class: "meta" }, "Differences: " + c.distinguishing_differences.map((d) => d.detail).join("; ")) : null,
    caseAction(own, c.match_id, c.state, claimant)));
  const closed = res.cases.filter((c) => !res.candidates.some((x) => x.match_id === c.match_id)).map((c) => h("li", { class: "card" },
    h("h3", {}, STATE[c.state] || c.state), h("a", { href: `#/item/${c.other_item_id}` }, "View the other item"), " ",
    caseAction(own, c.match_id, c.state, claimant)));
  page("Matches",
    h("p", { class: "notice" }, BAND[res.band]),
    res.decision === "twin_alert" && res.question ? h("p", { class: "notice twin" }, h("strong", {}, "Two items look alike. Check this: "), res.question) : null,
    res.note ? h("p", { class: "meta" }, res.note) : null,
    h("ul", { class: "cards", "aria-label": "Candidates" }, open, closed));
  say(res.candidates.length ? `${res.candidates.length} candidate${res.candidates.length === 1 ? "" : "s"} found.` : "No candidates yet.");
}

function caseAction(own, matchId, state, claimant) {
  if (!matchId) return null;
  const link = (path, text) => h("a", { class: "button", href: `#/${path}/${matchId}/${own.id}` }, text);
  if (state === "verified" || state === "returned") return link("handoff", state === "returned" ? "View pickup details" : "Pickup details");
  if (state === "rejected") return h("p", { class: "meta" }, "Verification is locked for this match.");
  return claimant ? link("verify", "Verify that this is mine") : h("p", { class: "meta" }, "Waiting for the owner to verify. You will see pickup details once they do.");
}

async function verify(matchId, itemId) {
  const own = saved(itemId);
  if (!own) return page("Verify ownership", h("p", {}, "Open this from the report you filed in this browser."));
  const start = await api(`/api/matches/${matchId}/verification/start`, { method: "POST", token: own.token });
  const inputs = start.questions.map((q, i) => field(`a${i}`, q, h("input", { type: "text", id: `a${i}`, maxlength: 300, required: true, autocomplete: "off" })));
  const left = h("p", { class: "meta" }, `Attempts left: ${start.attempts_left}`);
  const form = h("form", {}, ...inputs, left, h("button", { type: "submit" }, "Check my answers"));
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const answers = inputs.map((_, i) => form.querySelector(`#a${i}`).value.trim());
    const button = form.querySelector("button");
    button.disabled = true;
    say("Checking your answers…");
    try {
      const r = await api(`/api/matches/${matchId}/verification/answer`, { method: "POST", token: own.token, json: { answers } });
      if (r.passed) {
        say("Ownership verified. Pickup details are now available.");
        return page("Ownership verified", h("p", {}, "Thank you. You can now see how to collect your item."), h("a", { class: "button", href: `#/handoff/${matchId}/${itemId}` }, "Pickup details"));
      }
      left.textContent = `Attempts left: ${r.attempts_left}`;
      fail(r.attempts_left ? `Those answers did not verify ownership. Attempts left: ${r.attempts_left}.` : "Those answers did not verify ownership, and this match is now locked.");
      if (r.attempts_left) button.disabled = false;
    } catch (e) { fail(e.message); button.disabled = e.status === 423; }
  });
  page("Verify ownership", h("p", {}, "Answer these questions about the item. Only the real owner should be able to."), form);
}

async function handoff(matchId, itemId) {
  const own = saved(itemId);
  if (!own) return page("Pickup details", h("p", {}, "Open this from the report you filed in this browser."));
  let res;
  try { res = await api(`/api/matches/${matchId}/handoff`, { token: own.token }); } catch (e) {
    return page("Pickup details", h("p", { class: "notice" }, e.status === 403 ? "Pickup and contact details unlock after ownership is verified." : e.message));
  }
  const rows = [["Where to collect", res.pickup_location || "Not given"], ["Contact the other person", res.other_party_contact || "They gave no contact email"], ["Handover code (same on both sides)", res.handoff_code], ["Status", h("span", { id: "state" }, STATE[res.state] || res.state)]];
  const markable = own.kind === "found" && res.state === "verified";
  const done = markable ? h("button", { type: "button", id: "return" }, "Mark as returned") : null;
  page("Pickup details", h("dl", {}, rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])), done,
    own.kind === "lost" && res.state === "verified" ? h("p", { class: "meta" }, "The finder marks the item returned after the handover.") : null);
  done?.addEventListener("click", async () => {
    done.disabled = true;
    try {
      await api(`/api/matches/${matchId}/confirm-return`, { method: "POST", token: own.token });
      document.getElementById("state").textContent = STATE.returned; // no re-fetch: the page must change even if a read lags
      done.textContent = "Marked as returned";
      say("Marked as returned. Thank you.");
    } catch (e) { fail(e.message || "Could not mark this as returned. Please try again."); done.disabled = false; }
  });
}

async function notes(id) {
  const own = saved(id);
  if (!own) return page("Notifications", h("p", {}, "This report is not saved in this browser."));
  const list = await api(`/api/items/${id}/notifications`, { token: own.token });
  page("Notifications", h("ul", { class: "cards", "aria-label": "Notifications" }, list.length
    ? list.map((n) => h("li", { class: "card" }, h("p", {}, n.message), h("p", { class: "meta" }, when(n.created_at))))
    : [h("li", {}, "No notifications yet.")]));
}

function privacy() {
  page("Privacy and terms",
    h("p", { class: "notice" }, "This is a demo, not a real recovery service. It cannot guarantee that any item is found or returned. Sample items are fake."),
    h("h2", {}, "What we store and why"),
    h("p", {}, "Your description, approximate place, time, optional photo, optional private detail and optional contact email. They are used to match items and to check ownership. Photos are re-encoded so location data is removed."),
    h("h2", {}, "Who sees it"),
    h("p", {}, "Descriptions, places and photos are public. Your private detail, contact email and private key are never shown publicly. Contact details are shared only with the other party after ownership is verified."),
    h("h2", {}, "How long"),
    h("p", {}, "Reports expire after the retention period (30 days by default). You can delete a report, with its matches and notifications, at any time from its page on the device where you filed it."),
    h("h2", {}, "Trackers"),
    h("p", {}, "None: no analytics, no cookies, no external fonts or scripts. The private key is kept in this browser's local storage and sent only to this site."));
}

// ---- router --------------------------------------------------------------------------------
const ROUTES = [
  [/^#\/?$/, browse], [/^#\/report$/, reportForm], [/^#\/mine$/, myReports], [/^#\/privacy$/, privacy],
  [/^#\/item\/([\w-]+)$/, itemDetail], [/^#\/matches\/([\w-]+)$/, matches], [/^#\/notes\/([\w-]+)$/, notes],
  [/^#\/verify\/([\w-]+)\/([\w-]+)$/, verify], [/^#\/handoff\/([\w-]+)\/([\w-]+)$/, handoff],
];

async function route() {
  const hash = location.hash || "#/";
  const hit = ROUTES.map(([re, fn]) => [re.exec(hash), fn]).find(([m]) => m);
  if (!hit) return page("Page not found", h("a", { href: "#/" }, "Back to browse"));
  clearMsgs();
  routeAbort.abort();
  routeAbort = new AbortController();
  try { await hit[1](...hit[0].slice(1)); } catch (e) {
    if (e.aborted) return;
    page("Something went wrong", h("p", {}, e instanceof ApiError ? e.message : "Something went wrong. Please try again."), h("a", { href: "#/" }, "Back to browse"));
    fail(e instanceof ApiError ? e.message : "Something went wrong.");
  }
}

window.addEventListener("hashchange", route);
// Clicking a link to the page you are already on (e.g. "Report another" after saving) fires no hashchange.
document.addEventListener("click", (ev) => {
  const link = ev.target.closest("a[href^='#/']");
  if (link && link.getAttribute("href") === location.hash) route();
});
route();
