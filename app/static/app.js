import { drawHero, drawTrophy } from "./sprites.js";

const STATS = {
  strength: "Strength",
  intelligence: "Intelligence",
  lifestyle: "Lifestyle",
  mental_health: "Mental health",
  financial_health: "Financial health",
};
const DIFFICULTY = { easy: "Easy", normal: "Normal", hard: "Hard", very_hard: "Very hard" };

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const $ = (id) => document.getElementById(id);
const logText = $("log-text");
const journalText = $("journal-text");

let view = null;                 // the server's answer for the day on screen
let tab = "day";
let report = { period: "week", date: null };

// --- Helpers -------------------------------------------------------------

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "style") for (const [k, v] of Object.entries(value)) node.style.setProperty(k, v);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

async function api(method, path, body) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Life RPG isn't running. Start it again with python run.py, then retry.");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(typeof data?.detail === "string" ? data.detail : "That couldn't be saved. Check what you entered.");
  }
  return data;
}

// Run an action, showing any failure instead of losing it.
const run = (action) => async (event) => {
  event?.preventDefault?.();
  try {
    await action(event);
  } catch (error) {
    toast("Not done", error.message, true);
  }
};

function toast(title, text, isError = false) {
  const node = el("div", { className: `toast${isError ? " error" : ""}` }, el("b", {}, title), text);
  $("toasts").append(node);
  setTimeout(() => node.remove(), 7000);
}

const parseDate = (iso) => new Date(`${iso}T12:00:00`);
const toIso = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
function shift(iso, days) {
  const d = parseDate(iso);
  d.setDate(d.getDate() + days);
  return toIso(d);
}
const format = (iso, options) => parseDate(iso).toLocaleDateString("en-GB", options);
const longDate = (iso) => format(iso, { weekday: "long", day: "numeric", month: "long" });
const shortDate = (iso) => format(iso, { day: "numeric", month: "short" });
const num = (n) => String(Math.round(n * 10) / 10);
const signed = (n) => (n > 0 ? `+${num(n)}` : num(n));
const weekday = (iso) => (parseDate(iso).getDay() + 6) % 7;  // Monday is 0
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

// --- Loading and saving --------------------------------------------------

const isDirty = () =>
  view && (logText.value !== view.log.raw_text || journalText.value !== view.log.journaled_text);

async function saveLog() {
  const body = { raw_text: logText.value, journaled_text: journalText.value };
  show(await api("PUT", `/day/${view.date}/log`, body));
}

async function openDay(date) {
  if (isDirty()) await saveLog();
  show(await api("GET", date ? `/day/${date}` : "/today"));
}

function show(next) {
  const previous = view;
  const sameDay = previous?.date === next.date;
  // Keep what is being typed if something else on the same day changed.
  const keepLog = sameDay && logText.value !== previous.log.raw_text && logText.value !== next.log.raw_text;
  const keepNotes = sameDay && journalText.value !== previous.log.journaled_text
    && journalText.value !== next.log.journaled_text;
  view = next;
  if (!keepLog) logText.value = next.log.raw_text;
  if (!keepNotes) journalText.value = next.log.journaled_text;
  if (!sameDay) $("notes").open = Boolean(next.log.journaled_text);

  renderWorld();
  renderHero();
  renderDay();
  renderTrophies();
  if (keepLog) preview();
  if (previous) celebrate(previous, next);
}

function celebrate(before, after) {
  if (after.hero.level > before.hero.level) {
    const promoted = after.hero.rank !== before.hero.rank;
    toast(`Level ${after.hero.level}`, promoted ? `You are now ranked ${after.hero.rank}.` : "Level up.");
  }
  const had = new Set(before.achievements.filter((a) => a.unlocked_on).map((a) => a.id));
  for (const a of after.achievements) {
    if (a.unlocked_on && !had.has(a.id)) toast(a.name, a.description);
  }
}

// --- World ---------------------------------------------------------------

const GROUND = 28;

