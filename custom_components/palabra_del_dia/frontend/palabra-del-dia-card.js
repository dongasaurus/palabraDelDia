/*
 * Palabra del Día card for Home Assistant.
 * Shows the Spanish word of the day from a palabra_del_dia sensor.
 * Tap: details. Long press: next word.
 */

const CARD_VERSION = "1.4.0";
const DOMAIN = "palabra_del_dia";
const HOLD_MS = 500;
const MOVE_TOLERANCE = 10;
const FONT_BASE = "/palabra_del_dia_static/fonts/";
const SIZE_MIN = 70;
const SIZE_MAX = 200;
const WORD_FLOOR = 1.2; // the word always stays this much bigger than the English line
const ENGLISH_MIN = 13; // px: the English line can shrink to this to make room

const DEFAULTS = {
  design: "default",
  font: "default",
  font_size: 100,
  bold: true,
  show_title: true,
  show_badge: true,
  show_article: true,
  show_example: true,
  show_emoji: true,
};

/*
 * Fonts for the "font" option. Bundled fonts are served by the integration
 * (works offline, nothing loaded from the internet) and only downloaded by
 * the browser when a card uses them. Any other value is used as the name of
 * a font installed on the device.
 */
const FONTS = {
  default: { label: "Theme default", stack: "" },
  lexend: {
    label: "Lexend (easy to read)",
    family: "Lexend",
    files: [["lexend-400-700.woff2", "400 700"]],
  },
  atkinson: {
    label: "Atkinson Hyperlegible (extra clear)",
    family: "Atkinson Hyperlegible",
    files: [["atkinson-400.woff2", "400"], ["atkinson-700.woff2", "700"]],
  },
  andika: {
    label: "Andika (made for new readers)",
    family: "Andika",
    files: [["andika-400.woff2", "400"], ["andika-700.woff2", "700"]],
  },
  nunito: {
    label: "Nunito (soft and rounded)",
    family: "Nunito",
    files: [["nunito-400-800.woff2", "400 800"]],
  },
  fredoka: {
    label: "Fredoka (playful)",
    family: "Fredoka",
    files: [["fredoka-400-700.woff2", "400 700"]],
  },
  lora: {
    label: "Lora (elegant serif)",
    family: "Lora",
    files: [["lora-400-700.woff2", "400 700"]],
    fallback: "serif",
  },
  patrick_hand: {
    label: "Patrick Hand (handwritten)",
    family: "Patrick Hand",
    files: [["patrick_hand-400.woff2", "400"]],
    fallback: "cursive",
  },
  serif: { label: "System serif", stack: 'Georgia, "Times New Roman", "Noto Serif", serif' },
  mono: {
    label: "System monospace",
    stack: 'ui-monospace, "SF Mono", Menlo, Consolas, "Roboto Mono", monospace',
  },
  // The Subtle Cyberpunk font. Not offered in the font list: the design uses it.
  chakra_petch: {
    label: "Chakra Petch",
    family: "Chakra Petch",
    files: [["chakra_petch-500.woff2", "500"], ["chakra_petch-700.woff2", "700"]],
    fallback: '"Segoe UI", sans-serif',
    hidden: true,
  },
};

/*
 * Card designs. "default" follows the Home Assistant theme. Every colour,
 * size and the font of "Subtle Cyberpunk" lives in CYBERPUNK below; the
 * styles only read these values as CSS variables.
 */
const DESIGNS = {
  default: "Default",
  cyberpunk: "Subtle Cyberpunk",
};

const CYBERPUNK = {
  font: "chakra_petch",
  // Corner cut: large tiles, small tiles, buttons and inputs.
  cut: { large: 14, small: 11, control: 8 },
  smallTile: 300, // tiles narrower than this (px) use the small cut
  dark: {
    bg: "#111111", tile: "#1c1c1c", edge: "#333333", text: "#e1e1e1", muted: "#9b9b9b",
    cyan: "#00d9ff", pink: "#ff4fd8", orange: "#ffa600", blue: "#2196f3", green: "#28d411", red: "#ff2a4d",
  },
  // Accents darkened to at least 3:1 contrast on the white tile.
  light: {
    bg: "#fafafa", tile: "#ffffff", edge: "#e0e0e0", text: "#212121", muted: "#727272",
    cyan: "#00a3bf", pink: "#f74dd2", orange: "#cc8500", blue: "#2196f3", green: "#20ac0e", red: "#ff2a4d",
  },
  accent: "cyan",
};

