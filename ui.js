/* Shift Swapper: the shared icons and initials avatars for every page.
 *
 * Served by app.py at /assets/ui.js. Plain JavaScript, no downloads: every icon and avatar is
 * drawn here as inline SVG, so the pages work offline and look the same on every computer.
 *
 *   UI.icon("check")            -> a small colorful picture (<svg>), sized to the text around it
 *   UI.withIcon(el, "check", t) -> puts an icon and the text t inside el, returns el
 *   UI.avatar(name)             -> a round avatar with the person's initials ("GM" for the GM)
 *   UI.paintAvatar(el, name)    -> draws that avatar inside an existing element
 *   <i data-icon="chat"></i>    -> written in the HTML, replaced by the icon when this file loads
 *
 * Style: cute clipart. Soft colorful fills with one dark rounded outline (24x24).
 */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const INK = "#2b3a67";  // the outline colour for everything
  const C = {
    white: "#ffffff", cream: "#fff4e0", skin: "#fde3c4", yellow: "#fcd34d", gold: "#fbbf24",
    orange: "#fb923c", peach: "#fdba74", red: "#f87171", pink: "#f9a8d4",
    green: "#4ade80", mint: "#86efac", teal: "#2dd4bf", sky: "#7dd3fc", blue: "#60a5fa",
    navy: "#3b82f6", lilac: "#c4b5fd", purple: "#a78bfa", brown: "#c08457", tan: "#e9c49a",
    grey: "#cbd5e1", slate: "#94a3b8", dark: "#334155",
  };

  // ---------- Icons: each one is a list of shapes [tag, attributes] on a 24x24 grid ----------
  // Shapes get the dark outline unless they say stroke: "none".
  const nos = { stroke: "none" };
  const ICONS = {
    swap: [
      ["path", { d: "M3.5 5.5h10V3l6 4.5-6 4.5V9.5h-10z", fill: C.yellow }],
      ["path", { d: "M20.5 14.5h-10V12l-6 4.5 6 4.5v-2.5h10z", fill: C.teal }],
    ],
    chat: [
      ["path", { d: "M4.5 4h15A2 2 0 0 1 21.5 6v9a2 2 0 0 1-2 2h-8l-5 4v-4h-2a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z", fill: C.sky }],
      ["circle", { cx: 8, cy: 10.5, r: 1.3, fill: C.white, "stroke-width": 1 }],
      ["circle", { cx: 12, cy: 10.5, r: 1.3, fill: C.white, "stroke-width": 1 }],
      ["circle", { cx: 16, cy: 10.5, r: 1.3, fill: C.white, "stroke-width": 1 }],
    ],
    send: [
      ["path", { d: "M2.5 10.5 21.5 3 15 21l-3.8-7.2z", fill: C.white }],
      ["path", { d: "M11.2 13.8 21.5 3 13.4 18.2z", fill: C.sky }],
    ],
    check: [
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: C.green }],
      ["path", { d: "M7.5 12.3l3 3 6-6.3", fill: "none", stroke: C.white, "stroke-width": 2.6 }],
    ],
    "check-circle": [
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: C.green }],
      ["path", { d: "M7.5 12.3l3 3 6-6.3", fill: "none", stroke: C.white, "stroke-width": 2.6 }],
      ["circle", { cx: 8, cy: 7, r: 1.4, fill: "#bbf7d0", ...nos }],
    ],
    clock: [
      ["circle", { cx: 5.5, cy: 5.5, r: 3, fill: C.red }],
      ["circle", { cx: 18.5, cy: 5.5, r: 3, fill: C.red }],
      ["circle", { cx: 12, cy: 13, r: 8.5, fill: C.yellow }],
      ["circle", { cx: 12, cy: 13, r: 6.2, fill: C.white, "stroke-width": 1 }],
      ["path", { d: "M12 9.5V13l2.5 1.6", fill: "none" }],
    ],
    lifebuoy: [
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: C.white }],
      ["circle", { cx: 12, cy: 12, r: 6.9, fill: "none", stroke: C.red, "stroke-width": 5.2, "stroke-dasharray": "5.4 5.4", "stroke-dashoffset": "2.7" }],
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: "none" }],
      ["circle", { cx: 12, cy: 12, r: 4.2, fill: C.sky }],
    ],
    alert: [
      ["path", { d: "M10.3 3.8 2.4 17.6A2 2 0 0 0 4.1 20.6h15.8a2 2 0 0 0 1.7-3L13.7 3.8a2 2 0 0 0-3.4 0z", fill: C.yellow }],
      ["path", { d: "M12 9v4.5", fill: "none", "stroke-width": 2.2 }],
      ["circle", { cx: 12, cy: 17, r: 1.2, fill: INK, ...nos }],
    ],
    hand: [
      ["rect", { x: 6.8, y: 5, width: 2.8, height: 9, rx: 1.4, fill: C.skin }],
      ["rect", { x: 9.6, y: 3, width: 2.8, height: 10, rx: 1.4, fill: C.skin }],
      ["rect", { x: 12.4, y: 3.6, width: 2.8, height: 10, rx: 1.4, fill: C.skin }],
      ["rect", { x: 15.2, y: 5.8, width: 2.8, height: 8, rx: 1.4, fill: C.skin }],
      ["ellipse", { cx: 5.6, cy: 14.2, rx: 1.6, ry: 3.2, fill: C.skin, transform: "rotate(-35 5.6 14.2)" }],
      ["rect", { x: 6.8, y: 10.5, width: 11.2, height: 10.5, rx: 4.8, fill: C.skin }],
      ["circle", { cx: 10, cy: 16.5, r: 1.1, fill: C.pink, ...nos }],
      ["circle", { cx: 15, cy: 16.5, r: 1.1, fill: C.pink, ...nos }],
    ],
    inbox: [
      ["path", { d: "M3 13l2.5-6.5h13L21 13z", fill: C.blue }],
      ["rect", { x: 7, y: 3.5, width: 10, height: 10, rx: 1, fill: C.white }],
      ["path", { d: "M9.3 6.8h5.4M9.3 9.3h3.8", fill: "none", stroke: C.slate, "stroke-width": 1.2 }],
      ["path", { d: "M3 13h5.2l1.4 2.5h4.8l1.4-2.5H21v6a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 19z", fill: C.navy }],
    ],
    users: [
      ["path", { d: "M10.5 20.5a5.5 5.5 0 0 1 11 0z", fill: C.purple }],
      ["circle", { cx: 16, cy: 8.5, r: 3.2, fill: C.peach }],
      ["path", { d: "M2 21a6.5 6.5 0 0 1 13 0z", fill: C.blue }],
      ["circle", { cx: 8.5, cy: 9.5, r: 3.6, fill: C.skin }],
      ["circle", { cx: 7.3, cy: 10.6, r: 0.8, fill: C.pink, ...nos }],
    ],
    sparkle: [
      ["path", { d: "M11 2.5l2.3 5.6 5.7.6-4.3 3.9 1.3 5.8L11 15.4l-5 3 1.3-5.8L3 8.7l5.7-.6z", fill: C.yellow }],
      ["path", { d: "M19 14.5l.9 2.1 2.1.9-2.1.9L19 20.5l-.9-2.1-2.1-.9 2.1-.9z", fill: C.pink, "stroke-width": 1 }],
      ["circle", { cx: 5, cy: 20, r: 1.3, fill: C.sky, "stroke-width": 1 }],
    ],
    "thumbs-up": [
      ["rect", { x: 2.5, y: 10, width: 4.5, height: 11, rx: 1, fill: C.blue }],
      ["path", { d: "M7 10.5l3.8-7a2 2 0 0 1 3.4 1.3V9h5a2 2 0 0 1 2 2.3l-1.3 7.6a2 2 0 0 1-2 1.6H7z", fill: C.skin }],
      ["path", { d: "M14 13h5M14 16.3h4.5", fill: "none", "stroke-width": 1 }],
    ],
    frown: [
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: C.yellow }],
      ["circle", { cx: 8.8, cy: 10, r: 1.2, fill: INK, ...nos }],
      ["circle", { cx: 15.2, cy: 10, r: 1.2, fill: INK, ...nos }],
      ["path", { d: "M8.5 16.5a4.5 4.5 0 0 1 7 0", fill: "none" }],
      ["path", { d: "M16.8 12.5c.6 1 .6 1.7 0 2.2-.6-.5-.6-1.2 0-2.2z", fill: C.sky, "stroke-width": 0.8 }],
    ],
    folder: [
      ["path", { d: "M2.5 6A1.5 1.5 0 0 1 4 4.5h5l2 2.5h9A1.5 1.5 0 0 1 21.5 8.5V19A1.5 1.5 0 0 1 20 20.5H4A1.5 1.5 0 0 1 2.5 19z", fill: C.gold }],
      ["path", { d: "M2.5 10h19v9a1.5 1.5 0 0 1-1.5 1.5H4A1.5 1.5 0 0 1 2.5 19z", fill: C.yellow }],
    ],
    help: [
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: C.purple }],
      ["path", { d: "M9.4 9.4a2.7 2.7 0 1 1 3.8 2.5c-.8.4-1.2 1-1.2 1.9", fill: "none", stroke: C.white, "stroke-width": 2.2 }],
      ["circle", { cx: 12, cy: 17.2, r: 1.3, fill: C.white, ...nos }],
    ],
    "wifi-off": [
      ["path", { d: "M7 18.5a4.5 4.5 0 0 1-.6-9A6 6 0 0 1 18 9.8a4.4 4.4 0 0 1-.6 8.7z", fill: C.grey }],
      ["path", { d: "M4 4l16 16", fill: "none", stroke: C.red, "stroke-width": 2.6 }],
    ],
    thermometer: [
      ["path", { d: "M14.5 14.5V4.8a2.5 2.5 0 0 0-5 0v9.7a4.6 4.6 0 1 0 5 0z", fill: C.white }],
      ["circle", { cx: 12, cy: 18, r: 2.6, fill: C.red, ...nos }],
      ["rect", { x: 11, y: 8, width: 2, height: 10, rx: 1, fill: C.red, ...nos }],
      ["path", { d: "M17 6h2M17 9h2M17 12h2", fill: "none", stroke: C.slate, "stroke-width": 1.2 }],
    ],
    home: [
      ["rect", { x: 5, y: 10, width: 14, height: 10.5, rx: 1, fill: C.yellow }],
      ["path", { d: "M2.5 11.5 12 3.5l9.5 8z", fill: C.red }],
      ["rect", { x: 10, y: 14, width: 4, height: 6.5, rx: 1, fill: C.blue }],
      ["path", { d: "M8 12.9c.6-1.1 2-.6 1.6.5L8 14.6l-1.6-1.2c-.4-1.1 1-1.6 1.6-.5z", fill: C.pink, "stroke-width": 0.8 }],
    ],
    car: [
      ["path", { d: "M3 16.5v-3.8a2 2 0 0 1 1.2-1.8l1.6-4A2 2 0 0 1 7.6 5.5h8.8a2 2 0 0 1 1.8 1.4l1.6 4a2 2 0 0 1 1.2 1.8v3.8z", fill: C.red }],
      ["path", { d: "M6.8 11 8 7.5h8l1.2 3.5z", fill: C.sky, "stroke-width": 1 }],
      ["circle", { cx: 7.5, cy: 17, r: 2.4, fill: C.dark }],
      ["circle", { cx: 16.5, cy: 17, r: 2.4, fill: C.dark }],
      ["circle", { cx: 7.5, cy: 17, r: 0.9, fill: C.grey, ...nos }],
      ["circle", { cx: 16.5, cy: 17, r: 0.9, fill: C.grey, ...nos }],
      ["circle", { cx: 4.6, cy: 13.6, r: 0.9, fill: C.yellow, ...nos }],
    ],
    book: [
      ["path", { d: "M5 3h13.5v16H7a2 2 0 0 0-2 2z", fill: C.green }],
      ["path", { d: "M5 21a2 2 0 0 1 2-2h11.5v2.5H7A2 2 0 0 1 5 21z", fill: C.white }],
      ["path", { d: "M9 7h6", fill: "none", stroke: C.white, "stroke-width": 1.6 }],
      ["path", { d: "M5 3v18", fill: "none" }],
    ],
    calendar: [
      ["rect", { x: 3, y: 5, width: 18, height: 16, rx: 2.5, fill: C.white }],
      ["path", { d: "M3 10V7.5A2.5 2.5 0 0 1 5.5 5h13A2.5 2.5 0 0 1 21 7.5V10z", fill: C.red }],
      ["path", { d: "M8 3v4M16 3v4", fill: "none", "stroke-width": 1.8 }],
      ["circle", { cx: 8, cy: 14, r: 1.3, fill: C.blue, ...nos }],
      ["circle", { cx: 12, cy: 14, r: 1.3, fill: C.yellow, ...nos }],
      ["circle", { cx: 16, cy: 14, r: 1.3, fill: C.green, ...nos }],
      ["circle", { cx: 8, cy: 17.6, r: 1.3, fill: C.pink, ...nos }],
      ["circle", { cx: 12, cy: 17.6, r: 1.3, fill: C.purple, ...nos }],
    ],
    refresh: [
      ["path", { d: "M19 10.5A7.2 7.2 0 0 0 6.2 7", fill: "none", stroke: C.green, "stroke-width": 2.8 }],
      ["path", { d: "M3.8 4.5l.6 5.3 5.2-1.4z", fill: C.green, "stroke-width": 1.1 }],
      ["path", { d: "M5 13.5A7.2 7.2 0 0 0 17.8 17", fill: "none", stroke: C.blue, "stroke-width": 2.8 }],
      ["path", { d: "M20.2 19.5l-.6-5.3-5.2 1.4z", fill: C.blue, "stroke-width": 1.1 }],
    ],
    "arrow-right": [
      ["path", { d: "M3 9.5h9.5V5l8.5 7-8.5 7v-4.5H3z", fill: C.sky }],
    ],
    lock: [
      ["path", { d: "M8 11V8a4 4 0 0 1 8 0v3", fill: "none", stroke: C.slate, "stroke-width": 2.6 }],
      ["rect", { x: 4.5, y: 10.5, width: 15, height: 11, rx: 2.5, fill: C.gold }],
      ["circle", { cx: 12, cy: 15, r: 1.6, fill: INK, ...nos }],
      ["path", { d: "M12 15.5v3", fill: "none", "stroke-width": 1.8 }],
    ],
    award: [
      ["path", { d: "M8 13.5 6 22l3.2-1.7L11 22l1-7z", fill: C.red, "stroke-width": 1.1 }],
      ["path", { d: "M16 13.5l2 8.5-3.2-1.7L13 22l-1-7z", fill: C.blue, "stroke-width": 1.1 }],
      ["circle", { cx: 12, cy: 9, r: 6.5, fill: C.yellow }],
      ["path", { d: "M12 5.6l1.1 2.3 2.5.3-1.8 1.7.5 2.5L12 11.2l-2.3 1.2.5-2.5-1.8-1.7 2.5-.3z", fill: C.gold, "stroke-width": 0.9 }],
    ],
    coffee: [
      ["path", { d: "M8.5 2.8c-.8 1 .8 1.6 0 2.7M12 2.8c-.8 1 .8 1.6 0 2.7", fill: "none", stroke: C.slate, "stroke-width": 1.2 }],
      ["path", { d: "M16 9.8h1.6a2.6 2.6 0 0 1 0 5.2H16", fill: "none", "stroke-width": 1.6 }],
      ["path", { d: "M4.5 8h12v6a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5z", fill: C.white }],
      ["path", { d: "M4.7 11.5h11.6", fill: "none", stroke: C.brown, "stroke-width": 2.4 }],
      ["rect", { x: 3, y: 19, width: 15, height: 2.3, rx: 1.15, fill: C.sky }],
    ],
    register: [
      ["rect", { x: 6, y: 3, width: 12, height: 6, rx: 1.2, fill: C.dark }],
      ["rect", { x: 7.5, y: 4.4, width: 9, height: 3.2, rx: 0.6, fill: C.mint, ...nos }],
      ["path", { d: "M3.5 11a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2v5h-17z", fill: C.blue }],
      ["circle", { cx: 8, cy: 12.5, r: 0.9, fill: C.white, ...nos }],
      ["circle", { cx: 12, cy: 12.5, r: 0.9, fill: C.white, ...nos }],
      ["circle", { cx: 16, cy: 12.5, r: 0.9, fill: C.white, ...nos }],
      ["rect", { x: 2.5, y: 16, width: 19, height: 5, rx: 1.2, fill: C.sky }],
      ["path", { d: "M10 18.5h4", fill: "none", "stroke-width": 1.4 }],
    ],
    chef: [
      ["path", { d: "M7 14.5a4 4 0 0 1 .9-7.9 4.3 4.3 0 0 1 8.2 0 4 4 0 0 1 .9 7.9z", fill: C.white }],
      ["rect", { x: 7, y: 14, width: 10, height: 6.5, rx: 1, fill: C.white }],
      ["path", { d: "M7 17h10", fill: "none", stroke: C.red, "stroke-width": 2 }],
    ],
    info: [
      ["circle", { cx: 12, cy: 12, r: 9.5, fill: C.blue }],
      ["path", { d: "M12 11v6", fill: "none", stroke: C.white, "stroke-width": 2.4 }],
      ["circle", { cx: 12, cy: 7.5, r: 1.4, fill: C.white, ...nos }],
    ],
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
    const s = svg("svg", { viewBox: "0 0 24 24", width: "1.35em", height: "1.35em", class: "ic ic-" + name });
    const g = svg("g", { stroke: INK, "stroke-width": 1.4, "stroke-linecap": "round", "stroke-linejoin": "round" });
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

  // ---------- Avatars: each person's initials in a coloured circle ----------
  const AVATAR_COLORS = ["#2563eb", "#0891b2", "#4f46e5", "#0d9488", "#7c3aed", "#0284c7",
                         "#db2777", "#ea580c", "#16a34a", "#9333ea"];

  const displayName = (n) => String(n || "").replace(/\s*\(synthetic\)\s*$/i, "").trim();

  // "Ava (synthetic)" -> "A", "Mary Jo Smith" -> "MS". Same name -> same colour on every page.
  function initialsFor(name) {
    const words = displayName(name).split(/\s+/).filter(Boolean);
    if (!words.length) return "?";
    const first = words[0][0], last = words.length > 1 ? words[words.length - 1][0] : "";
    return (first + last).toUpperCase();
  }
  function colorFor(name) {
    const sum = [...displayName(name)].reduce((a, c) => a + c.charCodeAt(0), 0);
    return AVATAR_COLORS[sum % AVATAR_COLORS.length];
  }

  function avatarSvg(name) {
    const s = svg("svg", { viewBox: "0 0 40 40", width: "100%", height: "100%", "aria-hidden": "true" });
    const gm = name === "GM";
    const text = gm ? "GM" : initialsFor(name);
    s.appendChild(svg("circle", { cx: 20, cy: 20, r: 20, fill: gm ? "#1e3a8a" : colorFor(name) }));
    const t = svg("text", { x: 20, y: 20, dy: "0.36em", "text-anchor": "middle", fill: "#ffffff",
      "font-size": text.length > 1 ? 15 : 18, "font-weight": 700,
      "font-family": "Nunito, ui-rounded, 'SF Pro Rounded', -apple-system, sans-serif" });
    t.textContent = text;
    s.appendChild(t);
    return s;
  }

  function paintAvatar(el, name) {
    el.replaceChildren(avatarSvg(name));
    el.style.background = "transparent";
    el.style.padding = "0";
    el.style.overflow = "hidden";
    el.title = name === "GM" ? "GM" : displayName(name);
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

  // Icons line up with the text next to them.
  const style = document.createElement("style");
  style.textContent = ".ic{display:inline-block;flex:none;vertical-align:-.3em}" +
    ".has-ic>.ic:first-child{margin-right:.4em}" +
    ".avatar svg{display:block}";
  document.head.appendChild(style);

  window.UI = { icon, withIcon, avatar, paintAvatar, initialsFor, hydrate };
  hydrate();
})();
