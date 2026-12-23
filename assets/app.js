(function () {
  "use strict";

  const GROUPS = [
    { kind: "gateway", label: "Gateway", hint: "cổng định tuyến LLM / bot / API" },
    { kind: "bridge", label: "Bridge", hint: "cầu nối tới Revit, MCP, Obsidian…" },
    { kind: "tunnel", label: "Tunnel", hint: "đưa dịch vụ cục bộ ra Internet" },
    { kind: "infra", label: "Hạ tầng", hint: "server tĩnh, đồng bộ file" },
  ];

  const state = { data: null, kind: "all", query: "" };

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function fmtTime(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const p = (n) => String(n).padStart(2, "0");
    return `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
  }

  function renderStats(data) {
    const box = document.getElementById("stats");
    box.textContent = "";
    const items = [
      ["Dịch vụ", data.counts.total, ""],
      ["Đang chạy", data.counts.active, "on"],
      ["Không chạy", data.counts.down, "off"],
      ["Cổng đang mở", data.counts.ports, "on"],
      ["Gateway", data.services.filter((s) => s.kind === "gateway").length, ""],
      ["Bridge", data.services.filter((s) => s.kind === "bridge").length, ""],
    ];
    items.forEach(([label, val, cls]) => {
      const s = el("div", "stat " + cls);
      s.appendChild(el("span", null, label + " "));
      s.appendChild(el("b", null, String(val)));
      box.appendChild(s);
    });
  }

  function matches(svc, q) {
    if (!q) return true;
    const hay = [
      svc.name,
      svc.kind,
      svc.endpoint,
      svc.owner,
      svc.purpose,
      svc.protocol,
      svc.config,
      (svc.ports || []).join(" "),
      (svc.roles || []).join(" "),
      (svc.checks || []).map((c) => c.process || "").join(" "),
    ].join(" ").toLowerCase();
    return hay.includes(q);
  }

  function portChip(check) {
    const up = check.tcp;
    const chip = el("span", "port " + (up ? "live" : "dead"));
    chip.appendChild(document.createTextNode(":" + check.port));
    if (up) {
      const bits = [];
      if (check.http && check.http.status) bits.push("HTTP " + check.http.status);
      if (check.ms) bits.push(check.ms + "ms");
      if (bits.length) chip.appendChild(el("small", null, " " + bits.join(" · ")));
    }
    chip.title = up
      ? `${check.label || "port"}: đang mở${check.process ? " — " + check.process : ""}${check.pid ? " (PID " + check.pid + ")" : ""}`
      : `${check.label || "port"}: đóng`;
    return chip;
  }

  function row(key, value, mono) {
    const r = el("div", "row");
    r.appendChild(el("span", "k", key));
    r.appendChild(el("span", "v" + (mono ? " mono" : ""), value));
    return r;
  }

  function card(svc) {
    const c = el("article", "card" + (svc.state === "down" ? " is-down" : ""));

    const top = el("div", "card-top");
    top.appendChild(el("h3", "name", svc.name));
    const st = el("span", "state " + (svc.state === "active" ? "ok" : "down"));
    st.appendChild(el("span", "dot"));
    st.appendChild(document.createTextNode(svc.state === "active" ? (svc.stdio ? "sẵn sàng" : "đang chạy") : "không chạy"));
    top.appendChild(st);
    c.appendChild(top);

    c.appendChild(el("p", "purpose", svc.purpose));

    if (svc.checks && svc.checks.length) {
      const ports = el("div", "ports");
      svc.checks.forEach((ch) => ports.appendChild(portChip(ch)));
      c.appendChild(ports);
    }

    const rows = el("div", "rows");
    rows.appendChild(row("Endpoint", svc.endpoint, true));
    rows.appendChild(row("Giao thức", svc.protocol));
    rows.appendChild(row("Tiến trình", svc.owner));
    rows.appendChild(row("Cấu hình", svc.config));
    const live = (svc.checks || []).filter((c) => c.tcp && c.process).map((c) => `${c.process} (PID ${c.pid})`);
    if (live.length) rows.appendChild(row("Đang giữ cổng", [...new Set(live)].join(", ")));
    const snips = (svc.checks || []).filter((c) => c.http && c.http.snippet).map((c) => c.http.snippet);
    if (snips.length) rows.appendChild(row("Phản hồi", snips[0].slice(0, 120), true));
    c.appendChild(rows);

    if (svc.roles && svc.roles.length) {
      const roles = el("div", "roles");
      svc.roles.forEach((r) => roles.appendChild(el("span", "role", r)));
      c.appendChild(roles);
    }
    return c;
  }

  function render() {
    const root = document.getElementById("sections");
    root.textContent = "";
    if (!state.data) return;
    const q = state.query.trim().toLowerCase();
    let shown = 0;

    GROUPS.forEach((g) => {
      if (state.kind !== "all" && state.kind !== g.kind) return;
      const items = state.data.services.filter((s) => s.kind === g.kind && matches(s, q));
      if (!items.length) return;
      shown += items.length;

      const sec = el("section", "sec");
      const head = el("div", "sec-head");
      head.appendChild(el("h2", null, g.label));
      const active = items.filter((s) => s.state === "active").length;
      head.appendChild(el("span", null, `${active}/${items.length} đang chạy · ${g.hint}`));
      sec.appendChild(head);

      const grid = el("div", "grid");
      items.sort((a, b) => (a.state === b.state ? 0 : a.state === "active" ? -1 : 1));
      items.forEach((s) => grid.appendChild(card(s)));
      sec.appendChild(grid);
      root.appendChild(sec);
    });

    if (!shown) {
      root.appendChild(el("p", "empty", "Không có dịch vụ nào khớp bộ lọc / từ khoá."));
    }
  }

  function bind() {
    document.getElementById("filters").addEventListener("click", (ev) => {
      const btn = ev.target.closest(".chip");
      if (!btn) return;
      state.kind = btn.dataset.kind;
      document.querySelectorAll("#filters .chip").forEach((b) => b.classList.toggle("active", b === btn));
      render();
    });
    document.getElementById("search").addEventListener("input", (ev) => {
      state.query = ev.target.value;
      render();
    });
  }

  function boot(data) {
    state.data = data;
    document.getElementById("meta").textContent =
      `Quét lúc ${fmtTime(data.generated_at)} · ${data.counts.total} dịch vụ · ${data.counts.active} đang chạy · ${data.counts.ports} cổng mở`;
    document.getElementById("hostname").textContent = data.host || "local";
    renderStats(data);
    render();
  }

  document.addEventListener("DOMContentLoaded", () => {
    bind();
    document.querySelector('#filters .chip[data-kind="all"]').classList.add("active");
    fetch("assets/services.json?t=" + Date.now(), { cache: "no-store" })
      .then((r) => {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(boot)
      .catch((err) => {
        document.getElementById("meta").textContent =
          "Không đọc được assets/services.json — " + err.message + ". Chạy python scripts/scan.py rồi push lại.";
      });
  });
})();