const cyberpunkVars = (palette) =>
  Object.entries(palette)
    .map(([name, value]) => `--cp-${name}: ${value};`)
    .join(" ") + ` --cp-accent: var(--cp-${CYBERPUNK.accent});`;

const fontFamilyName = (font) => `Palabra ${font.family}`;

const injectFontFaces = () => {
  if (document.getElementById("palabra-del-dia-fonts")) return;
  const rules = [];
  for (const font of Object.values(FONTS)) {
    for (const [file, weight] of font.files || []) {
      rules.push(`@font-face {
        font-family: "${fontFamilyName(font)}";
        font-style: normal;
        font-weight: ${weight};
        font-display: swap;
        src: url("${FONT_BASE}${file}") format("woff2");
      }`);
    }
  }
  const style = document.createElement("style");
  style.id = "palabra-del-dia-fonts";
  style.textContent = rules.join("\n");
  document.head.appendChild(style);
};

/** CSS font-family for a config value: a FONTS key or a font name. */
const resolveFont = (value, design) => {
  let key = String(value ?? "").trim();
  if (design === "cyberpunk" && (key === "" || key === "default")) key = CYBERPUNK.font;
  const font = FONTS[key];
  if (font) {
    if (font.files) return `"${fontFamilyName(font)}", ${font.fallback || "sans-serif"}`;
    return font.stack;
  }
  const name = key.replace(/["'`;{}()<>\\]/g, "").trim();
  return name ? `"${name}", var(--ha-font-family-body, sans-serif)` : "";
};

/** Text size as a multiplier: font_size is a percentage, 100 = normal. */
const textScale = (value) => {
  const pct = Number(value);
  if (!Number.isFinite(pct) || pct <= 0) return 1;
  return Math.min(SIZE_MAX, Math.max(SIZE_MIN, pct)) / 100;
};

/** Fill in defaults. Before 1.2.0, show_title: false also hid the badge. */
const normalizeConfig = (config) => {
  const cfg = { ...DEFAULTS, ...config };
  if (config.show_title === false && !("show_badge" in config)) cfg.show_badge = false;
  return cfg;
};

const MODE_BADGES = {
  adult: "Adultos",
  kids: "Niños",
  custom: "Mis palabras",
};

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );

const findPalabraEntity = (hass) => {
  if (!hass) return undefined;
  const registry = hass.entities || {};
  const fromRegistry = Object.keys(registry).find((id) => registry[id].platform === DOMAIN);
  if (fromRegistry) return fromRegistry;
  return Object.keys(hass.states).find((id) => {
    const a = hass.states[id].attributes;
    return id.startsWith("sensor.") && "word_count" in a && "english" in a && "mode" in a;
  });
};

const STYLES = `
  :host { display: block; height: 100%; }
  ha-card {
    height: 100%;
    overflow: hidden;
    position: relative;
    cursor: pointer;
    user-select: none;
    -webkit-user-select: none;
    -webkit-touch-callout: none;
    -webkit-tap-highlight-color: transparent;
    touch-action: manipulation;
    outline: none;
    transition: transform 0.2s ease;
  }
  ha-card:focus-visible { box-shadow: 0 0 0 2px var(--primary-color); }
  ha-card.holding { transform: scale(0.985); }
  .wrap {
    height: 100%;
    min-height: 120px;
    box-sizing: border-box;
    padding: 12px 16px 14px;
    display: flex;
    flex-direction: column;
    container-type: inline-size;
  }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--secondary-text-color);
  }
  .badge {
    margin-left: auto;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 11px;
    letter-spacing: 0;
    text-transform: none;
    white-space: nowrap;
    color: var(--primary-color);
    background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
  }
  .body {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
  }
  .word {
    font-size: calc(clamp(1.75rem, 12cqw, 3.4rem) * var(--pdd-scale, 1));
    font-weight: 700;
    line-height: 1.1;
    color: var(--primary-text-color);
    overflow-wrap: anywhere;
  }
  .word.long { font-size: calc(clamp(1.4rem, 8cqw, 2.4rem) * var(--pdd-scale, 1)); }
  .word.regular, .word.regular .article { font-weight: 400; }
  /* While fitting: lay each word out on one line to measure it. */
  .word.measuring { hyphens: none; overflow-wrap: normal; }
  .word.measuring .w { white-space: nowrap; }
  .article { font-weight: 500; color: var(--primary-color); }
  .emoji { margin-right: 0.15em; }
  .english {
    margin-top: 6px;
    font-size: calc(clamp(0.95rem, 4.5cqw, 1.25rem) * var(--pdd-scale, 1));
    color: var(--secondary-text-color);
  }
  .example {
    margin-top: 10px;
    font-size: calc(0.9rem * var(--pdd-scale, 1));
    font-style: italic;
    color: var(--primary-text-color);
    opacity: 0.85;
  }
  .example-en { margin-top: 2px; font-size: calc(0.8rem * var(--pdd-scale, 1)); color: var(--secondary-text-color); }
  .empty { font-size: calc(0.95rem * var(--pdd-scale, 1)); color: var(--secondary-text-color); line-height: 1.4; }
  .empty strong { display: block; color: var(--primary-text-color); margin-bottom: 4px; }
  .fade { animation: fade 0.35s ease; }
  @keyframes fade { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
  .progress {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 3px;
    background: var(--primary-color);
    transform: scaleX(0);
    transform-origin: left;
    opacity: 0;
  }
  ha-card.holding .progress {
    opacity: 1;
    transform: scaleX(1);
    transition: transform ${HOLD_MS}ms linear;
  }
  .edge { display: none; }

  /* ----- Subtle Cyberpunk: values come from CYBERPUNK ----- */
  :host([data-design="cyberpunk"]) {
    ${cyberpunkVars(CYBERPUNK.dark)}
    container: pdd-tile / inline-size;
  }
  :host([data-design="cyberpunk"][data-scheme="light"]) {
    ${cyberpunkVars(CYBERPUNK.light)}
  }
  :host([data-design="cyberpunk"]) ha-card {
    --cp-cut: ${CYBERPUNK.cut.large}px;
    --cp-line: var(--cp-edge);
    --cp-ring: 1px;
    --primary-text-color: var(--cp-text);
    --secondary-text-color: var(--cp-muted);
    --primary-color: var(--cp-accent);
    color: var(--cp-text);
    background: var(--cp-tile);
    border: 1px solid var(--cp-line);
    border-radius: 0;
    box-shadow: none;
    transition: none;
    clip-path: polygon(0 0, calc(100% - var(--cp-cut)) 0, 100% var(--cp-cut), 100% 100%,
      var(--cp-cut) 100%, 0 calc(100% - var(--cp-cut)));
  }
  @container pdd-tile (max-width: ${CYBERPUNK.smallTile - 1}px) {
    :host([data-design="cyberpunk"]) ha-card { --cp-cut: ${CYBERPUNK.cut.small}px; }
  }
  :host([data-design="cyberpunk"]) ha-card.holding { transform: none; }
  /* Focus ring drawn inside the edge, so the corner cuts don't hide it. */
  :host([data-design="cyberpunk"]) ha-card:focus-visible {
    --cp-line: var(--cp-accent);
    --cp-ring: 2px;
    box-shadow: inset 0 0 0 1px var(--cp-accent);
  }
  /* The 1px border along the two angled cuts. */
  :host([data-design="cyberpunk"]) .edge {
    display: block;
    position: absolute;
    inset: 0;
    pointer-events: none;
    --d: calc(100% - (var(--cp-cut) - 2px) * 0.7071 - var(--cp-ring));
    background:
      linear-gradient(45deg, transparent var(--d), var(--cp-line) var(--d)),
      linear-gradient(225deg, transparent var(--d), var(--cp-line) var(--d));
  }
  :host([data-design="cyberpunk"]) .wrap { padding: 12px 16px; }
  :host([data-design="cyberpunk"]) .header {
    font-size: 13px;
    font-weight: 500;
    letter-spacing: 0;
    text-transform: none;
    color: var(--cp-muted);
  }
  :host([data-design="cyberpunk"]) .badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 0;
    border-radius: 0;
    background: none;
    font-size: 13px;
    color: var(--cp-muted);
  }
  /* The tile's one accent: a single lit segment. */
  :host([data-design="cyberpunk"]) .badge::before {
    content: "";
    width: 14px;
    height: 4px;
    background: var(--cp-accent);
    transform: skewX(-35deg);
  }
  /* No word to show: the accent goes idle. */
  :host([data-design="cyberpunk"]) ha-card.idle .badge::before { opacity: 0.45; }
  :host([data-design="cyberpunk"]) .body > div { align-self: stretch; }
  :host([data-design="cyberpunk"]) .word {
    font-size: calc(clamp(26px, 10cqw, 34px) * var(--pdd-scale, 1));
    line-height: 1.15;
  }
  /* Last resort, only when a word is too long even at the smallest size. */
  :host([data-design="cyberpunk"]) .word.hyphenate { hyphens: auto; }
  :host([data-design="cyberpunk"]) .word.long {
    font-size: calc(clamp(22px, 7.5cqw, 28px) * var(--pdd-scale, 1));
  }
  :host([data-design="cyberpunk"]) .word.regular,
  :host([data-design="cyberpunk"]) .article { font-weight: 500; }
  :host([data-design="cyberpunk"]) .article { color: var(--cp-muted); }
  :host([data-design="cyberpunk"]) .english {
    margin-top: 4px;
    font-size: calc(clamp(16px, 5cqw, 18px) * var(--pdd-scale, 1));
    font-weight: 500;
    color: var(--cp-muted);
  }
  :host([data-design="cyberpunk"]) .example {
    margin-top: 10px;
    padding-top: 10px;
    border-top: 1px solid var(--cp-edge);
    font-size: calc(14px * var(--pdd-scale, 1));
    font-style: normal;
    font-weight: 500;
    opacity: 1;
    color: var(--cp-text);
  }
  :host([data-design="cyberpunk"]) .example-en {
    font-size: calc(13px * var(--pdd-scale, 1));
    font-weight: 500;
    color: var(--cp-muted);
  }
  :host([data-design="cyberpunk"]) .empty { font-size: calc(14px * var(--pdd-scale, 1)); font-weight: 500; }
  :host([data-design="cyberpunk"]) .empty strong { font-size: calc(18px * var(--pdd-scale, 1)); font-weight: 700; }
  :host([data-design="cyberpunk"]) .progress {
    left: var(--cp-cut);
    right: 1px;
    bottom: 1px;
    height: 3px;
    background: var(--cp-accent);
  }
  @media (prefers-reduced-motion: reduce) {
    :host([data-design="cyberpunk"]) .fade { animation: none; }
    :host([data-design="cyberpunk"]) ha-card.holding .progress { transition: none; }
  }
`;

// Cards on screen, refitted once a web font finishes loading (it changes word widths).
const ON_SCREEN = new Set();
document.fonts?.addEventListener?.("loadingdone", () => ON_SCREEN.forEach((card) => card._fitWord()));

class PalabraDelDiaCard extends HTMLElement {
  connectedCallback() {
    ON_SCREEN.add(this);
    this._fitWord();
  }

  disconnectedCallback() {
    ON_SCREEN.delete(this);
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._timer = null;
    this._start = null;
    this._lastKey = null;
  }

  static getConfigElement() {
    return document.createElement("palabra-del-dia-card-editor");
  }

  static getStubConfig(hass) {
    return { entity: findPalabraEntity(hass) || "", ...DEFAULTS };
  }

  setConfig(config) {
    if (!config) throw new Error("Invalid configuration");
    this._config = normalizeConfig(config);
    this._lastKey = null;
    this._build();
    this._update();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    const scheme = hass?.themes?.darkMode ? "dark" : "light";
    if (this.dataset.scheme !== scheme) this.dataset.scheme = scheme;
    const id = this._config?.entity;
    if (!old || !id || old.states[id] !== hass.states[id]) this._update();
  }

  _rows() {
    const base = this._config?.show_example ? 4 : 3;
    const grow = Math.max(0, textScale(this._config?.font_size) - 1);
    return Math.round(base * (1 + grow * 0.6));
  }

  getCardSize() {
    return this._rows();
  }

  getGridOptions() {
    return {
      columns: 6,
      rows: this._rows(),
      min_columns: 3,
      min_rows: 2,
    };
  }

  _build() {
    if (this._card) return;
    this.shadowRoot.innerHTML = `
      <style>${STYLES}</style>
      <ha-card tabindex="0" role="button" aria-label="Spanish word of the day. Long press for the next word.">
        <div class="wrap">
          <div class="header"></div>
          <div class="body"></div>
        </div>
        <div class="progress"></div>
        <div class="edge"></div>
      </ha-card>`;
    injectFontFaces();
    this._fitWidth = 0;
    new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      if (width !== this._fitWidth) {
        this._fitWidth = width;
        this._fitWord();
      }
    }).observe(this.shadowRoot.querySelector(".wrap"));
    this._card = this.shadowRoot.querySelector("ha-card");
    this._wrap = this.shadowRoot.querySelector(".wrap");
    this._header = this.shadowRoot.querySelector(".header");
    this._body = this.shadowRoot.querySelector(".body");

    const c = this._card;
    c.addEventListener("pointerdown", (e) => this._onDown(e));
    c.addEventListener("pointermove", (e) => this._onMove(e));
    c.addEventListener("pointerup", () => this._onUp());
    c.addEventListener("pointercancel", () => this._cancel(true));
    c.addEventListener("pointerleave", () => this._cancel(true));
    c.addEventListener("contextmenu", (e) => e.preventDefault());
    c.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        this._tap();
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        this._next();
      }
    });
  }

  _update() {
    if (!this._card || !this._config) return;
    const cfg = this._config;
    const st = cfg.entity && this._hass ? this._hass.states[cfg.entity] : undefined;
    const a = st?.attributes || {};

    const design = DESIGNS[cfg.design] ? cfg.design : "default";
    if (this.dataset.design !== design) this.dataset.design = design;
    this._wrap.style.fontFamily = resolveFont(cfg.font, design);
    this._wrap.style.setProperty("--pdd-scale", String(textScale(cfg.font_size)));
    const title = cfg.show_title ? `<span class="title">Palabra del día</span>` : "";
    const badge =
      cfg.show_badge && MODE_BADGES[a.mode] ? `<span class="badge">${esc(MODE_BADGES[a.mode])}</span>` : "";
    this._header.style.display = title || badge ? "" : "none";
    this._header.innerHTML = title + badge;
    this._card.classList.add("idle");

    if (!cfg.entity) {
      this._body.innerHTML = `<div class="empty"><strong>Palabra del Día</strong>Choose a Palabra del Día entity in the card settings.</div>`;
      return;
    }
    if (!this._hass) return;
    if (!st) {
      this._body.innerHTML = `<div class="empty"><strong>Entity not found</strong>${esc(cfg.entity)}</div>`;
      return;
    }
    if (!a.spanish || st.state === "unavailable" || st.state === "unknown") {
      const hint =
        a.mode === "custom"
          ? "Add custom words in Settings &gt; Devices &amp; services &gt; Palabra del Día &gt; Configure."
          : "Waiting for Home Assistant...";
      this._body.innerHTML = `<div class="empty"><strong>No hay palabras</strong>${hint}</div>`;
      this._lastKey = null;
      return;
    }

    this._card.classList.remove("idle");
    const key = [st.state, a.date, a.word_number, a.english].join("|");
    const changed = this._lastKey !== null && this._lastKey !== key;
    this._lastKey = key;

    const article = cfg.show_article && a.article ? `<span class="article">${esc(a.article)}</span> ` : "";
    const emoji = cfg.show_emoji && a.emoji ? `<span class="emoji">${esc(a.emoji)}</span>` : "";
    const visible = `${cfg.show_article && a.article ? a.article + " " : ""}${a.spanish}`;
    const long = visible.length > 14 ? " long" : "";
    const weight = cfg.bold === false ? " regular" : "";
    // Each .w is a run that cannot wrap; the emoji sticks to what follows it.
    const parts = String(a.spanish).split(" ").map(esc);
    const runs = article ? [`${emoji}${article.trim()}`, ...parts] : [`${emoji}${parts[0]}`, ...parts.slice(1)];
    const words = runs.map((run) => `<span class="w">${run}</span>`).join(" ");
    let html = `<div class="word${long}${weight}" lang="es">${words}</div>`;
    html += `<div class="english" lang="en">${esc(a.english)}</div>`;
    if (cfg.show_example && a.example) {
      html += `<div class="example" lang="es">${esc(a.example)}</div>`;
      if (a.example_english) html += `<div class="example-en" lang="en">${esc(a.example_english)}</div>`;
    }
    this._body.innerHTML = `<div class="${changed ? "fade" : ""}">${html}</div>`;
    this._fitWord();
  }

  /*
   * Shrink the Spanish word until its longest word fits on one line, so it is
   * split only as a last resort (hyphenated in Subtle Cyberpunk). It stays
   * WORD_FLOOR times bigger than the English line, which can shrink to
   * ENGLISH_MIN to make room.
   */
  _fitWord() {
    const el = this._body?.querySelector(".word");
    if (!el) return;
    const english = this._body.querySelector(".english");
    el.style.fontSize = "";
    if (english) english.style.fontSize = "";
    el.classList.remove("hyphenate");
    const room = el.clientWidth;
    if (!room) return;
    el.classList.add("measuring");
    let widest = 0;
    for (const w of el.querySelectorAll(".w")) widest = Math.max(widest, w.getBoundingClientRect().width);
    el.classList.remove("measuring");
    if (widest <= room) return;
    const size = parseFloat(getComputedStyle(el).fontSize);
    const fit = Math.floor((size * room) / widest) - 0.5;
    let floor = 0;
    if (english) {
      const englishSize = parseFloat(getComputedStyle(english).fontSize);
      floor = englishSize * WORD_FLOOR;
      if (fit < floor) {
        const smaller = Math.max(Math.min(ENGLISH_MIN, englishSize), fit / WORD_FLOOR);
        english.style.fontSize = `${smaller}px`;
        floor = smaller * WORD_FLOOR;
      }
    }
    el.style.fontSize = `${Math.max(floor, fit)}px`;
    if (fit < floor - 0.01) el.classList.add("hyphenate"); // too long even at the smallest size
  }

  /* ----- interaction ----- */

  _onDown(e) {
    if (e.button !== 0) return;
    this._start = { x: e.clientX, y: e.clientY };
    this._card.classList.add("holding");
    clearTimeout(this._timer);
    this._timer = setTimeout(() => {
      this._timer = null;
      this._start = null;
      this._card.classList.remove("holding");
      this._next();
    }, HOLD_MS);
  }

  _onMove(e) {
    if (!this._start) return;
    if (Math.hypot(e.clientX - this._start.x, e.clientY - this._start.y) > MOVE_TOLERANCE) {
      this._cancel(true);
    }
  }

  _onUp() {
    const wasTap = this._timer !== null && this._start !== null;
    this._cancel(true);
    if (wasTap) this._tap();
  }

  _cancel(forgetStart) {
    clearTimeout(this._timer);
    this._timer = null;
    if (forgetStart) this._start = null;
    this._card?.classList.remove("holding");
  }

  _tap() {
    if (!this._config?.entity) return;
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        detail: { entityId: this._config.entity },
        bubbles: true,
        composed: true,
      })
    );
  }

  async _next() {
    if (!this._hass || !this._config?.entity) return;
    window.dispatchEvent(new CustomEvent("haptic", { detail: "success" }));
    try {
      await this._hass.callService(DOMAIN, "next_word", { entity_id: this._config.entity });
    } catch (err) {
      this.dispatchEvent(
        new CustomEvent("hass-notification", {
          detail: { message: `Could not change the word: ${err?.message || err}` },
          bubbles: true,
          composed: true,
        })
      );
    }
  }
}

