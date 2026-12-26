"use strict";
const $ = (id) => document.getElementById(id);
const fmt = (n) => n.toLocaleString("sv-SE", { maximumFractionDigits: 2 });
const sign = (n) => (n > 0 ? "+" : "") + fmt(n);
const keys = (x) => Object.keys(x || {});
const options = (el, entries, value) => {
  el.replaceChildren(...entries.map(([id, label]) => new Option(label, id)));
  if (entries.some(([id]) => id === value)) el.value = value;
};
let s,
  mode,
  gene = "EPCAM + CDH3",
  visible = [];
const adjacent = () => s.bulk || s.source === "GSE141526";
const label = (side) =>
  side === "T" ? "Tumör" : adjacent() ? "Intilliggande" : "Normal hud";
const same = () => mode === "TN" && s.paired && $("lock").checked;
const unit = () => (s.bulk ? "" : " %");
const value = (row, g) => (s.bulk ? row.v[g] : (100 * row.v[g]) / row.n);
const group = (k) => s.groups[mode[k]];
const selected = (k) => group(k)[$(k ? "b" : "a").value];
function changeStudy() {
  s = studies[$("study").value];
  $("query").value = "";
  $("source").textContent =
    s.source +
    " · " +
    (s.paired
      ? keys(s.groups.T).length + " matchade personer"
      : "Oparade prover");
  $("modes").replaceChildren();
  for (const m of ["TN", "TT", "NN"]) {
    const btn = document.createElement("button");
    const normal = adjacent() ? "Intill" : "Frisk";
    btn.textContent = {
      TN: "Cancer / " + normal.toLowerCase(),
      TT: "Cancer / cancer",
      NN: normal + " / " + normal.toLowerCase(),
    }[m];
    btn.dataset.mode = m;
    btn.disabled =
      !s.groups[m[0]] || keys(s.groups[m[1]]).length < (m === "TN" ? 1 : 2);
    btn.onclick = () => setMode(m);
    $("modes").append(btn);
  }
  setMode(s.groups.T ? "TN" : "NN");
}
function setMode(m) {
  mode = m;
  for (const b of $("modes").children)
    b.setAttribute("aria-pressed", b.dataset.mode === m);
  $("lock").disabled = !s.paired || mode !== "TN";
  $("lock").checked = !$("lock").disabled;
  options($("a"), samples(0));
  syncB(true);
}
function samples(k) {
  return Object.entries(group(k)).map(([id, r]) => [
    id,
    label(mode[k]) + " · " + id + (r.n ? " · " + fmt(r.n) + " celler" : ""),
  ]);
}
function syncB(reset = false) {
  const a = $("a").value;
  const entries = samples(1).filter(([id]) =>
    same() ? id === a : (mode === "TN" && !s.paired) || id !== a,
  );
  options($("b"), entries, reset ? null : $("b").value);
  $("b").disabled = same();
  render();
}
function render() {
  const a = selected(0),
    b = selected(1);
  const search = $("query").value.toUpperCase().trim();
  visible = keys(a.v)
    .filter((g) => g.includes(search))
    .map((g) => {
      const x = value(a, g),
        y = value(b, g);
      return { g, x, y, d: x - y };
    });
  visible.sort(
    ({ g, x, y, d }, r) =>
      ({
        name: g.localeCompare(r.g),
        a: r.x - x,
        b: r.y - y,
        diff: Math.abs(r.d) - Math.abs(d),
      })[$("order").value],
  );
  if (visible.length && !visible.some((r) => r.g === gene)) gene = visible[0].g;
  $("genes").textContent = visible.length + (s.bulk ? " gener" : " genpar");
  $("unit").textContent = s.bulk ? "Gen · log₂" : "Genpar · %";
  $("rows").replaceChildren();
  $("save").disabled = !visible.length;
  for (const { g, x, y, d } of visible) {
    const btn = document.createElement("button");
    btn.className = "row";
    btn.setAttribute("aria-pressed", g === gene);
    for (const part of [g, fmt(x), fmt(y), sign(d)]) {
      const span = document.createElement("span");
      span.textContent = part;
      btn.append(span);
    }
    btn.onclick = () => {
      gene = g;
      for (const el of $("rows").children)
        el.setAttribute("aria-pressed", el === btn);
      detail();
      if (matchMedia("(max-width:1000px)").matches)
        document.querySelector(".detail").scrollIntoView({ block: "nearest" });
    };
    $("rows").append(btn);
  }
  if (!visible.length) $("rows").textContent = "Ingen träff i det här urvalet.";
  $("rows").scrollTop = 0;
  const current = $("rows").querySelector("[aria-pressed=true]");
  if (current)
    $("rows").scrollTop = Math.max(
      0,
      current.getBoundingClientRect().top -
        $("rows").getBoundingClientRect().top -
        90,
    );
  document.querySelector(".detail").hidden = !visible.length;
  if (visible.length) detail();
}
function detail() {
  const { x, y, d } = visible.find((r) => r.g === gene);
  $("focus").textContent = gene;
  $("tag").textContent = same()
    ? "Samma person"
    : s.paired
      ? "Olika personer"
      : "Oparade prover";
  $("stats").replaceChildren();
  for (const [i, z] of [x, y, d].entries()) {
    const box = document.createElement("div"),
      top = document.createElement("small"),
      val = document.createElement("strong"),
      bottom = document.createElement("small");
    top.textContent =
      i === 2 ? "Skillnad" : (i ? "B · " : "A · ") + label(mode[i]);
    val.textContent = i === 2 ? sign(z) : fmt(z) + unit();
    bottom.textContent =
      i === 2
        ? s.bulk
          ? "Δ log₂(CPM + 1)"
          : "procentenheter"
        : s.bulk
          ? $(i ? "b" : "a").value
          : fmt(selected(i).v[gene]) + " av " + fmt(selected(i).n);
    box.append(top, val, bottom);
    $("stats").append(box);
  }
  const data = [];
  if (same()) {
    for (const id of keys(group(0)))
      data.push([
        id,
        value(group(0)[id], gene),
        value(group(1)[id], gene),
        id === $("a").value,
      ]);
  } else {
    for (const k of mode === "TN" ? [0, 1] : [0]) {
      for (const [id, r] of Object.entries(group(k))) {
        const z = value(r, gene),
          second = mode === "TN" ? k === 1 : id === $("b").value;
        data.push([
          id,
          second ? null : z,
          second ? z : null,
          id === $(second ? "b" : "a").value,
        ]);
      }
    }
  }
  const differences = data.map(([, a, b]) => a - b).sort((a, b) => a - b);
  const half = Math.floor(data.length / 2);
  const median = (differences[half] + differences[data.length - 1 - half]) / 2;
  $("summary").textContent = same()
    ? "Median av parade skillnader " +
      sign(median) +
      (s.bulk ? " log₂" : " pe") +
      " · A högre hos " +
      differences.filter((x) => x > 0).length +
      " av " +
      data.length +
      " personer"
    : mode === "TN"
      ? "Blå cirkel visar tumör, grön romb visar " +
        label("N").toLowerCase() +
        "."
      : "Grå punkter visar övriga prover i gruppen.";
  const max = Math.max(
    1,
    Math.ceil(Math.max(...data.flatMap((r) => r.slice(1, 3)))),
  );
  $("title").textContent = same()
    ? "Matchade prover per person"
    : "Fördelning per prov";
  $("scale").textContent = "0 – " + fmt(max) + (s.bulk ? " log₂" : unit());
  $("chart").replaceChildren();
  for (const [id, u, v, active] of data) {
    const row = document.createElement("div");
    row.className = "plot" + (active ? " active" : "");
    const name = document.createElement("span"),
      track = document.createElement("div"),
      nums = document.createElement("span");
    name.textContent = id;
    track.className = "track";
    if (same()) {
      const line = document.createElement("b");
      line.style.left = (Math.min(u, v) / max) * 100 + "%";
      line.style.width = (Math.abs(u - v) / max) * 100 + "%";
      track.append(line);
    }
    for (const [k, z] of [u, v].entries())
      if (z !== null) {
        const dot = document.createElement("i");
        dot.style.left = (z / max) * 100 + "%";
        if (k) dot.className = "teal";
        if (mode !== "TN" && !active) dot.style.background = "#889cae";
        track.append(dot);
      }
    nums.textContent =
      [u, v]
        .filter((z) => z !== null)
        .map(fmt)
        .join(" / ") + unit();
    row.append(name, track, nums);
    $("chart").append(row);
  }
  $("note").textContent =
    s.note +
    " " +
    (s.bulk ? "" : "Andel celler med båda RNA-signalerna över noll. ") +
    (Math.min(selected(0).n, selected(1).n) < 20 && !s.bulk
      ? "Minst ett prov har färre än 20 celler. Tolka försiktigt."
      : "");
}
function show(title) {
  $("content").replaceChildren();
  if (title === "help")
    $("content").append($("manual").content.cloneNode(true));
  else {
    const h = document.createElement("h2");
    h.textContent = "Datakällor";
    $("content").append(h);
    for (const [id, study] of Object.entries(studies)) {
      const p = document.createElement("p"),
        a = document.createElement("a");
      a.href = study.source.startsWith("GSE")
        ? "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=" + study.source
        : "https://doi.org/" + study.source;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = study.source;
      p.append(study.title + " · ", a);
      $("content").append(p);
    }
    const p = document.createElement("p");
    p.textContent =
      "Vissa urval överlappar. Summera inte mellan vyer. Studien GSE144236 saknar symbolen BEX3, så två genpar har uteslutits.";
    $("content").append(p);
  }
  $("modal").showModal();
}
$("save").onclick = () => {
  const data = [
    [
      "Studie",
      "Urval",
      "Prov_A",
      "Typ_A",
      "Prov_B",
      "Typ_B",
      "Parat",
      "Gen",
      "A",
      "B",
      "A_minus_B",
      "Enhet",
      "Antal_A",
      "Celler_A",
      "Antal_B",
      "Celler_B",
    ],
  ];
  for (const { g, x, y, d } of visible)
    data.push([
      s.source,
      s.title,
      $("a").value,
      label(mode[0]),
      $("b").value,
      label(mode[1]),
      same() ? "Ja" : "Nej",
      g,
      ...[x, y, d].map((z) => z.toFixed(6).replace(".", ",")),
      s.bulk ? "log2(CPM+1)" : "% / differens i pe",
      ...selectedCounts(g),
    ]);
  const csv = data
    .map((row) =>
      row.map((v) => '"' + String(v).replaceAll('"', '""') + '"').join(";"),
    )
    .join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8" }),
  );
  link.download = "RK-" + s.source.replaceAll("/", "-") + "-" + mode + ".csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1500);
};
function selectedCounts(g) {
  return s.bulk
    ? ["", "", "", ""]
    : [0, 1].flatMap((i) => [selected(i).v[g], selected(i).n]);
}
$("study").onchange = changeStudy;
$("a").onchange = () => syncB();
$("lock").onchange = () => syncB(true);
$("b").onchange = $("order").onchange = $("query").oninput = render;
$("help").onclick = () => show("help");
$("sources").onclick = () => show("sources");
document.addEventListener("keydown", (e) => {
  if ($("modal").open || e.ctrlKey || e.altKey || e.metaKey) return;
  if (e.key === "F1" || (e.key === "?" && e.target !== $("query"))) {
    e.preventDefault();
    show("help");
  }
  if (e.key === "/" && e.target !== $("query")) {
    e.preventDefault();
    $("query").focus();
  }
});
options(
  $("study"),
  Object.entries(studies).map(([id, r]) => [id, r.title]),
);
changeStudy();
