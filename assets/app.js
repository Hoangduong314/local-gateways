(function () {
  "use strict";

  const KIND_LABEL = { gateway: "Gateway", bridge: "Bridge", tunnel: "Tunnel", infra: "Hạ tầng" };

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
      KIND_LABEL[svc.kind] || svc.kind,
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

  function portCell(svc) {
    const td = el("td", "c-ports");
    const checks = svc.checks || [];
    if (!checks.length) {
      td.appendChild(el("span", "muted", svc.stdio ? "stdio" : "—"));
      return td;
    }
    checks.forEach((ch) => {
      const chip = el("span", "port " + (ch.tcp ? "live" : "dead"));
      chip.appendChild(document.createTextNode(":" + ch.port));
      if (ch.tcp) {
        const bits = [];
        if (ch.http && ch.http.status) bits.push("HTTP " + ch.http.status);
        if (ch.ms) bits.push(ch.ms + "ms");
        if (bits.length) chip.appendChild(el("small", null, " " + bits.join(" · ")));
      }
      chip.title = ch.tcp
        ? `${ch.label || "port"}: đang mở${ch.process ? " — " + ch.process : ""}${ch.pid ? " (PID " + ch.pid + ")" : ""}`
        : `${ch.label || "port"}: đóng`;
      td.appendChild(chip);
    });
    return td;
  }

  function statusCell(svc) {
    const td = el("td", "c-state");
    const up = svc.state === "active";
    const st = el("span", "state " + (up ? "ok" : "down"));
    st.appendChild(el("span", "dot"));
    st.appendChild(document.createTextNode(up ? (svc.stdio ? "sẵn sàng" : "đang chạy") : "không chạy"));
    td.appendChild(st);
    return td;
  }

  function row(svc) {
    const tr = el("tr", svc.state === "down" ? "is-down" : "");
    tr.appendChild(statusCell(svc));

    const tdName = el("td", "c-name");
    tdName.appendChild(el("div", "name", svc.name));
    const metaParts = [];
    (svc.checks || []).filter((c) => c.tcp && c.process).forEach((c) => {
      const s = `${c.process} (PID ${c.pid})`;
      if (!metaParts.includes(s)) metaParts.push(s);
    });
    if (metaParts.length) tdName.appendChild(el("div", "sub", metaParts.join(", ")));
    const snips = (svc.checks || []).filter((c) => c.http && c.http.snippet).map((c) => c.http.snippet);
    if (snips.length) tdName.appendChild(el("div", "sub mono", snips[0].slice(0, 60)));
    tr.appendChild(tdName);

    const tdEndpoint = el("td", "c-endpoint");
    tdEndpoint.appendChild(el("div", "mono", svc.endpoint));
    tdEndpoint.appendChild(el("div", "sub", svc.protocol));
    tr.appendChild(tdEndpoint);

    tr.appendChild(portCell(svc));

    const tdKind = el("td", "c-kind");
    tdKind.appendChild(el("span", "kind kind-" + svc.kind, KIND_LABEL[svc.kind] || svc.kind));
    tr.appendChild(tdKind);

    const tdPurpose = el("td", "c-purpose");
    tdPurpose.appendChild(el("div", null, svc.purpose));
    tdPurpose.appendChild(el("div", "sub", svc.owner + " · " + svc.config));
    tr.appendChild(tdPurpose);

    return tr;
  }

  function render() {
    const root = document.getElementById("sections");
    root.textContent = "";
    if (!state.data) return;
    const q = state.query.trim().toLowerCase();

    const items = state.data.services
      .filter((s) => (state.kind === "all" || s.kind === state.kind) && matches(s, q))
      .sort((a, b) => (a.state === b.state ? 0 : a.state === "active" ? -1 : 1));

    if (!items.length) {
      root.appendChild(el("p", "empty", "Không có dịch vụ nào khớp bộ lọc / từ khoá."));
      return;
    }

    const wrap = el("div", "table-wrap");
    const table = el("table", "svc");
    const thead = el("thead");
    const hr = el("tr");
    [
      ["Trạng thái", "c-state"],
      ["Dịch vụ", "c-name"],
      ["Endpoint / Giao thức", "c-endpoint"],
      ["Cổng", "c-ports"],
      ["Loại", "c-kind"],
      ["Mục đích · tiến trình · cấu hình", "c-purpose"],
    ].forEach(([t, cls]) => hr.appendChild(el("th", cls, t)));
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = el("tbody");
    items.forEach((s) => tbody.appendChild(row(s)));
    table.appendChild(tbody);
    wrap.appendChild(table);
    root.appendChild(wrap);

    const shown = el("p", "shown", `Hiển thị ${items.length}/${state.data.services.length} dịch vụ`);
    root.appendChild(shown);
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
