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

let sayTimer = 0;
const say = (msg) => {
  alertBox.textContent = "";
  statusBox.textContent = msg;
  clearTimeout(sayTimer); // the toast would cover content on small screens; it has been announced by then
  sayTimer = setTimeout(() => { if (statusBox.textContent === msg) statusBox.textContent = ""; }, 6000);
};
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
const kindBadge = (k) => h("span", { class: `badge ${k === "lost" ? "lost" : "found"}` }, k === "lost" ? "LOST" : "FOUND");
const caseNo = (id) => `Case ${id.replaceAll("-", "").slice(0, 6).toUpperCase()}`;
// Screen readers get the final text at once; the aria-hidden copy is what fx.js animates.
const decode = (text, cls) => h("span", { class: cls }, h("span", { class: "sr-only" }, text), h("span", { "aria-hidden": "true", "data-scramble": text }, text));
const counted = (n) => h("strong", {}, h("span", { class: "sr-only" }, String(n)), h("span", { "aria-hidden": "true", "data-count": n }, String(n)));

const noPhoto = () => h("p", { class: "no-photo mono" }, "No photo");

function photo(item) {
  if (item.is_sample) return noPhoto(); // sample images are generated placeholders: shown as plain text
  if (item.attributes?.contains_pii) {
    return h("p", { class: "notice" }, "This photo may show personal information, so it is routed to the office instead of being shown here.");
  }
  const label = `Photo of ${item.title}`;
  const img = h("img", { class: "photo", src: `/api/items/${item.id}/image`, alt: label, loading: "lazy", width: 640, height: 480 });
  img.addEventListener("error", () => img.replaceWith(noPhoto()));
  return img;
}

function thumb(item) {
  if (item.is_sample) return noPhoto();
  if (item.attributes?.contains_pii) return h("p", { class: "thumb-none" }, "Photo routed to the office: it may show personal data.");
  const label = `Photo of ${item.title}`;
  const img = h("img", { class: "thumb", src: `/api/items/${item.id}/image`, alt: label, loading: "lazy", width: 400, height: 300 });
  img.addEventListener("error", () => img.replaceWith(noPhoto()));
  return img;
}

function card(item) {
  return h("li", { class: "card" },
    h("div", { class: "card-head" }, h("span", { class: "mono" }, caseNo(item.id)), h("span", {}, kindBadge(item.kind), " ", sampleBadge(item))),
    thumb(item),
    h("h2", {}, h("a", { href: `#/item/${item.id}` }, item.title)),
    h("p", { class: "meta" }, `${item.location_text || "place not given"} · ${when(item.event_time)}`),
    h("p", { class: "mono" }, `Status: ${item.status}`),
  );
}

function mount(title, heading, kids) {
  document.title = `${title} · Lost & Found Matcher`;
  const nodes = kids.flat().filter((k) => k != null && k !== false);
  main.replaceChildren(...(nodes.some((n) => n.contains?.(heading)) ? [] : [heading]), ...nodes);
  window.FX?.top();
  heading.focus({ preventScroll: true });
  try { window.FX?.enter(main); } catch { /* decoration only */ }
}

function page(title, ...kids) {
  mount(title, h("h1", { tabindex: "-1" }, title), kids);
}

const field = (id, label, control, hint) =>
  h("div", { class: "field" }, h("label", { for: id }, label, hint ? h("span", { class: "hint" }, hint) : null), control);

