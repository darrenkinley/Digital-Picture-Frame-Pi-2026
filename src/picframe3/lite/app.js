/* The lite interface. Edit, save, reload the page: nothing to install.
   A button needs only data-action="..." in index.html; the action names are
   listed in docs/API.md. */
"use strict";

const $ = (id) => document.getElementById(id);
let state = null;
let shown = "";             // which picture the preview holds
let folders = [];
let aliases = [];           // short names for folders, defined on the full page
let listsLoaded = false;    // the folder and alias lists have arrived
let adjusting = false;      // a finger is on the brightness slider
let stream = null;
let retry = null;

/* What the frame says when it refuses something is shown as it says it. */
async function ask(path, method, body) {
  const reply = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  });
  const answer = await reply.json().catch(() => ({}));
  if (!reply.ok) {
    throw new Error(typeof answer.detail === "string" ? answer.detail : `error ${reply.status}`);
  }
  return answer;
}

function showError(text) {
  $("error").textContent = text;
  $("error").hidden = !text;
}

/* True when the frame took it. */
async function post(path, body) {
  try {
    await ask(path, "POST", body);
    showError("");
    return true;
  } catch (err) {
    showError(`The frame did not accept that (${err.message}).`);
    return false;
  }
}

/* ------------------------------------------------------------- controls */
document.querySelectorAll("[data-action]").forEach((button) => {
  button.onclick = () => post("/api/command", { action: button.dataset.action });
});

/* The picture goes to the deleted folder; the Removed tab of the full page can
   put it back.  The slideshow carries on behind the question, so the frame is
   asked again what it shows: never remove another picture than the one named. */
$("remove").onclick = async () => {
  const picture = (state && state.current) || {};
  if (!picture.id || !confirm(`Remove "${picture.basename}" from the frame?\n\n` +
    "It moves to the deleted folder. The Removed tab under All settings can put it back.")) return;
  $("remove").disabled = true;
  try {
    const now = (await ask("/api/state", "GET")).current || {};
    if (now.id !== picture.id) {
      showError("The picture changed in the meantime, so nothing was removed.");
      return;
    }
    await post("/api/command", { action: "delete" });
  } catch (err) {
    showError(`The frame did not accept that (${err.message}).`);
  } finally {
    $("remove").disabled = !(state && state.current && state.current.id);
  }
};

/* Restarting saves the settings first, as it does on the full page. */
$("restart").onclick = async () => {
  if (!confirm((state && state.unsaved_changes ? "Save the settings and restart the frame?"
    : "Restart the frame?") + "\n\nThe picture goes dark for a few seconds.")) return;
  const button = $("restart");
  const ready = () => { button.disabled = false; button.textContent = "Restart"; };
  const fail = (text) => { ready(); showError(text); };
  button.disabled = true;
  button.textContent = "Restarting…";
  showError("");
  try {
    const reply = await fetch("/api/restart?save=true", { method: "POST" });
    if (!reply.ok) {
      const answer = await reply.json().catch(() => ({}));
      fail(answer.detail || `The frame did not restart (error ${reply.status}).`);
      return;
    }
  } catch (err) { /* it went down before it could answer: that is expected */ }
  for (let i = 0; i < 60; i++) {              // two minutes
    await new Promise((done) => setTimeout(done, 2000));
    try {
      if ((await fetch("/api/health", { cache: "no-store" })).ok) { location.reload(); return; }
    } catch (err) { /* still down */ }
  }
  fail("The frame has not come back yet.");
};

/* The Pi powers off, and only the power switch brings it back. Unsaved
   settings are saved first, as a restart does. */
let goingDown = false;      // asked to shut down
let wentDown = false;       // and since then out of reach
$("shutdown").onclick = async () => {
  if (!confirm((state && state.unsaved_changes ? "Save the settings and shut the frame down?"
    : "Shut the frame down?") + "\n\nThe Pi powers off. The frame comes back only when the " +
    "power is switched off and on again.")) return;
  const button = $("shutdown");
  button.disabled = true;
  button.textContent = "Shutting down…";
  goingDown = true;
  let text = "Powering off. Wait for the screen to go dark before pulling the plug.";
  try {
    const reply = await fetch("/api/shutdown?save=true", { method: "POST" });
    if (!reply.ok) {
      const answer = await reply.json().catch(() => ({}));
      text = answer.detail || `The frame could not shut down (error ${reply.status}).`;
      goingDown = false;
      button.disabled = false;
      button.textContent = "Shutdown";
    }
  } catch (err) { /* it went down before it could answer: that is expected */ }
  showError(text);
};

