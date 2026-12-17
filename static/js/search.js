/* First-letters search, same rule as the Assign Fee page. */
(function () {
  const norm = (s) => s.toLowerCase().split(/\s+/).filter(Boolean);

  function startsWithWord(text, word) {
    const low = (text || "").trim().toLowerCase();
    if (low.startsWith(word)) return true;
    return low.split(/[^a-z0-9\u0600-\u06ff]+/).some((tok) => tok.startsWith(word));
  }

  // 1) Lists that are fully on the page: hide the rows that do not match.
  document.querySelectorAll("[data-filter]").forEach((bar) => {
    const target = document.querySelector(bar.dataset.filter);
    if (!target) return;
    const rows = Array.from(target.querySelectorAll("[data-row]"));
    const inputs = Array.from(bar.querySelectorAll("input[data-field]"));
    const empty = bar.querySelector("[data-no-match]");
    function apply() {
      const shown = rows.filter((row) => {
        const ok = inputs.every((i) =>
          norm(i.value).every((w) => startsWithWord(row.getAttribute("data-" + i.dataset.field), w)));
        row.classList.toggle("d-none", !ok);
        return ok;
      });
      // printed result cards: no blank page after the last visible card
      rows.forEach((row) => { if (row.hasAttribute("data-card")) row.classList.toggle("page-break", row !== shown[shown.length - 1]); });
      if (empty) empty.classList.toggle("d-none", shown.length > 0 || rows.length === 0);
    }
    inputs.forEach((i) => {
      i.addEventListener("input", apply);
      i.addEventListener("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });
    });
    apply();
  });

  // 2) Lists with pages: ask the server while typing, so every page is searched.
  const form = document.querySelector("form[data-live]");
  const results = document.querySelector("[data-live-results]");
  if (!form || !results) return;
  let timer, controller;

  async function load() {
    clearTimeout(timer);
    if (controller) controller.abort();
    controller = new AbortController();
    const url = location.pathname + "?" + new URLSearchParams(new FormData(form)).toString();
    try {
      const res = await fetch(url, { signal: controller.signal });
      const doc = new DOMParser().parseFromString(await res.text(), "text/html");
      const fresh = doc.querySelector("[data-live-results]");
      if (!res.ok || !fresh) { location.href = url; return; }
      results.innerHTML = fresh.innerHTML;
      history.replaceState(null, "", url);
    } catch (err) {
      if (err.name !== "AbortError") location.href = url;
    }
  }

  form.addEventListener("input", (e) => {
    if (e.target.matches("input[type=text], input:not([type])")) {
      clearTimeout(timer);
      timer = setTimeout(load, 250);
    }
  });
  form.addEventListener("change", (e) => { if (e.target.matches("select")) load(); });
  form.addEventListener("submit", (e) => { e.preventDefault(); load(); });
})();