// ---- views ---------------------------------------------------------------------------------
async function browse() {
  const items = await api("/api/items");
  const q = h("input", { type: "search", id: "q" });
  const kind = h("select", { id: "kind" }, h("option", { value: "" }, "Lost and found"),
    h("option", { value: "lost" }, "Lost only"), h("option", { value: "found" }, "Found only"));
  const list = h("ul", { class: "cards", "aria-label": "Items" });
  const real = items.filter((i) => !i.is_sample);
  const draw = () => {
    const needle = q.value.trim().toLowerCase();
    const shown = items.filter((i) => (!kind.value || i.kind === kind.value) &&
      (!needle || `${i.title} ${i.description} ${i.location_text}`.toLowerCase().includes(needle)));
    list.replaceChildren(...(shown.length ? shown.map(card) : [h("li", {}, "No items match.")]));
    say(`${shown.length} item${shown.length === 1 ? "" : "s"} shown`);
  };
  q.addEventListener("input", draw);
  kind.addEventListener("change", draw);
  const heading = h("h1", { tabindex: "-1", class: "hero-title" }, "Found it. ", h("em", {}, "Prove it's yours."));
  const word = "LOST · FOUND · VERIFIED · RETURNED · ";
  mount("Browse items", heading, [
    h("section", { class: "hero", "aria-labelledby": "hero-kicker" },
      h("canvas", { "aria-hidden": "true" }),
      h("p", { class: "mono", id: "hero-kicker" }, "Case file · Lost & Found Matcher"),
      heading,
      h("p", { class: "lede" }, "Report what you lost or found. AI compares photos, words, places and times, then the owner proves it with questions only they can answer."),
      h("a", { class: "button primary magnetic", href: "#/report/lost" }, "Report a lost item"),
      h("a", { class: "button magnetic", href: "#/report/found" }, "Report a found item"),
      h("ul", { class: "stats", "aria-label": "Live counts" },
        h("li", {}, counted(real.filter((i) => i.status !== "returned").length), h("span", { class: "mono" }, "Open real reports")),
        h("li", {}, counted(real.filter((i) => i.status === "returned").length), h("span", { class: "mono" }, "Returned")),
        h("li", {}, counted(items.length - real.length), h("span", { class: "mono" }, "Sample items")))),
    h("div", { class: "marquee", "aria-hidden": "true" }, h("div", { class: "marquee-track" }, [0, 1, 2, 3].map(() => h("span", {}, word)))),
    h("h2", {}, "Browse the case files"),
    h("div", { class: "filters panel" }, field("q", "Search by words", q), field("kind", "Show", kind)),
    h("hr", { class: "rule" }),
    list,
  ]);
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

// Report form helpers: feedback only. Submission and the server's validation are unchanged.
function enhanceReportForm(form) {
  const desc = form.querySelector("#description");
  const counter = h("span", { class: "counter", "aria-hidden": "true" }); // the hint already states 10 to 1000 for screen readers
  form.querySelector('label[for="description"]').firstChild.after(counter);
  const count = () => {
    const n = desc.value.trim().length;
    counter.textContent = `${n} / 1000`;
    counter.classList.toggle("short", n > 0 && n < 10);
  };
  desc.addEventListener("input", count);
  count();

  const file = form.querySelector("#image");
  const preview = h("img", { class: "preview", alt: "Preview of the chosen photo", width: 160, height: 120, hidden: true });
  file.after(preview);
  let url = null;
  file.addEventListener("change", () => {
    if (url) URL.revokeObjectURL(url);
    url = null;
    preview.hidden = true;
    const chosen = file.files[0];
    if (!chosen) return;
    if (chosen.size > 15 * 1024 * 1024) {
      fail(`That photo is ${(chosen.size / 1048576).toFixed(1)} MB. The limit is 15 MB, so please choose a smaller one.`);
      return;
    }
    url = URL.createObjectURL(chosen);
    preview.src = url;
    preview.hidden = false;
    say("Photo chosen. It will be resized in your browser before upload.");
  });
  preview.addEventListener("error", () => { preview.hidden = true; fail("That file is not a readable image. Please choose a JPG, PNG or WebP photo."); });

  // Only speak up about a field the user has typed in, or after a submit attempt: tabbing past stays silent.
  const required = [...form.querySelectorAll("input[required]:not([type=radio]), textarea[required]")];
  let submitted = false;
  const attempted = () => {
    submitted = true;
    for (const el of required) if (!el.value.trim()) el.setAttribute("aria-invalid", "true");
  };
  form.addEventListener("submit", attempted);
  form.addEventListener("invalid", attempted, true); // the browser's own required check stops submit before "submit" fires
  for (const el of required) {
    const name = form.querySelector(`label[for="${el.id}"]`).firstChild.textContent.trim();
    let dirty = false;
    el.addEventListener("blur", () => {
      if (el.value.trim() || !(dirty || submitted)) return;
      el.setAttribute("aria-invalid", "true");
      fail(`${name}: this field is required.`);
    });
    el.addEventListener("input", () => {
      dirty = true;
      if (el.value.trim()) el.removeAttribute("aria-invalid");
    });
  }
}

function reportForm(preset = "lost") {
  const radio = (v, text, checked) => h("label", {}, h("input", { type: "radio", name: "kind", value: v, checked }), ` ${text}`);
  const now = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const form = h("form", { class: "panel" },
    h("fieldset", {}, h("legend", {}, "What happened?"), h("div", { class: "segmented" }, radio("lost", "I lost something", preset === "lost"), radio("found", "I found something", preset === "found"))),
    field("description", "Describe the item", h("textarea", { id: "description", name: "description", rows: 4, minlength: 10, maxlength: 1000, required: true }),
      "10 to 1000 characters: colour, brand, size, where exactly."),
    field("location_text", "Where (area or building, not a full address)", h("input", { type: "text", id: "location_text", name: "location_text", minlength: 2, maxlength: 120, required: true })),
    field("event_time", "When", h("input", { type: "datetime-local", id: "event_time", name: "event_time", max: now, value: now, required: true })),
    field("hidden_details", "Private detail (optional)", h("textarea", { id: "hidden_details", name: "hidden_details", rows: 2, maxlength: 500 }),
      "Something only the real owner would know, such as a sticker, scratch or what is inside. It is never shown to anyone; it is used to check ownership."),
    field("contact_email", "Contact email (optional)", h("input", { type: "email", id: "contact_email", name: "contact_email", maxlength: 254, autocomplete: "email" }),
      "Shown to the other person only after ownership is verified."),
    field("image", "Photo (optional)", h("input", { type: "file", id: "image", name: "image", accept: "image/*" }),
      "JPG, PNG or WebP, up to 15 MB. Resized in your browser before upload; location data in the photo is removed."),
    h("p", { class: "notice" }, "Privacy: we store what you enter here, and the photo, to match items and check ownership. Contact details stay hidden until ownership is verified. Reports are deleted after the retention period (30 days by default) or whenever you delete them."),
    h("button", { type: "submit", class: "button primary magnetic" }, "Submit report"),
  );
  enhanceReportForm(form);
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
  page("Report a lost or found item", h("div", { class: "split" }, form,
    h("aside", { "aria-labelledby": "how" }, h("h2", { id: "how" }, "How it works"), h("ol", { class: "steps" },
      h("li", {}, h("strong", {}, "Report"), "Describe the item, where and when. Add a photo if you have one."),
      h("li", {}, h("strong", {}, "Match"), "AI compares new reports against the opposite kind and explains every match."),
      h("li", {}, h("strong", {}, "Prove it"), "The owner answers questions only they can answer. Contact details unlock only after that.")))));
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
const BADGE = { high: "Strong match", medium: "Possible match", low: "No match yet" };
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
    h("div", { class: "verdict" }, h("p", { class: "mono" }, `${caseNo(id)} · verdict`),
      decode(BADGE[res.band], `band ${res.band}`), h("p", {}, BAND[res.band]), res.note ? h("p", { class: "meta" }, res.note) : null),
    res.decision === "twin_alert" && res.question ? h("section", { class: "notice twin", "aria-labelledby": "twin" },
      h("h2", { id: "twin" }, "Two items look alike"), h("p", {}, "Check this before you claim one: ", res.question)) : null,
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

const lockedNote = () => h("p", { class: "notice" }, "Verification is locked for this match after 3 unsuccessful attempts. If this is your item, contact the place where it was found.");

async function verify(matchId, itemId) {
  const own = saved(itemId);
  if (!own) return page("Verify ownership", h("p", {}, "Open this from the report you filed in this browser."));
  const start = await api(`/api/matches/${matchId}/verification/start`, { method: "POST", token: own.token });
  const inputs = start.questions.map((q, i) => field(`a${i}`, q, h("input", { type: "text", id: `a${i}`, maxlength: 300, required: true, autocomplete: "off" })));
  const left = h("p", { class: "meta" }, `Attempts left: ${start.attempts_left}`);
  const form = h("form", {}, ...inputs, left, h("button", { type: "submit", class: "button primary" }, "Check my answers"));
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
      if (!r.attempts_left) form.replaceWith(lockedNote());
      fail(r.attempts_left ? `Those answers did not verify ownership. Attempts left: ${r.attempts_left}.` : "Those answers did not verify ownership, and this match is now locked.");
      if (r.attempts_left) button.disabled = false;
    } catch (e) {
      fail(e.message);
      if (e.status === 423) form.replaceWith(lockedNote()); else button.disabled = false;
    }
  });
  page("Verify ownership", h("div", { class: "calm" }, h("p", { class: "lede" }, "Answer these questions about the item. Only the real owner should be able to."), form));
}

