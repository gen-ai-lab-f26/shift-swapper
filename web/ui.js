/* CoverMe: the shared icons and initials avatars for every page.
 *
 * Served by app.py at /assets/ui.js. Plain JavaScript, no downloads: every icon and avatar is
 * drawn here as inline SVG, so the pages work offline and look the same on every computer.
 *
 *   UI.icon("check")            -> a small line icon (<svg>), sized to the text around it
 *   UI.withIcon(el, "check", t) -> puts an icon and the text t inside el, returns el
 *   UI.avatar(name)             -> a round avatar with the person's initials ("GM" for the GM)
 *   UI.paintAvatar(el, name)    -> draws that avatar inside an existing element
 *   <i data-icon="chat"></i>    -> written in the HTML, replaced by the icon when this file loads
 *
 * Style: simple one-colour line icons (24x24 grid, no fills). They take the colour of the text
 * around them (currentColor), so every page stays in its one accent colour. No clip art.
 */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const p = (d) => ["path", { d }];
  const c = (cx, cy, r) => ["circle", { cx, cy, r }];
  const r = (x, y, width, height, rx) => ["rect", { x, y, width, height, rx }];

  // ---------- Icons: each one is a list of line shapes on a 24x24 grid ----------
  const ICONS = {
    swap: [p("M16 3l4 4-4 4"), p("M20 7H4"), p("M8 21l-4-4 4-4"), p("M4 17h16")],
    chat: [p("M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z")],
    send: [p("M22 2 11 13"), p("M22 2 15 22l-4-9-9-4z")],
    check: [p("M20 6 9 17l-5-5")],
    "check-circle": [c(12, 12, 10), p("M8 12.5l2.7 2.7L16 10")],
    clock: [c(12, 12, 10), p("M12 6v6l4 2")],
    lifebuoy: [c(12, 12, 10), c(12, 12, 4), p("M4.93 4.93l4.24 4.24"), p("M14.83 14.83l4.24 4.24"),
               p("M14.83 9.17l4.24-4.24"), p("M4.93 19.07l4.24-4.24")],
    alert: [p("M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"),
            p("M12 9v4"), p("M12 17h.01")],
    hand: [p("M18 11V6a2 2 0 0 0-4 0v5"), p("M14 10V4a2 2 0 0 0-4 0v6"), p("M10 10.5V6a2 2 0 0 0-4 0v8"),
           p("M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-6-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15")],
    inbox: [p("M22 12h-6l-2 3h-4l-2-3H2"),
            p("M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z")],
    users: [p("M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"), c(9, 7, 4), p("M22 21v-2a4 4 0 0 0-3-3.87"), p("M16 3.13a4 4 0 0 1 0 7.75")],
    sparkle: [p("M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"), p("M19 17v4"), p("M17 19h4")],
    "thumbs-up": [p("M7 10v12"),
                  p("M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88z")],
    frown: [c(12, 12, 10), p("M16 16s-1.5-2-4-2-4 2-4 2"), p("M9 9h.01"), p("M15 9h.01")],
    folder: [p("M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2z")],
    help: [c(12, 12, 10), p("M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"), p("M12 17h.01")],
    "wifi-off": [p("M2 2l20 20"), p("M8.5 16.5a5 5 0 0 1 7 0"), p("M2 8.82a15 15 0 0 1 4.17-2.65"),
                 p("M10.66 5c4-.36 8.14.9 11.34 3.76"), p("M16.85 11.25a10 10 0 0 1 2.22 1.68"),
                 p("M5 13a10 10 0 0 1 5.24-2.76"), p("M12 20h.01")],
    thermometer: [p("M14 4v10.54a4 4 0 1 1-4 0V4a2 2 0 0 1 4 0z")],
    home: [p("M3 10.5 12 3l9 7.5"), p("M5 9.5V20a1 1 0 0 0 1 1h4v-6h4v6h4a1 1 0 0 0 1-1V9.5")],
    car: [p("M19 17h2v-5l-2.5-5.5A2 2 0 0 0 16.7 5H7.3a2 2 0 0 0-1.8 1.5L3 12v5h2"), p("M9 17h6"), c(7, 17, 2), c(17, 17, 2)],
    book: [p("M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20")],
    calendar: [r(3, 4, 18, 18, 2), p("M16 2v4"), p("M8 2v4"), p("M3 10h18")],
    refresh: [p("M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"), p("M3 3v5h5"),
              p("M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"), p("M16 16h5v5")],
    "arrow-right": [p("M5 12h14"), p("M12 5l7 7-7 7")],
    lock: [r(3, 11, 18, 11, 2), p("M7 11V7a5 5 0 0 1 10 0v4")],
    award: [c(12, 8, 6), p("M15.48 12.89 17 22l-5-3-5 3 1.52-9.11")],
    coffee: [p("M17 8h1a4 4 0 1 1 0 8h-1"), p("M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4z"), p("M6 2v2"), p("M10 2v2"), p("M14 2v2")],
    register: [r(3, 10, 18, 11, 2), r(6, 3, 8, 5, 1), p("M10 8v2"), p("M3 15h18"), p("M7 18h.01"), p("M12 18h.01"), p("M17 18h.01")],
    chef: [p("M6 13.87A4 4 0 0 1 7.41 6a5.11 5.11 0 0 1 1.05-1.54 5 5 0 0 1 7.08 0A5.11 5.11 0 0 1 16.59 6 4 4 0 0 1 18 13.87V21H6z"), p("M6 17h12")],
    info: [c(12, 12, 10), p("M12 16v-4"), p("M12 8h.01")],
  };

  function svg(tag, attrs) {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    return e;
  }

  function draw(parent, shapes) {
    shapes.forEach(([tag, attrs]) => parent.appendChild(svg(tag, attrs)));
    return parent;
  }

  function icon(name, label) {
    const s = svg("svg", { viewBox: "0 0 24 24", width: "1.15em", height: "1.15em", class: "ic ic-" + name });
    const g = svg("g", { fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round" });
    draw(g, ICONS[name] || ICONS.info);
    s.appendChild(g);
    if (label) {
      s.setAttribute("role", "img");
      s.setAttribute("aria-label", label);
    } else {
      s.setAttribute("aria-hidden", "true");
    }
    return s;
  }

  function withIcon(el, name, text) {
    el.append(icon(name), document.createTextNode(text == null ? "" : text));
    el.classList.add("has-ic");
    return el;
  }

  // ---------- Avatars: each person's initials in a circle, all in the one accent colour ----------
  const displayName = (n) => String(n || "").replace(/\s*\(synthetic\)\s*$/i, "").trim();

  // "Ava (synthetic)" -> "A", "Mary Jo Smith" -> "MS".
  function initialsFor(name) {
    const words = displayName(name).split(/\s+/).filter(Boolean);
    if (!words.length) return "?";
    const first = words[0][0], last = words.length > 1 ? words[words.length - 1][0] : "";
    return (first + last).toUpperCase();
  }

  function avatarSvg(name) {
    const s = svg("svg", { viewBox: "0 0 40 40", width: "100%", height: "100%", "aria-hidden": "true" });
    const gm = name === "GM";
    const text = gm ? "GM" : initialsFor(name);
    s.appendChild(svg("circle", { cx: 20, cy: 20, r: 20, class: gm ? "av-gm" : "av-bg" }));
    const t = svg("text", { x: 20, y: 20, dy: "0.36em", "text-anchor": "middle", class: gm ? "av-gm-ink" : "av-ink",
      "font-size": text.length > 1 ? 14 : 16, "font-weight": 600,
      "font-family": "'IBM Plex Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif" });
    t.textContent = text;
    s.appendChild(t);
    return s;
  }

  function paintAvatar(el, name) {
    el.replaceChildren(avatarSvg(name));
    el.style.background = "transparent";
    el.style.padding = "0";
    el.style.overflow = "hidden";
    el.title = name === "GM" ? "General Manager" : displayName(name);
    return el;
  }

  function avatar(name, cls) {
    const el = document.createElement("div");
    el.className = cls || "avatar";
    el.setAttribute("aria-hidden", "true");
    return paintAvatar(el, name);
  }

  function hydrate(root) {
    (root || document).querySelectorAll("i[data-icon]").forEach((i) => i.replaceWith(icon(i.dataset.icon)));
  }

  // Icons line up with the text next to them; avatars use the page's accent colour.
  const style = document.createElement("style");
  style.textContent = ".ic{display:inline-block;flex:none;vertical-align:-.2em}" +
    ".has-ic>.ic:first-child{margin-right:.4em}" +
    ".avatar svg{display:block}" +
    ".av-bg{fill:var(--avatar-bg,#e3e9f1)}.av-ink{fill:var(--avatar-ink,#1f3a5f)}" +
    ".av-gm{fill:var(--brand,#1f3a5f)}.av-gm-ink{fill:var(--ink-on-brand,#fff)}";
  document.head.appendChild(style);

  window.UI = { icon, withIcon, avatar, paintAvatar, initialsFor, hydrate };
  hydrate();
})();