// "(no alias, select a folder)" goes back to all folders, to pick one below.
$("alias").onchange = async () => {
  const alias = $("alias").value === "" ? null : aliases[Number($("alias").value)];
  if (!alias) {
    $("folder").disabled = false;
    menus.folder.show();
  }
  if (!await post("/api/filters", { subfolder: alias ? alias.folder : "" })) drawFolders();
};

$("folder").onchange = async () => {
  if (!await post("/api/filters", { subfolder: $("folder").value })) drawFolders();
};

$("brightness").oninput = () => {
  adjusting = true;
  $("brightness-out").textContent = `${$("brightness").value}%`;
};
$("brightness").onchange = async () => {
  await post("/api/command", { action: "brightness", value: $("brightness").value / 100 });
  adjusting = false;
};
// Let go where it started: the browser then reports no change.
$("brightness").onpointerup = () => setTimeout(() => (adjusting = false), 400);

/* ------------------------------------------------ menus you can search */
/* The select behind each holds the list and the choice. Its box shows the
   choice, opens the list when tapped, and keeps the names that have every
   typed word in them. Nothing changes until a line is picked. */
const plain = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function searchMenu(id) {
  const select = $(id), input = $(`${id}-find`), list = $(`${id}-list`);
  let open = false, active = -1, drawn = "";
  const chosen = () => select.options[select.selectedIndex];
  const lines = () => [...list.querySelectorAll("[role=option]")];
  const signature = () =>
    JSON.stringify([select.selectedIndex, [...select.options].map((o) => o.text)]);

  const mark = (index) => {
    active = index;
    lines().forEach((line, i) => line.classList.toggle("active", i === index));
    const line = lines()[index];
    input.setAttribute("aria-activedescendant", line ? line.id : "");
    if (!line) { list.scrollTop = 0; return; }
    // Only the list scrolls, never the page with it.
    const top = line.offsetTop, bottom = top + line.offsetHeight;
    if (top < list.scrollTop) list.scrollTop = top;
    else if (bottom > list.scrollTop + list.clientHeight) list.scrollTop = bottom - list.clientHeight;
  };
  const fill = () => {
    const words = plain(input.value).split(/\s+/).filter(Boolean);
    const found = [];
    [...select.options].forEach((o, i) => {
      // By name: the number of pictures in brackets is not part of it.
      const name = plain(o.dataset.name || o.text);
      if (!words.every((word) => name.includes(word))) return;
      const line = make("div", "", o.text);
      line.id = `${id}-o${i}`;
      line.dataset.index = i;
      line.setAttribute("role", "option");
      line.setAttribute("aria-selected", String(o === chosen()));
      found.push(line);
    });
    list.replaceChildren(...(found.length ? found
      : [make("p", "", `Nothing matches “${input.value.trim()}”`)]));
    drawn = signature();
    mark(words.length ? (found.length ? 0 : -1)
      : found.findIndex((line) => Number(line.dataset.index) === select.selectedIndex));
  };
  /* As tall as fits above the phone's keyboard. */
  const fit = () => {
    if (!open) return;
    const seen = window.visualViewport;
    const room = () => (seen ? seen.offsetTop + seen.height : innerHeight) -
      input.getBoundingClientRect().bottom - 14;
    if (room() < 260) input.scrollIntoView({ block: "start" });
    list.style.maxHeight = `${Math.max(110, Math.min(420, room()))}px`;
  };
  /* After the list, the choice or "disabled" may have changed. */
  const sync = () => {
    input.disabled = select.disabled;
    if (open && select.disabled) hide();
    else if (!open) input.value = chosen()?.text || "";
    else if (signature() !== drawn) fill();
  };
  const show = () => {
    if (open || select.disabled) return;
    open = true;
    input.disabled = false;
    input.value = "";
    input.placeholder = "Type to search…";
    input.setAttribute("aria-expanded", "true");
    list.hidden = false;
    input.focus({ preventScroll: true });
    fit();
    fill();
  };
  const hide = () => {
    open = false;
    input.placeholder = "";
    input.setAttribute("aria-expanded", "false");
    list.hidden = true;
    sync();
  };
  const pick = (line) => {
    if (!line) return;
    const before = select.selectedIndex;
    select.selectedIndex = Number(line.dataset.index);
    hide();
    input.blur();                     // the keyboard goes away with the list
    if (select.selectedIndex !== before) select.dispatchEvent(new Event("change"));
  };

  input.onclick = show;
  input.oninput = () => {
    const typed = input.value;
    if (!open) { show(); input.value = typed; }
    fill();
  };
  input.onblur = hide;
  input.onkeydown = (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!open) { show(); return; }
      mark(Math.max(0, Math.min(lines().length - 1, active + (e.key === "ArrowDown" ? 1 : -1))));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (open) pick(lines()[active]); else show();
    } else if (e.key === "Escape") {
      hide();
    }
  };
  // Pressing the list must not take the focus from the box, which closes it.
  list.onmousedown = (e) => e.preventDefault();
  list.onclick = (e) => pick(e.target.closest("[role=option]"));
  if (window.visualViewport) visualViewport.addEventListener("resize", fit);
  return { show, sync };
}
const menus = { alias: searchMenu("alias"), folder: searchMenu("folder") };

