const byId = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("zh-CN");
const dateFormat = new Intl.DateTimeFormat("zh-CN", {
  dateStyle: "long",
  timeZone: "Asia/Shanghai",
});
const PAGE_SIZE = 20;
const form = byId("filters");
const query = byId("query");
const access = byId("access");
const provider = byId("provider");
const clearFilters = byId("clear-filters");
const previous = byId("previous");
const next = byId("next");
const resultBody = byId("results");
const dialog = byId("detail");
let catalog = [];
let matches = [];
let page = 1;

function normalize(value) {
  return value.normalize("NFKC").toLowerCase().trim();
}

function displayCount(value) {
  return Number.isSafeInteger(value) ? number.format(value) : "未标注";
}

function listOptions(select, values) {
  const sorted = [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b, "zh-CN"));
  for (const value of sorted) select.add(new Option(value, value));
}

function applyFilters() {
  const terms = normalize(query.value).split(/\s+/).filter(Boolean);
  matches = catalog.filter(({ record, search }) =>
    (!access.value || record.access === access.value) &&
    (!provider.value || record.provider === provider.value) &&
    terms.every((term) => search.includes(term))
  );
  page = 1;
  clearFilters.disabled = !query.value && !access.value && !provider.value;
  renderResults();
}

function showDetails(record) {
  byId("detail-title").textContent = record.title || "未命名资源";
  const values = [
    ["资源编码", record.sourceCode],
    ["提供单位", record.provider],
    ["所属地区", record.regionName],
    ["数据类型", record.dataType],
    ["开放方式", record.access],
    ["数据行数", displayCount(record.dataCount)],
  ];
  const fields = byId("detail-fields");
  fields.replaceChildren();
  for (const [name, value] of values) {
    const term = document.createElement("dt");
    term.textContent = name;
    const description = document.createElement("dd");
    description.textContent = value || "未标注";
    fields.append(term, description);
  }
  dialog.showModal();
}

function tableRow(record) {
  const row = document.createElement("tr");
  const resource = row.insertCell();
  const title = document.createElement("button");
  title.type = "button";
  title.className = "record-title";
  title.textContent = record.title || "未命名资源";
  title.addEventListener("click", () => showDetails(record));
  const code = document.createElement("span");
  code.className = "record-code";
  code.textContent = record.sourceCode;
  resource.append(title, code);
  row.insertCell().textContent = record.provider || "未标注";
  const tag = document.createElement("span");
  tag.className = "tag";
  if (record.access === "无条件开放") tag.classList.add("tag-open");
  if (record.access === "受限开放") tag.classList.add("tag-restricted");
  tag.textContent = record.access;
  row.insertCell().append(tag);
  const count = row.insertCell();
  count.className = "count";
  count.textContent = displayCount(record.dataCount);
  return row;
}

function renderResults() {
  const start = (page - 1) * PAGE_SIZE;
  const last = Math.min(start + PAGE_SIZE, matches.length);
  const pages = Math.ceil(matches.length / PAGE_SIZE);
  const hasMatches = matches.length > 0;
  resultBody.replaceChildren(...matches.slice(start, last).map(({ record }) => tableRow(record)));
  byId("status").textContent = hasMatches
    ? "共 " + number.format(matches.length) + " 项 · 当前显示 " + number.format(start + 1) + "–" + number.format(last)
    : "共 0 项";
  byId("table-panel").hidden = !hasMatches;
  byId("empty").hidden = hasMatches;
  byId("empty").textContent = "没有匹配的资源。可以更换关键词或清除筛选。";
  byId("pagination").hidden = pages <= 1;
  byId("position").textContent = "第 " + number.format(page) + " / " + number.format(pages) + " 页";
  previous.disabled = page <= 1;
  next.disabled = page >= pages;
}

query.addEventListener("input", applyFilters);
access.addEventListener("change", applyFilters);
provider.addEventListener("change", applyFilters);
form.addEventListener("submit", (event) => event.preventDefault());
clearFilters.addEventListener("click", () => {
  form.reset();
  applyFilters();
  query.focus();
});
previous.addEventListener("click", () => { page -= 1; renderResults(); });
next.addEventListener("click", () => { page += 1; renderResults(); });

async function load() {
  try {
    const response = await fetch("./data/catalog.json");
    if (!response.ok) throw new Error("HTTP " + response.status);
    const snapshot = await response.json();
    if (!Array.isArray(snapshot.records) || snapshot.records.length !== snapshot.total) {
      throw new Error("Invalid catalog snapshot");
    }
    catalog = snapshot.records.map((record) => ({
      record,
      search: normalize([record.title, record.provider, record.sourceCode].join(" ")),
    }));
    listOptions(access, snapshot.records.map((record) => record.access));
    listOptions(provider, snapshot.records.map((record) => record.provider));
    const openings = new Map();
    for (const record of snapshot.records) {
      openings.set(record.access, (openings.get(record.access) ?? 0) + 1);
    }
    byId("metric-total").textContent = number.format(snapshot.total);
    byId("metric-open").textContent = number.format(openings.get("无条件开放") ?? 0);
    byId("metric-restricted").textContent = number.format(openings.get("受限开放") ?? 0);
    byId("snapshot-date").textContent = "采集于 " + dateFormat.format(new Date(snapshot.retrievedAt));
    for (const control of [query, access, provider]) control.disabled = false;
    byId("download").hidden = false;
    applyFilters();
  } catch (error) {
    console.error("Catalog load failed:", error);
    byId("status").textContent = "目录加载失败";
    byId("empty").textContent = "刷新页面后可重试。";
    byId("empty").hidden = false;
  }
}

load();
