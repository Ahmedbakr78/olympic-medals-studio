/* Small dependency-free SVG chart toolkit used by the dashboard. */
const Charts = (() => {
  const NS = "http://www.w3.org/2000/svg";
  const PRIMARY = "var(--primary)";
  const ACCENT = "var(--accent)";
  const MUTED = "var(--muted)";
  const GOLD = "var(--gold)";
  const SILVER = "var(--silver)";
  const BRONZE = "var(--bronze)";
  const SERIES = [PRIMARY, ACCENT, "#7c9cff", "#e879a6", "#22b8cf", "#a78bfa"];

  function el(tag, attrs = {}, children = []) {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === undefined || v === null) continue;
      node.setAttribute(k, String(v));
    }
    for (const child of [].concat(children)) {
      if (child === null || child === undefined) continue;
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
    return node;
  }
  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function fmt(value, digits = 0) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "–";
    return Number(value).toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: 0 });
  }
  function compact(value) {
    const n = Number(value);
    if (!isFinite(n)) return "–";
    const abs = Math.abs(n);
    if (abs >= 1e12) return (n / 1e12).toFixed(1).replace(/\.0$/, "") + "T";
    if (abs >= 1e9) return (n / 1e9).toFixed(1).replace(/\.0$/, "") + "B";
    if (abs >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M";
    if (abs >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K";
    return fmt(n, abs < 10 ? 2 : 0);
  }
  function niceMax(value) {
    if (!(value > 0)) return 1;
    const exp = Math.floor(Math.log10(value));
    const base = Math.pow(10, exp);
    const scaled = value / base;
    const step = scaled <= 1 ? 1 : scaled <= 2 ? 2 : scaled <= 2.5 ? 2.5 : scaled <= 5 ? 5 : 10;
    return step * base;
  }
  function ticks(max, count = 4) {
    const out = [];
    for (let i = 0; i <= count; i++) out.push((max / count) * i);
    return out;
  }
  function logTicks(min, max) {
    const out = [];
    const lo = Math.floor(Math.log10(Math.max(min, 1)));
    const hi = Math.ceil(Math.log10(Math.max(max, 10)));
    for (let p = lo; p <= hi; p++) {
      const v = Math.pow(10, p);
      if (v >= min * 0.8 && v <= max * 1.2) out.push(v);
    }
    return out;
  }
  function container(host) {
    host.innerHTML = "";
    host.classList.add("chart-host");
    return host;
  }
  function empty(host, message) {
    container(host);
    const div = document.createElement("div");
    div.className = "chart-empty";
    div.innerHTML = `<div><strong>No data for this view</strong><br>${esc(message || "Adjust the filters and try again.")}</div>`;
    host.appendChild(div);
  }
  function makeSvg(width, height) {
    return el("svg", { viewBox: `0 0 ${width} ${height}`, class: "chart-svg", role: "img", "aria-hidden": "false" });
  }
  function axisLabel(x, y, text, anchor = "middle") {
    return el("text", { x, y, "text-anchor": anchor, class: "axis-label" }, text);
  }
  function gridLine(x1, y1, x2, y2) {
    return el("line", { x1, y1, x2, y2, class: "grid-line" });
  }
  function titleNode(text) {
    return el("title", {}, text);
  }
  function legend(host, items) {
    const wrap = document.createElement("div");
    wrap.className = "chart-legend";
    for (const item of items) {
      const span = document.createElement("span");
      span.innerHTML = `<i class="legend-swatch" style="background:${item.color}"></i>${esc(item.label)}`;
      wrap.appendChild(span);
    }
    host.appendChild(wrap);
  }

  function hbar(host, items, opts = {}) {
    if (!items || !items.length) return empty(host, opts.empty);
    container(host);
    const width = 720;
    const rowH = opts.rowH || 26;
    const margin = { l: opts.labelWidth || 168, r: 84, t: 6, b: 24 };
    const height = margin.t + margin.b + items.length * rowH;
    const max = niceMax(Math.max(...items.map((d) => Number(d.value) || 0)));
    const plotW = width - margin.l - margin.r;
    const svg = makeSvg(width, height);
    for (const t of ticks(max, 3)) {
      const x = margin.l + (t / max) * plotW;
      svg.appendChild(gridLine(x, margin.t, x, height - margin.b));
      svg.appendChild(axisLabel(x, height - 8, opts.tickFormat ? opts.tickFormat(t) : compact(t)));
    }
    items.forEach((item, i) => {
      const y = margin.t + i * rowH;
      const value = Number(item.value) || 0;
      const w = Math.max(2, (value / max) * plotW);
      const label = String(item.label ?? "");
      const short = label.length > 24 ? label.slice(0, 23) + "…" : label;
      svg.appendChild(el("text", { x: margin.l - 8, y: y + rowH / 2 + 4, "text-anchor": "end" }, short));
      const rect = el("rect", {
        x: margin.l, y: y + 5, width: w, height: rowH - 10, rx: 4,
        class: opts.accentFirst && i === 0 ? "bar bar--accent" : "bar",
      });
      rect.appendChild(titleNode(`${label}: ${fmt(value, opts.digits ?? 2)}${opts.unit || ""}`));
      svg.appendChild(rect);
      svg.appendChild(el("text", {
        x: margin.l + w + 6, y: y + rowH / 2 + 4, class: "value-label",
      }, `${fmt(value, opts.digits ?? 2)}${opts.unit || ""}`));
    });
    host.appendChild(svg);
  }

  function bar(host, items, opts = {}) {
    if (!items || !items.length) return empty(host, opts.empty);
    container(host);
    const width = 720;
    const height = opts.height || 260;
    const margin = { l: 46, r: 10, t: 14, b: opts.rotate ? 54 : 34 };
    const plotW = width - margin.l - margin.r;
    const plotH = height - margin.t - margin.b;
    const max = niceMax(Math.max(...items.map((d) => Number(d.value) || 0)));
    const svg = makeSvg(width, height);
    for (const t of ticks(max, 4)) {
      const y = margin.t + plotH - (t / max) * plotH;
      svg.appendChild(gridLine(margin.l, y, width - margin.r, y));
      svg.appendChild(el("text", { x: margin.l - 6, y: y + 3, "text-anchor": "end" }, opts.tickFormat ? opts.tickFormat(t) : compact(t)));
    }
    const step = plotW / items.length;
    const barW = Math.max(3, Math.min(46, step * 0.68));
    items.forEach((item, i) => {
      const value = Number(item.value) || 0;
      const h = (value / max) * plotH;
      const x = margin.l + i * step + (step - barW) / 2;
      const y = margin.t + plotH - h;
      const rect = el("rect", { x, y: y, width: barW, height: Math.max(1, h), rx: 3, class: i === opts.highlight ? "bar bar--accent" : "bar" });
      rect.appendChild(titleNode(`${item.label}: ${fmt(value, opts.digits ?? 0)}`));
      svg.appendChild(rect);
      if (items.length <= 18) {
        svg.appendChild(el("text", { x: x + barW / 2, y: y - 4, "text-anchor": "middle", class: "value-label" }, fmt(value, opts.digits ?? 0)));
      }
      if (opts.rotate) {
        svg.appendChild(el("text", {
          x: x + barW / 2, y: height - margin.b + 8, "text-anchor": "end",
          transform: `rotate(-35 ${x + barW / 2} ${height - margin.b + 8})`,
        }, String(item.label).slice(0, 14)));
      } else if (items.length <= 14) {
        svg.appendChild(el("text", { x: x + barW / 2, y: height - 10, "text-anchor": "middle" }, String(item.label).slice(0, 10)));
      }
    });
    host.appendChild(svg);
  }

  function line(host, series, labels, opts = {}) {
    if (!series || !series.length || !labels || !labels.length) return empty(host, opts.empty);
    container(host);
    const width = 720;
    const height = opts.height || 280;
    const margin = { l: 52, r: 14, t: 14, b: 38 };
    const plotW = width - margin.l - margin.r;
    const plotH = height - margin.t - margin.b;
    const all = series.flatMap((s) => s.values.filter((v) => v !== null && v !== undefined && !Number.isNaN(Number(v))).map(Number));
    const max = niceMax(Math.max(...all, 1));
    const svg = makeSvg(width, height);
    for (const t of ticks(max, 4)) {
      const y = margin.t + plotH - (t / max) * plotH;
      svg.appendChild(gridLine(margin.l, y, width - margin.r, y));
      svg.appendChild(el("text", { x: margin.l - 6, y: y + 3, "text-anchor": "end" }, opts.tickFormat ? opts.tickFormat(t) : compact(t)));
    }
    const xAt = (i) => margin.l + (labels.length === 1 ? plotW / 2 : (i / (labels.length - 1)) * plotW);
    const labelEvery = Math.max(1, Math.ceil(labels.length / 10));
    labels.forEach((label, i) => {
      if (i % labelEvery === 0 || i === labels.length - 1) {
        svg.appendChild(el("text", { x: xAt(i), y: height - 12, "text-anchor": "middle" }, String(label)));
      }
    });
    series.forEach((s, si) => {
      const color = s.color || SERIES[si % SERIES.length];
      let segment = [];
      const flush = () => {
        if (segment.length > 1) {
          svg.appendChild(el("path", { d: segment.map((p, i) => `${i ? "L" : "M"}${p.x},${p.y}`).join(" "), class: "line-path", style: `stroke:${color}` }));
        }
        segment = [];
      };
      s.values.forEach((raw, i) => {
        if (raw === null || raw === undefined || Number.isNaN(Number(raw))) { flush(); return; }
        const x = xAt(i);
        const y = margin.t + plotH - (Number(raw) / max) * plotH;
        segment.push({ x, y });
        if (labels.length <= 40) {
          const dot = el("circle", { cx: x, cy: y, r: 2.6, class: "dot", style: `stroke:${color}` });
          dot.appendChild(titleNode(`${labels[i]} - ${s.name}: ${fmt(raw, opts.digits ?? 0)}`));
          svg.appendChild(dot);
        }
      });
      flush();
    });
    host.appendChild(svg);
    if (series.length > 1) legend(host, series.map((s, i) => ({ label: s.name, color: s.color || SERIES[i % SERIES.length] })));
  }

  function scatter(host, points, opts = {}) {
    if (!points || !points.length) return empty(host, opts.empty);
    container(host);
    const width = 720;
    const height = opts.height || 300;
    const margin = { l: 56, r: 16, t: 14, b: 40 };
    const plotW = width - margin.l - margin.r;
    const plotH = height - margin.t - margin.b;
    const useLog = !!opts.logX;
    const xs = points.map((p) => Number(p.x)).filter((v) => isFinite(v) && (!useLog || v > 0));
    const ys = points.map((p) => Number(p.y)).filter((v) => isFinite(v));
    const xMin = Math.min(...xs), xMax = Math.max(...xs);
    const yMax = niceMax(Math.max(...ys, 1));
    const xScale = (v) => {
      if (useLog) {
        const lo = Math.log10(Math.max(xMin, 1)), hi = Math.log10(Math.max(xMax, 10));
        return margin.l + ((Math.log10(Math.max(v, 1)) - lo) / Math.max(hi - lo, 1e-9)) * plotW;
      }
      return margin.l + ((v - xMin) / Math.max(xMax - xMin, 1e-9)) * plotW;
    };
    const yScale = (v) => margin.t + plotH - (v / yMax) * plotH;
    const svg = makeSvg(width, height);
    for (const t of ticks(yMax, 4)) {
      const y = yScale(t);
      svg.appendChild(gridLine(margin.l, y, width - margin.r, y));
      svg.appendChild(el("text", { x: margin.l - 6, y: y + 3, "text-anchor": "end" }, opts.yFormat ? opts.yFormat(t) : compact(t)));
    }
    const xTicks = useLog ? logTicks(xMin, xMax) : ticks(xMax, 4).map((t) => xMin + t);
    for (const t of xTicks) {
      const x = xScale(t);
      svg.appendChild(gridLine(x, margin.t, x, height - margin.b));
      svg.appendChild(el("text", { x, y: height - 12, "text-anchor": "middle" }, opts.xFormat ? opts.xFormat(t) : compact(t)));
    }
    if (opts.xLabel) svg.appendChild(axisLabel(margin.l + plotW / 2, height - 1, opts.xLabel));
    if (opts.yLabel) svg.appendChild(el("text", { x: 12, y: margin.t + plotH / 2, transform: `rotate(-90 12 ${margin.t + plotH / 2})`, "text-anchor": "middle", class: "axis-label" }, opts.yLabel));
    const sorted = [...points].sort((a, b) => Number(b.y) - Number(a.y));
    points.forEach((p) => {
      const x = xScale(Number(p.x));
      const y = yScale(Number(p.y));
      if (!isFinite(x) || !isFinite(y)) return;
      const dot = el("circle", { cx: x, cy: y, r: p.highlight ? 5 : 3.2, class: "dot", style: `stroke:${p.highlight ? ACCENT : PRIMARY}; fill:${p.highlight ? ACCENT : "var(--surface)"}` });
      dot.appendChild(titleNode(`${p.label}: x ${compact(p.x)}, y ${fmt(p.y)}`));
      svg.appendChild(dot);
      if (p.highlight || sorted.slice(0, 3).includes(p)) {
        svg.appendChild(el("text", { x: x + 6, y: y - 4, class: "value-label", style: p.highlight ? `fill:${ACCENT}` : "" }, String(p.label).slice(0, 18)));
      }
    });
    host.appendChild(svg);
  }

  function stackedBar(host, rows, keys, opts = {}) {
    if (!rows || !rows.length) return empty(host, opts.empty);
    container(host);
    const colors = opts.colors || [GOLD, SILVER, BRONZE];
    const width = 720;
    const height = opts.height || 280;
    const margin = { l: 42, r: 12, t: 14, b: 52 };
    const plotW = width - margin.l - margin.r;
    const plotH = height - margin.t - margin.b;
    const totals = rows.map((r) => keys.reduce((sum, k) => sum + (Number(r[k]) || 0), 0));
    const max = niceMax(Math.max(...totals, 1));
    const svg = makeSvg(width, height);
    for (const t of ticks(max, 4)) {
      const y = margin.t + plotH - (t / max) * plotH;
      svg.appendChild(gridLine(margin.l, y, width - margin.r, y));
      svg.appendChild(el("text", { x: margin.l - 6, y: y + 3, "text-anchor": "end" }, compact(t)));
    }
    const step = plotW / rows.length;
    const barW = Math.max(4, Math.min(38, step * 0.64));
    rows.forEach((row, i) => {
      let acc = 0;
      const x = margin.l + i * step + (step - barW) / 2;
      keys.forEach((key, ki) => {
        const value = Number(row[key]) || 0;
        if (value <= 0) return;
        const h = (value / max) * plotH;
        const y = margin.t + plotH - acc - h;
        const rect = el("rect", { x, y, width: barW, height: h, style: `fill:${colors[ki % colors.length]}` });
        rect.appendChild(titleNode(`${row.label} - ${key}: ${fmt(value)}`));
        svg.appendChild(rect);
        acc += h;
      });
      const every = Math.max(1, Math.ceil(rows.length / 12));
      if (i % every === 0 || rows.length <= 14) {
        svg.appendChild(el("text", {
          x: x + barW / 2, y: height - margin.b + 10, "text-anchor": "end",
          transform: `rotate(-38 ${x + barW / 2} ${height - margin.b + 10})`,
        }, String(row.label)));
      }
    });
    host.appendChild(svg);
    legend(host, keys.map((k, i) => ({ label: k[0].toUpperCase() + k.slice(1), color: colors[i % colors.length] })));
  }

  return { hbar, bar, line, scatter, stackedBar, fmt, compact, esc, SERIES };
})();