/* A line of a menu: the name, with its number of pictures. */
function counted(name, count, value) {
  const option = new Option(`${name} (${count})`, value);
  option.dataset.name = name;
  return option;
}

/* -------------------------------------------------------------- drawing */
function drawFolders() {
  fillFolders();
  menus.alias.sync();
  menus.folder.sync();
}

function fillFolders() {
  const select = $("folder");
  const current = (state && state.filters && state.filters.subfolder) || "";
  const options = [new Option("All folders", "")];
  folders.forEach((f) => options.push(counted(f.name, f.count, f.name)));
  if (current && !folders.some((f) => f.name === current)) {
    options.push(new Option(current, current));
  }
  select.replaceChildren(...options);
  select.value = current;

  // Until the lists arrive, the alias the frame is showing is named from the
  // frame's own state, so the page is right from the first moment.
  const chosen = (state && state.filters && state.filters.alias) || "";
  if (!listsLoaded) {
    $("alias-box").hidden = !chosen;
    $("alias").replaceChildren(new Option(chosen, "", true, true));
    $("alias").disabled = select.disabled = !!chosen;
    return;
  }

  // The alias menu shows whichever alias stands for the folder now selected.
  const now = current.trim().replace(/\/+$/, "");
  const match = aliases.findIndex((a) => now && (a.folder === now || a.path === now));
  $("alias").replaceChildren(new Option("(no alias, select a folder)", ""),
    ...aliases.map((a, i) => counted(a.name, a.count, i)));
  $("alias").value = match < 0 ? "" : String(match);
  $("alias").disabled = false;
  $("alias-box").hidden = !aliases.length;
  // With an alias chosen, "(no alias, select a folder)" comes first.
  select.disabled = match >= 0;
}

function draw(next) {
  if (wentDown) { location.reload(); return; }      // switched on again: start afresh
  const before = state && state.filters && state.filters.subfolder;
  state = next;
  const picture = state.current || {};

  // The frame's name and screen, as on the full page.
  const d = state.display || {};
  $("live").classList.toggle("on", !!state.running);
  const brand = d.hostname || "Picture Frame";
  if ($("brand-name").textContent !== brand) {
    $("brand-name").textContent = brand;
    document.title = d.hostname ? `${d.hostname} \u00b7 Picture Frame` : "Picture Frame";
  }
  $("display-info").textContent = d.width
    ? `${d.screen ? `Screen ${d.screen} · ` : ""}${d.width}×${d.height} · ${d.refresh_hz}Hz · ${d.backend}`
    : "";

  // The buttons say how things are; a tap changes it. Paused and a dark
  // screen are filled with the accent so they stand out.
  $("status").textContent = !state.display_on ? "Screen is off"
    : state.stopped ? "Finished" : state.paused ? "" : "Playing";
  $("pause").textContent = state.paused ? "Paused" : "Pause";
  $("pause").classList.toggle("on", !!state.paused);
  $("caption").textContent = state.show_info ? "Captions: ON" : "Captions: OFF";
  $("caption").dataset.action = state.show_info ? "info_hide" : "info_show";
  $("shutdown").hidden = !state.can_shutdown;
  $("power").textContent = state.display_on ? "Screen: ON" : "Screen: OFF";
  $("power").classList.toggle("on", !state.display_on);

  // The file's time is in the address because ids are reused after a rescan.
  const url = picture.id
    ? `/api/library/photo/${picture.id}/thumb?v=${Math.round(picture.mtime || 0)}` : "";
  if (url !== shown) {
    shown = url;
    if (url) $("preview").src = url;
    $("preview").hidden = !url;
  }
  $("empty").hidden = !!url;
  $("remove").disabled = !picture.id;
  $("empty").textContent = state.stopped
    ? "All the pictures have been shown" + (state.display_on ? "" : " and the screen is off") +
      ". Pick another folder, or press Next to start again."
    : "No picture yet";

  $("title").textContent = picture.title || picture.basename || "—";
  const details = [];
  if (picture.taken_at) {
    details.push(new Date(picture.taken_at * 1000).toLocaleDateString(undefined,
      { day: "numeric", month: "long", year: "numeric" }));
  }
  if (picture.location) details.push(picture.location);
  $("details").textContent = details.join(" · ");

  // A dark screen counts as 0; the slider keeps what it will come back to.
  if (!adjusting && state.display_on) {
    $("brightness").value = Math.round((state.brightness ?? 1) * 100);
    $("brightness-out").textContent = `${$("brightness").value}%`;
  }
  const moved = before !== (state.filters && state.filters.subfolder);
  if (moved) drawFolders();
  // An alias this page has not heard of: they were changed on the full page.
  const alias = (state.filters && state.filters.alias) || "";
  if (listsLoaded && alias && !aliases.some((a) => a.name === alias)) loadFolders();
  // A folder can bring settings of its own; the cards then say so.
  if (moved || settingsSerial !== ((state.folder_settings || {}).serial ?? null) || !schema) {
    loadSettings();
  }
}