function renderWorld() {
  const tallest = Math.max(20, ...view.map.map((d) => d.xp));
  const reach = innerWidth <= 480 ? 60 : 92;
  const onMap = view.map.some((d) => d.date === view.date);
  const current = onMap ? view.date : view.today;
  const hadFocus = $("terrain").contains(document.activeElement);

  $("terrain").replaceChildren(...view.map.map((d) => {
    const height = GROUND + Math.round((d.xp / tallest) * reach / 4) * 4;
    const label = `${longDate(d.date)}: ${num(d.xp)} XP${d.cleared ? ", all quests done" : ""}`;
    const button = el("button", {
      type: "button",
      className: d.cleared ? "cleared" : "",
      tabIndex: d.date === current ? 0 : -1,
      ariaLabel: label,
      style: { "--h": height },
      onclick: run(() => { selectTab("day"); return openDay(d.date); }),
    });
    button.dataset.date = d.date;
    if (d.date === current) button.setAttribute("aria-current", "date");
    addTip(button, label);
    return button;
  }));
  if (hadFocus) $("terrain").querySelector("[aria-current]").focus();
  drawHero($("sprite"), view.hero.rank_index);
  placeHero();

  const active = view.map.filter((d) => d.xp > 0).length;
  $("ground-note").textContent = active
    ? `${plural(active, "active day")} in the last 12 weeks`
    : "Every day you act raises the ground. Log your first one.";
}

function placeHero() {
  const column = $("terrain").querySelector("[aria-current]");
  if (!column) return;
  const x = Math.min(Math.max(column.offsetLeft + column.offsetWidth / 2 - 24, 0), innerWidth - 68);
  // Stand on the tallest ground under the feet, not inside a neighbouring hill.
  let ground = 0;
  for (const c of $("terrain").children) {
    if (c.offsetWidth && c.offsetLeft + c.offsetWidth > x + 12 && c.offsetLeft < x + 36) {
      ground = Math.max(ground, Number(c.style.getPropertyValue("--h")));
    }
  }
  $("sprite").style.transform = `translate(${Math.round(x)}px, ${-ground}px)`;
}

$("terrain").addEventListener("keydown", (event) => {
  const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
  if (!step) return;
  event.preventDefault();
  const date = shift(document.activeElement.dataset.date, step);
  if (view.map.some((d) => d.date === date)) run(() => openDay(date))();
});
addEventListener("resize", () => view && renderWorld());

function addTip(node, text) {
  const open = () => {
    const box = node.getBoundingClientRect();
    const tip = $("tip");
    tip.textContent = text;
    tip.hidden = false;
    const half = tip.offsetWidth / 2 + 4;
    tip.style.left = `${Math.min(Math.max(box.left + box.width / 2, half), innerWidth - half)}px`;
    tip.style.top = `${Math.max(box.top + (node.dataset.date ? 100 : 0), 44)}px`;
  };
  const close = () => { $("tip").hidden = true; };
  node.addEventListener("pointerenter", open);
  node.addEventListener("pointerleave", close);
  node.addEventListener("focus", () => node.matches(":focus-visible") && open());
  node.addEventListener("blur", close);
}

// --- Character -----------------------------------------------------------

function renderHero() {
  const { hero } = view;
  drawHero($("portrait"), hero.rank_index);
  $("rank").textContent = hero.rank;
  $("level").textContent = hero.level;
  $("ovr").textContent = hero.ovr;
  const bar = $("xp-bar");
  bar.firstElementChild.style.setProperty("--v", (hero.xp_into_level / hero.xp_for_level) * 100);
  bar.setAttribute("aria-valuemin", 0);
  bar.setAttribute("aria-valuemax", hero.xp_for_level);
  bar.setAttribute("aria-valuenow", hero.xp_into_level);
  $("xp-text").textContent = `${num(hero.xp_into_level)} of ${hero.xp_for_level} XP to level ${hero.level + 1}`;
  $("next-rank").textContent = hero.next_rank
    ? `${hero.next_rank.name} at level ${hero.next_rank.level}.`
    : "Highest rank reached.";

  $("stats").replaceChildren(...view.stats.map((s) => el("li", {},
    el("div", { className: "line" }, STATS[s.stat], el("b", {}, num(s.value))),
    el("div", { className: "bar", ariaHidden: "true" },
      el("i", { style: { "--v": s.value, "--c": `var(--${s.stat})` } })),
    el("div", { className: "sub" },
      el("span", {}, s.streak ? `${s.streak}-day streak` : "No streak"),
      el("span", {}, s.change === null ? "" : `${signed(s.change)} in 30 days`)),
  )));
}