async function handoff(matchId, itemId) {
  const own = saved(itemId);
  if (!own) return page("Pickup details", h("p", {}, "Open this from the report you filed in this browser."));
  let res;
  try { res = await api(`/api/matches/${matchId}/handoff`, { token: own.token }); } catch (e) {
    return page("Pickup details", h("p", { class: "notice" }, e.status === 403 ? "Pickup and contact details unlock after ownership is verified." : e.message));
  }
  const rows = [["Where to collect", res.pickup_location || "Not given"], ["Contact the other person", res.other_party_contact || "They gave no contact email"], ["Handover code (same on both sides)", decode(res.handoff_code, "code")], ["Status", h("span", { id: "state" }, STATE[res.state] || res.state)]];
  const markable = own.kind === "found" && res.state === "verified";
  const done = markable ? h("button", { type: "button", id: "return" }, "Mark as returned") : null;
  page("Pickup details", h("div", { class: "calm" }, h("dl", {}, rows.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])), done,
    own.kind === "lost" && res.state === "verified" ? h("p", { class: "meta" }, "The finder marks the item returned after the handover.") : null));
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
  [/^#\/?$/, browse], [/^#\/report(?:\/(lost|found))?$/, reportForm], [/^#\/mine$/, myReports], [/^#\/privacy$/, privacy],
  [/^#\/item\/([\w-]+)$/, itemDetail], [/^#\/matches\/([\w-]+)$/, matches], [/^#\/notes\/([\w-]+)$/, notes],
  [/^#\/verify\/([\w-]+)\/([\w-]+)$/, verify], [/^#\/handoff\/([\w-]+)\/([\w-]+)$/, handoff],
];

async function route() {
  const hash = location.hash || "#/";
  if (!hash.startsWith("#/")) return; // in-page anchors such as the skip link are not routes
  for (const a of document.querySelectorAll("nav a")) a.toggleAttribute("aria-current", a.getAttribute("href") === hash);
  document.querySelectorAll("nav a[aria-current]").forEach((a) => a.setAttribute("aria-current", "page"));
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

window.addEventListener("hashchange", () => { window.FX?.routeStart(); route(); });
// Clicking a link to the page you are already on (e.g. "Report another" after saving) fires no hashchange.
document.addEventListener("click", (ev) => {
  const link = ev.target.closest("a[href^='#/']");
  if (link && link.getAttribute("href") === location.hash) route();
});
route();