/* -------------------------------------------------------- settings cards */
/* The cards, their settings and the explanations all come from the frame, the
   same as on the full page. These are only the main settings of each. */
let schema = null;
let settingsSerial = null;  // which folder's settings the cards show
let settingsLoading = false;
let openJob = "";
let sending = Promise.resolve();    // changes reach the frame in order

const LIVE_NOTE = "Changes reach the frame as you make them. " +
  "The Restart button saves them for good.";

function make(tag, className, text) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text) el.textContent = text;
  return el;
}

function sheetNote(text, bad) {
  $("sheet-note").textContent = text;
  $("sheet-note").classList.toggle("bad", !!bad);
}

function setSetting(key, value) {
  sending = sending.then(async () => {
    try {
      await ask("/api/command", "POST", { action: "set_config", key, value });
      sheetNote("Changed on the frame. The Restart button saves it for good.");
    } catch (err) {
      sheetNote(`The frame did not accept that (${err.message}).`, true);
    }
  });
}

function findJob(name) {
  return ((schema && schema.jobs) || []).find((job) => job.name === name);
}

async function loadSettings() {
  if (settingsLoading) return;
  settingsLoading = true;
  const serial = state && state.folder_settings ? state.folder_settings.serial : null;
  try {
    schema = await ask("/api/config/schema", "GET");
    settingsSerial = serial;
    drawCards();
    // An open card follows the new values, but not under somebody's hands.
    const busy = document.activeElement.closest("#sheet-form");
    if (openJob && !busy) drawSheet();
  } catch (err) { /* the next state from the frame tries again */ }
  settingsLoading = false;
}

function drawCards() {
  document.querySelectorAll("[data-job]").forEach((card) => {
    const job = findJob(card.dataset.job);
    card.hidden = !job;
    if (!job) return;
    card.replaceChildren(make("small", "", job.kicker), make("strong", "", job.title),
                         make("span", "", job.state));
  });
}

/* The notes mark names with `backticks`. */
function hint(text) {
  const el = make("p", "hint");
  text.split("`").forEach((part, i) => el.append(i % 2 ? make("code", "", part) : part));
  return el;
}

/* One setting. The kinds here cover Pacing and Library; the
   others (lists to reorder, passwords...) are only on the full page. */