// --- Day -----------------------------------------------------------------

function renderDay() {
  const { date, today } = view;
  const relative = { [today]: "Today, ", [shift(today, -1)]: "Yesterday, ", [shift(today, 1)]: "Tomorrow, " }[date];
  $("day-title").textContent = relative
    ? relative + format(date, { day: "numeric", month: "long" })
    : longDate(date);
  const future = date > today;
  $("next-day").disabled = date > today;
  $("go-today").hidden = date === today;
  $("log-fields").hidden = future;
  $("log-closed").hidden = !future;

  $("quests").replaceChildren(...view.quests.map((q) => {
    const box = el("input", {
      type: "checkbox", checked: q.completed, disabled: future,
      onchange: run(async () => {
        try { show(await api("PATCH", `/quests/${q.id}`, { completed: box.checked })); }
        catch (error) { box.checked = q.completed; throw error; }
      }),
    });
    const earned = view.events.find((e) => e.quest_id === q.id);
    return el("li", {},
      el("label", {}, box, el("span", {},
        el("span", { className: q.completed ? "done" : "" }, q.title),
        el("small", {}, `${STATS[q.stat]}, ${DIFFICULTY[q.difficulty].toLowerCase()}${q.repeat_id ? ", repeats" : ""}${earned ? `, +${num(earned.xp)} XP` : ""}`))),
      el("button", {
        type: "button", ariaLabel: `Remove ${q.title}`, title: "Remove",
        onclick: run(async () => show(await api("DELETE", `/quests/${q.id}`))),
      }, "✕"));
  }));
  if (!view.quests.length) {
    $("quests").append(el("li", { className: "hint" }, "No quests for this day. Plan one below."));
  }
  renderRepeats();
  $("copy-quests").disabled = !view.can_copy_quests;
  renderEvents(view.events.filter((e) => !("quest_id" in e)), true);
  renderSaveState();
}

function renderRepeats() {
  const { repeats } = view;
  $("repeats").hidden = !repeats.length;
  $("repeats").firstElementChild.textContent = plural(repeats.length, "repeating quest");
  $("repeat-list").replaceChildren(...repeats.map((r) => el("li", {},
    el("span", {}, r.title, el("small", {}, r.weekdays.length === 7
      ? "Every day" : r.weekdays.map((d) => WEEKDAYS[d]).join(", "))),
    el("button", {
      type: "button", ariaLabel: `Stop repeating ${r.title}`,
      onclick: run(async () => show(await api("DELETE", `/repeats/${r.id}?day=${view.date}`))),
    }, "Stop"))));
}

const EVENT_NOTE = {
  not_done_event: "Not done, no XP",
  covered_event: "Already counted as a quest",
  finance_event: "Spending, noted",
  mental_event: "Mood, noted",
  ignore_event: "Not recognised",
};

function renderEvents(events, saved) {
  $("events").replaceChildren(...events.map((e) => {
    const task = e.type === "task_event";
    return el("li", { style: task ? { "--c": `var(--${e.category})` } : {} },
      el("span", { className: "what" }, e.raw),
      el("span", { className: "got" },
        task ? `${STATS[e.category]}${saved ? ` +${num(e.xp)}` : ""}` : EVENT_NOTE[e.type]));
  }));
}

function renderSaveState() {
  const dirty = isDirty();
  $("save-log").disabled = !dirty;
  const total = Object.values(view.xp).reduce((a, b) => a + b, 0);
  $("save-state").textContent = dirty ? "Not saved yet" : total ? `${num(total)} XP this day` : "";
}

let previewTimer;
let previewId = 0;
function preview() {
  clearTimeout(previewTimer);
  const id = ++previewId;
  renderSaveState();
  previewTimer = setTimeout(async () => {
    const text = logText.value;
    if (text === view.log.raw_text) return renderDay();
    const events = await api("POST", "/parse", { text }).catch(() => null);
    if (events && id === previewId && text === logText.value && isDirty()) renderEvents(events, false);
  }, 300);
}