/* ----- visual editor ----- */

const EDITOR_SCHEMA = [
  {
    name: "entity",
    required: true,
    selector: { entity: { filter: { integration: DOMAIN, domain: "sensor" } } },
  },
  {
    name: "design",
    selector: {
      select: {
        mode: "dropdown",
        options: Object.entries(DESIGNS).map(([value, label]) => ({ value, label })),
      },
    },
  },
  {
    name: "font",
    selector: {
      select: {
        mode: "dropdown",
        custom_value: true,
        options: Object.entries(FONTS)
          .filter(([, f]) => !f.hidden)
          .map(([value, f]) => ({ value, label: f.label })),
      },
    },
  },
  {
    name: "font_size",
    selector: {
      number: { min: SIZE_MIN, max: SIZE_MAX, step: 5, mode: "slider", unit_of_measurement: "%" },
    },
  },
  {
    type: "grid",
    name: "",
    schema: [
      { name: "bold", selector: { boolean: {} } },
      { name: "show_title", selector: { boolean: {} } },
      { name: "show_badge", selector: { boolean: {} } },
      { name: "show_article", selector: { boolean: {} } },
      { name: "show_example", selector: { boolean: {} } },
      { name: "show_emoji", selector: { boolean: {} } },
    ],
  },
];

const EDITOR_LABELS = {
  entity: "Word feed (Adults, Kids or Custom)",
  design: "Tile theme",
  font: "Font",
  font_size: "Text size",
  bold: "Bold word",
  show_title: "Show 'Palabra del día' title",
  show_badge: "Show list badge (Adultos, Niños)",
  show_article: "Show el / la",
  show_example: "Show example sentence",
  show_emoji: "Show emoji",
};

class PalabraDelDiaCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = normalizeConfig(config);
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
  }

  async connectedCallback() {
    // Make sure HA's form elements are loaded before first use.
    if (!customElements.get("ha-form") && window.loadCardHelpers) {
      try {
        const helpers = await window.loadCardHelpers();
        const tile = await helpers.createCardElement({ type: "tile", entity: "sun.sun" });
        await tile.constructor.getConfigElement?.();
      } catch (_e) {
        /* the YAML editor still works */
      }
    }
    this._render();
  }

  _render() {
    if (!this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => EDITOR_LABELS[s.name] ?? s.name;
      this._form.computeHelper = (s) =>
        ({
          entity: "Long press the tile for the next word. Words change at midnight.",
          design: "Subtle Cyberpunk: angled tiles with small neon accents. Follows light and dark mode.",
          font: "Pick a font, or type the name of any font installed on your devices.",
          font_size: "100% is the normal size. Resize the tile if big text gets cut off.",
        })[s.name];
      this._form.addEventListener("value-changed", (ev) => {
        ev.stopPropagation();
        this._config = { ...ev.detail.value };
        this.dispatchEvent(
          new CustomEvent("config-changed", {
            detail: { config: this._config },
            bubbles: true,
            composed: true,
          })
        );
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = EDITOR_SCHEMA;
    this._form.data = this._config;
  }
}

if (!customElements.get("palabra-del-dia-card")) {
  customElements.define("palabra-del-dia-card", PalabraDelDiaCard);
}
if (!customElements.get("palabra-del-dia-card-editor")) {
  customElements.define("palabra-del-dia-card-editor", PalabraDelDiaCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "palabra-del-dia-card")) {
  window.customCards.push({
    type: "palabra-del-dia-card",
    name: "Palabra del Día",
    description: "Spanish word of the day with English translation. Long press for the next word.",
    preview: true,
    documentationURL: "https://github.com/dongasaurus/palabradeldia",
  });
}

console.info(`%c PALABRA-DEL-DIA-CARD %c ${CARD_VERSION} `, "background:#c60b1e;color:#fff", "background:#ffc400;color:#000");