function drawField(f) {
  const box = make("div", "field");
  const options = (schema.options && schema.options[f.options]) || [];
  let input;
  if (f.kind === "select") {
    input = make("select");
    const list = f.choices ? f.choices.map((c) => ({ name: String(c), label: String(c) }))
                           : options;
    input.append(...list.map((o) => new Option(o.label, o.name)));
    input.value = String(f.value ?? "");
  } else if (f.kind === "bool") {
    input = make("input");
    input.type = "checkbox";
    input.checked = !!f.value;
  } else if (f.kind === "int" || f.kind === "number") {
    input = make("input");
    input.type = "number";
    input.step = f.kind === "int" ? 1 : "any";
    input.inputMode = f.kind === "int" ? "numeric" : "decimal";
    input.value = f.value ?? "";
  } else if (["csv", "datalist", "text"].includes(f.kind)) {
    input = make("input");
    input.type = "text";
    input.autocapitalize = "off";
    input.spellcheck = false;
    input.value = f.kind === "csv" ? (f.value || []).join(", ") : f.value ?? "";
  } else {
    return null;
  }
  input.id = `set-${f.key}`;
  input.dataset.key = f.key;

  const label = make("label");
  label.htmlFor = input.id;
  const name = make("span", "", f.label);
  if (!f.live) name.append(" ", make("small", "restart", "needs a restart"));
  label.append(name);
  if (f.kind === "bool") label.append(input);      // the tick sits beside its name
  box.append(label);
  if (f.kind !== "bool") box.append(input);

  if (f.kind === "datalist") {
    const list = make("datalist");
    list.id = `list-${f.key}`;
    list.append(...options.map((o) => new Option(o.label, o.name)));
    input.setAttribute("list", list.id);
    input.placeholder = "any folder";
    box.append(list);
  }
  if (f.kind === "csv") input.placeholder = "comma separated";
  if (f.note) box.append(hint(f.note));
  if (f.folder_file) {
    box.append(hint(`The picture on screen uses the value in \`${f.folder_file}\`. ` +
                    "A change here is for all the other pictures."));
  }

  input.onchange = () => {
    let value = input.value;
    if (f.kind === "bool") value = input.checked;
    if (f.kind === "csv") value = value.split(",").map((s) => s.trim()).filter(Boolean);
    if (f.kind === "int" || f.kind === "number") {
      if (value === "") { sheetNote(`${f.label}: type a number.`, true); return; }
      value = f.kind === "int" ? Math.round(Number(value)) : Number(value);
    }
    setSetting(f.key, value);
  };
  return box;
}

function drawSheet() {
  const job = findJob(openJob);
  if (!job) { $("sheet").close(); return; }
  $("sheet-kicker").textContent = job.kicker;
  $("sheet-title").textContent = job.title;
  $("sheet-state").textContent = job.state;

  const all = Object.fromEntries(schema.sections.flatMap((s) => s.fields.map((f) => [f.key, f])));
  const fields = job.fields.map((key) => all[key]).filter(Boolean);
  $("sheet-form").replaceChildren(...fields.map(drawField).filter(Boolean));
  const control = (key) => document.getElementById(`set-${key}`);

  for (const f of fields) {
    const input = control(f.key);
    // Grey until the setting it belongs to has the right value.
    if (input && f.only_with) {
      const [key, wanted] = f.only_with;
      const other = control(key);
      const update = () => {
        input.disabled = String(other ? other.value : (all[key] || {}).value) !== wanted;
        input.closest(".field").classList.toggle("off", input.disabled);
      };
      if (other) other.addEventListener("change", update);
      update();
    }
    // Two ticks of which at most one is on: ticking one clears the other.
    const rival = f.instead_of && control(f.instead_of);
    if (input && rival) {
      if (input.checked) rival.checked = false;
      for (const [on, off] of [[input, rival], [rival, input]]) {
        on.addEventListener("change", () => {
          if (off.checked) setSetting(off.dataset.key, false);
          off.checked = false;
        });
      }
    }
  }
}

document.querySelectorAll("[data-job]").forEach((card) => {
  card.onclick = () => {
    openJob = card.dataset.job;
    drawSheet();
    sheetNote(LIVE_NOTE);
    $("sheet").showModal();
    $("sheet").scrollTop = 0;
    loadSettings();                 // somebody may have changed them elsewhere
  };
});
$("sheet-close").onclick = () => $("sheet").close();
$("sheet").onclick = (event) => { if (event.target === $("sheet")) $("sheet").close(); };
$("sheet").onclose = async () => {
  openJob = "";
  await sending;
  setTimeout(loadSettings, 300);    // the frame needs a moment to take a change in
};

/* ----------------------------------------------------------- connection */
async function loadFolders() {
  try {
    const reply = await fetch("/api/filters");
    if (!reply.ok) return;
    const answer = await reply.json();
    folders = answer.folders;
    aliases = answer.aliases || [];
    listsLoaded = true;
    drawFolders();
  } catch (err) { /* the status line already says the frame is out of reach */ }
}

function disconnect() {
  clearTimeout(retry);
  if (stream) stream.close();
  stream = null;
}

function connect() {
  disconnect();
  stream = new EventSource("/api/events");
  stream.onmessage = (event) => draw(JSON.parse(event.data));
  stream.onerror = () => {
    disconnect();
    wentDown = goingDown;
    $("live").classList.remove("on");
    $("status").textContent = "Not connected, trying again…";
    retry = setTimeout(connect, 3000);
  };
}

/* A phone in a pocket lets go of the frame, and catches up when it is back. */
document.addEventListener("visibilitychange", () => {
  if (document.hidden) { disconnect(); return; }
  connect();
  loadFolders();
  loadSettings();
});
connect();
loadFolders();