logText.addEventListener("input", preview);
journalText.addEventListener("input", renderSaveState);
$("log-form").addEventListener("submit", run(saveLog));
$("log-form").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && isDirty()) run(saveLog)(e);
});
addEventListener("beforeunload", (e) => { if (isDirty()) e.preventDefault(); });

$("quest-stat").append(...Object.entries(STATS).map(([value, label]) => el("option", { value }, label)));
$("quest-days").append(...WEEKDAYS.map((name, value) =>
  el("label", {}, el("input", { type: "checkbox", value }), el("span", {}, name))));
const dayBoxes = [...$("quest-days").querySelectorAll("input")];
$("quest-repeat").onchange = () => {
  const choosing = $("quest-repeat").value === "days";
  $("quest-days").hidden = !choosing;
  if (choosing) dayBoxes.forEach((box, i) => { box.checked = i === weekday(view.date); });
};

$("quest-form").addEventListener("submit", run(async () => {
  const form = $("quest-form");
  const data = Object.fromEntries(new FormData(form));
  const choice = $("quest-repeat").value;
  const repeat_on = choice === "daily" ? [0, 1, 2, 3, 4, 5, 6]
    : choice === "days" ? dayBoxes.filter((b) => b.checked).map((b) => Number(b.value)) : [];
  if (choice === "days" && !repeat_on.length) throw new Error("Choose at least one day to repeat on.");
  show(await api("POST", "/quests", { ...data, repeat_on, log_date: view.date }));
  if (repeat_on.length && !repeat_on.includes(weekday(view.date))) {
    toast("Repeating quest added", `First due ${WEEKDAYS[repeat_on.find((d) => d > weekday(view.date)) ?? repeat_on[0]]}.`);
  }
  $("quest-repeat").value = "never";
  $("quest-days").hidden = true;
  form.elements.title.value = "";
  form.elements.title.focus();
}));
$("copy-quests").onclick = run(async () => show(await api("POST", `/day/${view.date}/quests/copy`)));
$("prev-day").onclick = run(() => openDay(shift(view.date, -1)));
$("next-day").onclick = run(() => openDay(shift(view.date, 1)));
$("go-today").onclick = run(() => openDay());

// --- Report --------------------------------------------------------------

async function openReport() {
  if (isDirty()) await saveLog();
  report.date ??= view.today;
  const wanted = `${report.period}/${report.date}`;
  const data = await api("GET", `/report/${wanted}`);
  if (wanted === `${report.period}/${report.date}`) renderReport(data);
}

function renderReport(r) {
  report.start = r.start;
  report.end = r.end;
  $("report-title").textContent = r.period === "week"
    ? `${shortDate(r.start)} to ${shortDate(r.end)}`
    : format(r.start, { month: "long", year: "numeric" });
  $("next-report").disabled = r.end >= view.today;
  document.querySelectorAll("[data-period]").forEach((b) =>
    b.setAttribute("aria-pressed", b.dataset.period === r.period));

  const tallest = Math.max(...r.daily.map((d) => d.xp), 0.1);
  const bars = r.daily.map((d) => {
    const label = `${longDate(d.date)}: ${d.future ? "still to come" : `${num(d.xp)} XP`}`;
    const bar = el("div", { tabIndex: 0, role: "img", ariaLabel: label }, el("i", { style: { "--v": (d.xp / tallest) * 100 } }));
    addTip(bar, label);
    return bar;
  });
  const ticks = r.daily.map((d, i) => el("span", {}, r.period === "week"
    ? format(d.date, { weekday: "short" })
    : i % 7 === 0 ? String(parseDate(d.date).getDate()) : ""));

  const most = Math.max(...r.stats.map((s) => s.xp), 0.1);
  const compared = r.previous_total_xp !== null;
  const head = ["Stat", null, "XP", ...(compared ? ["Before"] : []), "Days", "Change"];
  const rows = r.stats.map((s) => el("tr", {},
    el("th", { scope: "row" }, STATS[s.stat]),
    el("td", { className: "meter meter-col" }, el("i", { style: { "--v": (s.xp / most) * 100, "--c": `var(--${s.stat})` } })),
    el("td", { className: "num" }, num(s.xp)),
    ...(compared ? [el("td", { className: "num" }, num(s.previous_xp))] : []),
    el("td", { className: "num" }, String(s.active_days)),
    el("td", { className: "num" }, s.change === null ? "–" : signed(s.change))));

  const list = (title, items) => el("div", {}, el("h3", {}, title), el("ul", {}, ...items.map((t) => el("li", {}, t))));
  const top = r.top_activities.map((a) => `${a.name} ${a.count}×`).join(", ");
  const soFar = r.in_progress ? " so far" : "";

  $("report-body").replaceChildren(
    el("div", { className: "window" },
      el("p", { className: "summary" },
        `${num(r.total_xp)} XP${soFar}, with ${r.days_logged} of ${plural(r.elapsed_days, "day")} logged.`),
      el("p", { className: "scale" }, r.total_xp ? `XP per day. Tallest bar: ${num(tallest)}.` : "XP per day"),
      el("div", { className: "chart" }, ...bars),
      el("div", { className: "axis", ariaHidden: "true" }, ...ticks)),
    el("div", { className: "window findings" }, list("What happened", r.insights), list("What to adjust", r.adjustments)),
    el("div", { className: "window" },
      el("h3", {}, "By stat"),
      el("div", { className: "table-wrap" }, el("table", {},
        el("thead", {}, el("tr", {}, ...head.map((t, i) => el("th", {
          scope: "col", className: i === 1 ? "meter-col" : i ? "num" : "",
        }, t ?? "")))),
        el("tbody", {}, ...rows))),
      ...(compared ? [el("p", { className: "hint" },
        r.in_progress ? `Days are days with XP. “Before” covers the same number of days of the previous ${r.period}.` : `Days are days with XP. “Before” is the previous ${r.period}.`)] : []),
      ...(top ? [el("p", { className: "hint" }, `Most logged: ${top}.`)] : [])),
  );
}

$("prev-report").onclick = run(() => { report.date = shift(report.start, -1); return openReport(); });
$("next-report").onclick = run(() => { report.date = shift(report.end, 1); return openReport(); });
document.querySelectorAll("[data-period]").forEach((b) => {
  b.onclick = run(() => { report.period = b.dataset.period; return openReport(); });
});

// --- Trophies ------------------------------------------------------------

function renderTrophies() {
  const all = view.achievements;
  const earned = all.filter((a) => a.unlocked_on);
  $("trophy-title").textContent = `${earned.length} of ${all.length} trophies earned`;
  $("trophy-list").replaceChildren(...[...earned, ...all.filter((a) => !a.unlocked_on)].map((a) => {
    const icon = el("canvas", { ariaHidden: "true" });
    drawTrophy(icon, Boolean(a.unlocked_on));
    return el("li", {}, icon, el("div", {},
      el("b", {}, a.name),
      el("p", {}, a.description),
      a.unlocked_on
        ? el("p", {}, `Earned ${format(a.unlocked_on, { day: "numeric", month: "long", year: "numeric" })}`)
        : el("div", {},
            el("div", { className: "bar", ariaHidden: "true" }, el("i", { style: { "--v": (a.progress / a.target) * 100 } })),
            el("p", {}, `${a.progress} of ${a.target}`))));
  }));
}

// --- Tabs ----------------------------------------------------------------

const TABS = ["day", "report", "trophies"];
function selectTab(name) {
  tab = name;
  for (const t of TABS) {
    $(t).hidden = t !== name;
    $(`tab-${t}`).setAttribute("aria-selected", t === name);
    $(`tab-${t}`).tabIndex = t === name ? 0 : -1;
  }
}
for (const t of TABS) {
  $(`tab-${t}`).onclick = run(() => {
    selectTab(t);
    if (t === "report") return openReport();
    if (t === "trophies" && isDirty()) return saveLog();
  });
  $(`tab-${t}`).onkeydown = (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    const next = $(`tab-${TABS[(TABS.indexOf(t) + step + TABS.length) % TABS.length]}`);
    next.focus();
    next.click();
  };
}

// Move on to the new day if the page was left open past midnight.
document.addEventListener("visibilitychange", run(async () => {
  if (document.hidden || !view || isDirty()) return;
  const fresh = await api("GET", "/today");
  if (fresh.today !== view.today && view.date === view.today && !isDirty()) show(fresh);
}));

selectTab("day");
run(() => openDay())();
