// CBT Co-pilot deck: slides/build/facts.json -> CBT_Copilot_Slides.pptx
// Design: "Plum + speech bubbles" (PLAN_SLIDES.md §3). Every result number comes from facts.json.
//   node slides/build_deck.js          (run slides/extract_facts.py first)
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const sharp = require("sharp");
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const Fi = require("react-icons/fi");

const SKILL = process.env.PPTX_SKILL ||
  "/Users/adonai/.claude/skills/synced/b4dad0ed-37c7-4979-8f2e-040a94ca41cd_ded8d138-e51e-4216-8173-ae4a3f56dc2a/pptx";
// apply_theme.js finds pptxgenjs/jszip through NODE_PATH: point it at this folder's node_modules
process.env.NODE_PATH = [path.join(__dirname, "node_modules"), process.env.NODE_PATH].filter(Boolean).join(path.delimiter);
require("module").Module._initPaths();
const { applyTheme } = require(path.join(SKILL, "scripts/apply_theme.js"));
const { execFileSync } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const F = JSON.parse(fs.readFileSync(path.join(__dirname, "build/facts.json"), "utf8"));
const OUT = path.join(ROOT, "CBT_Copilot_Slides.pptx");
const FIG = (k) => path.join(ROOT, "results/figures", k + ".png");
const TITLE_LINE = (() => { try { return fs.readFileSync(path.join(__dirname, "title_line.txt"), "utf8").trim(); } catch { return ""; } })();

const M = F.methods;
const P = F.prompts;
const D = F.dataset;

// ----------------------------------------------------------------------------- theme + colours
const THEME = {
  name: "CBT Co-pilot Plum", headFontFace: "Arial", bodyFontFace: "Arial",
  colors: { dk1: "1F1A26", lt1: "FFFFFF", dk2: "2B1A3F", lt2: "F2EDF8", accent1: "6B4FA0", accent2: "2A78D6",
            accent3: "EB6834", accent4: "1BAF7A", accent5: "898781", accent6: "EDA100", hlink: "6B4FA0", folHlink: "4A3570" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "CBT Co-pilot";
pres.subject = "LLM tutorial: detecting, classifying and reframing cognitive distortions";
const C = pres.SchemeColor;
const INK = C.text1, PLUM = C.text2, WHITE = C.background1, LAV = C.background2, VIOLET = C.accent1;
const X = { // hex-only extras (PLAN_SLIDES §3b)
  plum: "2B1A3F", surface: "FCFCFB", border: "E2DAEE", muted: "6E6878", lavOnPlum: "CDBFE3", divBg: "0F4D3A",
  badge: "0E7A55", red: "E34948", promptText: "EDE7F6", violetDark: "4A3570", zebra: "F8F5FB", onGreen: "CFEFE2",
};
const FAM = {
  icl: { dot: C.accent2, hex: "2A78D6", tint: "E3EEFB", text: "1F5FAE", label: "ICL" },
  reason: { dot: C.accent3, hex: "EB6834", tint: "FCE6DC", text: "A8441A", label: "Reasoning" },
  bonus: { dot: C.accent4, hex: "1BAF7A", tint: "DDF3EA", text: "0E7A55", label: "★ Bonus" },
  base: { dot: C.accent5, hex: "898781", tint: "EEEDEA", text: "55534E", label: "Baseline" },
  violet: { dot: C.accent1, hex: "6B4FA0", tint: "F2EDF8", text: "4A3570" },
  gold: { dot: C.accent6, hex: "EDA100", tint: "FBF0D0", text: "7A5300" },
  red: { dot: "E34948", hex: "E34948", tint: "FBE3E3", text: "A82726" },
};

// ----------------------------------------------------------------------------- helpers
let _n = 0;
const nm = (s) => `${s}-${++_n}`;
const shadow = () => ({ type: "outer", blur: 8, offset: 2, angle: 90, opacity: 0.12, color: X.plum });

function T(slide, text, o) {
  slide.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 16, color: INK, valign: "top",
                                      objectName: nm("text") }, o));
}
function rr(slide, x, y, w, h, o = {}) {
  const opt = { x, y, w, h, rectRadius: o.r ?? 0.12, objectName: nm(o.name || "card") };
  if (o.fill) opt.fill = { color: o.fill, transparency: o.transparency || 0 };
  else opt.fill = { type: "none" };
  if (o.line) opt.line = { color: o.line, width: o.lineW || 0.75 };
  if (o.shadow) opt.shadow = shadow();
  slide.addShape(pres.ShapeType.roundRect, opt);
}
function circle(slide, x, y, d, fill, name = "dot") {
  slide.addShape(pres.ShapeType.ellipse, { x, y, w: d, h: d, fill: { color: fill }, objectName: nm(name) });
}
function arrow(slide, x1, y1, x2, y2, color = X.violetDark) {
  slide.addShape(pres.ShapeType.line, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, objectName: nm("arrow"),
    line: { color, width: 1.75, endArrowType: "triangle" } });
}
const estW = (s, size, bold = false) => s.length * size * (bold ? 0.0078 : 0.0072);

function chip(slide, x, y, fam, text, o = {}) {
  const f = FAM[fam], h = o.h || 0.34, size = o.size || 12;
  const w = o.w || 0.5 + estW(text, size, true);
  rr(slide, x, y, w, h, { fill: o.fill || f.tint, r: h / 2, name: "chip" });
  if (!o.noDot) circle(slide, x + 0.14, y + h / 2 - 0.065, 0.13, f.dot, "chip-dot");
  T(slide, text, { x: x + (o.noDot ? 0.14 : 0.34), y, w: w - (o.noDot ? 0.28 : 0.42), h, fontSize: size, bold: true,
                   color: o.color || f.text, valign: "middle", align: o.noDot ? "center" : "left" });
  return w;
}
function bonusBadge(slide) {
  rr(slide, 11.25, 0.33, 1.48, 0.34, { fill: X.badge, r: 0.17, name: "bonus-badge" });
  T(slide, "★ BONUS", { x: 11.25, y: 0.33, w: 1.48, h: 0.34, fontSize: 12, bold: true, color: WHITE, align: "center",
                        valign: "middle", charSpacing: 1 });
}
// top-right legend. Default: the method families. Pass [[colorHex, glyph, label], …] when a figure encodes something else
function legend(slide, items) {
  const runs = [];
  items = items || [[FAM.icl.dot, "●", "ICL"], [FAM.reason.dot, "●", "Reasoning"], [FAM.bonus.dot, "●", "★ Bonus"], ["898781", "◆", "Baseline"]];
  items.forEach(([color, g, l], i) => {
    runs.push({ text: g + " ", options: { color } });
    runs.push({ text: l + (i < items.length - 1 ? "    " : ""), options: { color: X.muted } });
  });
  T(slide, runs, { x: 6.9, y: 0.36, w: 5.83, h: 0.3, fontSize: 12, align: "right" });
}
// caveat card (orange tint + alert icon): S11, S12
function warnCard(slide, x, y, w, h, text) {
  rr(slide, x, y, w, h, { fill: FAM.reason.tint, name: "warning-card" });
  iconCircle(slide, x + 0.18, y + (h - 0.42) / 2, 0.42, "alert", FAM.reason.dot);
  T(slide, text, { x: x + 0.72, y: y + 0.08, w: w - 0.87, h: h - 0.16, fontSize: 14, color: FAM.reason.text, valign: "middle" });
}
const NAV = ["Problem", "Methods", "Results", "★ Bonus", "Reframe & safety", "Conclusion"];
function nav(slide, current) {
  const runs = [];
  NAV.forEach((s, i) => {
    runs.push({ text: s, options: { color: s === current ? VIOLET : X.muted, bold: s === current } });
    if (i < NAV.length - 1) runs.push({ text: "  ·  ", options: { color: X.muted } });
  });
  T(slide, runs, { x: 3.6, y: 7.0, w: 6.2, h: 0.3, fontSize: 10, align: "center" });
}
function kicker(slide, text, color = VIOLET) {
  T(slide, text, { x: 0.6, y: 0.4, w: 9.5, h: 0.3, fontSize: 12, bold: true, color, charSpacing: 2 });
}

// speech bubbles: one custom path (rounded body + tail), tail bottom-left (patient) or bottom-right (model / expert).
// The native wedgeRoundRectCallout scales its corners and tail with the shape (tail base = w/4), so big bubbles got
// huge tails and wide bubbles got flat ones. Here corner radius and tail size are fixed in inches on every slide.
const BUB = { r: 0.14, tail: 0.15, base: 0.3, inset: 0.32 };
function bubblePath(w, h, flip) {
  const { r, tail, base, inset } = BUB;
  const fx = (v) => (flip ? w - v : v); // mirror for model / expert bubbles
  const b1 = fx(inset + base), b0 = fx(inset), tip = fx(inset - 0.04); // tail base (far, near) and tip, slanted outwards
  const arc = (stAng) => ({ curve: { type: "arc", wR: r, hR: r, stAng, swAng: 90 } });
  const tailPts = flip ? [{ x: b0, y: h }, { x: tip, y: h + tail }, { x: b1, y: h }]
                       : [{ x: b1, y: h }, { x: tip, y: h + tail }, { x: b0, y: h }];
  return [{ x: r, y: 0 }, { x: w - r, y: 0 }, { x: w, y: r, ...arc(270) }, { x: w, y: h - r }, { x: w - r, y: h, ...arc(0) },
          ...tailPts, { x: r, y: h }, { x: 0, y: h - r, ...arc(90) }, { x: 0, y: r }, { x: r, y: 0, ...arc(180) }, { close: true }];
}
function bubble(slide, kind, x, y, w, h, text, o = {}) {
  const k = { patient: { fill: o.onDark ? "FFFFFF" : X.lavFill || "F2EDF8", line: null, flip: false },
              model: { fill: "FFFFFF", line: "6B4FA0", flip: true },
              expert: { fill: "FFFFFF", line: "898781", flip: true } }[kind];
  const opt = { x, y, w, h: h + BUB.tail, fill: { color: k.fill }, objectName: nm(kind + "-bubble"), points: bubblePath(w, h, k.flip) };
  opt.line = k.line ? { color: k.line, width: 1.25 } : { type: "none" };
  slide.addShape(pres.ShapeType.custGeom, opt);
  if (o.label) {
    const lc = o.onDark ? X.lavOnPlum : kind === "expert" ? "55534E" : VIOLET;
    T(slide, o.label, { x, y: y - 0.27, w, h: 0.22, fontSize: 10, bold: true, color: lc, charSpacing: 1,
                        align: k.flip ? "right" : "left" });
  }
  const code = o.font === "Courier New";
  T(slide, text, { x: x + 0.18, y: y + 0.08, w: w - 0.36, h: h - 0.16, valign: "middle", fontSize: o.size || 16,
                   italic: kind === "patient", color: kind === "patient" ? PLUM : INK,
                   fontFace: code ? "Courier New" : undefined });
}

// figure card: rounded, soft shadow, image inset 0.12 in, size from the PNG's real aspect ratio
const RATIO = {};
function figureCard(slide, key, box, o = {}) {
  const pad = 0.12, r = RATIO[key];
  let iw = box.w - 2 * pad, ih = iw / r;
  if (ih > box.h - 2 * pad) { ih = box.h - 2 * pad; iw = ih * r; }
  const cw = iw + 2 * pad, ch = ih + 2 * pad;
  const cx = o.align === "left" ? box.x : o.align === "right" ? box.x + box.w - cw : box.x + (box.w - cw) / 2;
  const cy = o.valign === "middle" ? box.y + (box.h - ch) / 2 : box.y;
  rr(slide, cx, cy, cw, ch, { fill: X.surface, line: X.border, shadow: true, name: "figure-card" });
  slide.addImage({ path: FIG(key), x: cx + pad, y: cy + pad, w: iw, h: ih, altText: o.alt || key, objectName: nm("figure") });
  return { x: cx, y: cy, w: cw, h: ch };
}

function statTile(slide, x, y, w, h, num, label, o = {}) {
  rr(slide, x, y, w, h, { fill: o.fill || "F2EDF8", name: "stat-tile" });
  const ns = o.numSize || 44;
  T(slide, num, { x: x + 0.2, y: y + 0.14, w: w - 0.4, h: ns / 72 * 1.15, fontSize: ns, bold: true, color: o.numColor || PLUM });
  T(slide, label, { x: x + 0.2, y: y + 0.18 + ns / 72 * 1.15, w: w - 0.4, h: h - 0.3 - ns / 72 * 1.15, fontSize: o.labelSize || 13,
                    color: X.muted });
}

// prompt card: plum rounded rect, Courier New 14pt, role tags in lavender. lines: [{tag}|{text}]
const CW14 = 14 * 0.6 / 72; // Courier New advance at 14pt, inches
function wrap(s, max) {
  const out = []; let cur = "";
  for (const w of s.split(/\s+/)) {
    if ((cur + " " + w).trim().length > max) { if (cur) out.push(cur); cur = w; } else cur = (cur + " " + w).trim();
  }
  if (cur) out.push(cur);
  return out;
}
function promptCard(slide, x, y, w, lines, o = {}) {
  const maxLines = o.maxLines || 12, lh = 0.235;
  const maxChars = Math.floor((w - 0.44) / CW14);
  let flat = [];
  for (const l of lines) {
    if (l.tag) flat.push({ tag: l.tag });
    else wrap(l.text, maxChars).forEach((t) => flat.push({ text: t }));
  }
  if (flat.length > maxLines) { flat = flat.slice(0, maxLines); flat[maxLines - 1] = { text: "…" }; }
  const h = 0.3 + flat.length * lh;
  rr(slide, x, y, w, h, { fill: X.plum, r: 0.12, name: "prompt-card" });
  const runs = flat.map((l, i) => ({
    text: l.tag ? `[${l.tag}]` : l.text,
    options: l.tag ? { fontSize: 11, bold: true, color: X.lavOnPlum, fontFace: "Arial", breakLine: i < flat.length - 1 }
                   : { fontSize: 14, color: X.promptText, fontFace: "Courier New", breakLine: i < flat.length - 1 },
  }));
  T(slide, runs, { x: x + 0.22, y: y + 0.15, w: w - 0.44, h: h - 0.3, lineSpacing: 16.9, valign: "top" });
  return { h, lh, flat };
}

// icons: react-icons -> SVG -> PNG (white), placed on a coloured circle
const ICONS = { shield: Fi.FiShield, search: Fi.FiSearch, tag: Fi.FiTag, message: Fi.FiMessageCircle, cpu: Fi.FiCpu,
                branch: Fi.FiGitBranch, alert: Fi.FiAlertTriangle, check: Fi.FiCheck, x: Fi.FiX, layers: Fi.FiLayers,
                user: Fi.FiUser };
const ICON_PNG = {};
async function renderIcons() {
  for (const [k, C2] of Object.entries(ICONS)) {
    const svg = renderToStaticMarkup(React.createElement(C2, { size: 256 })).replace(/currentColor/g, "#FFFFFF");
    ICON_PNG[k] = "image/png;base64," + (await sharp(Buffer.from(svg)).resize(256, 256).png().toBuffer()).toString("base64");
  }
}
function iconCircle(slide, x, y, d, key, fill = VIOLET) {
  circle(slide, x, y, d, fill, "icon-circle");
  const p = d * 0.24;
  slide.addImage({ data: ICON_PNG[key], x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, altText: key + " icon", objectName: nm("icon") });
}

// ----------------------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "TITLE_DARK", background: { color: X.plum },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.9, y: 1.75, w: 7.2, h: 1.1, fontSize: 60, bold: true,
                                        color: WHITE, margin: 0, valign: "top", align: "left" }, text: "" } }],
});
const footer = [{ text: { text: "CBT Co-pilot · LLMs for healthcare", options: { x: 0.6, y: 7.0, w: 3.0, h: 0.3, fontSize: 10, color: X.muted, margin: 0, valign: "top" } } }];
const titlePh = { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.7, w: 12.1, h: 0.75, fontSize: 32, bold: true,
                                            color: INK, margin: 0, valign: "top", align: "left" }, text: "" } };
const slideNo = { x: 12.13, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: X.muted, align: "right", margin: 0 };
pres.defineSlideMaster({ title: "CONTENT", background: { color: "FFFFFF" }, objects: [titlePh, ...footer], slideNumber: slideNo });
pres.defineSlideMaster({
  title: "APPENDIX", background: { color: "FFFFFF" }, slideNumber: slideNo,
  objects: [{ text: { text: "APPENDIX", options: { x: 0.6, y: 0.4, w: 4, h: 0.3, fontSize: 12, bold: true, color: VIOLET, charSpacing: 2, margin: 0, valign: "top" } } },
            titlePh, ...footer],
});
pres.defineSlideMaster({
  title: "DIVIDER_BONUS", background: { color: X.divBg },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.9, y: 2.0, w: 6.0, h: 2.2, fontSize: 40, bold: true,
                                        color: WHITE, margin: 0, valign: "top", align: "left" }, text: "" } }],
  slideNumber: Object.assign({}, slideNo, { color: X.onGreen }),
});
pres.defineSlideMaster({
  title: "CLOSING_DARK", background: { color: X.plum },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.9, y: 0.8, w: 11.5, h: 0.9, fontSize: 40, bold: true,
                                        color: WHITE, margin: 0, valign: "top", align: "left" }, text: "" } }],
  slideNumber: Object.assign({}, slideNo, { color: X.lavOnPlum }),
});

let section = "";
function addSlide(master, sec, title, notes) {
  if (sec !== section) { pres.addSection({ title: sec }); section = sec; }
  const s = pres.addSlide({ masterName: master, sectionTitle: sec });
  s.addText(title, { placeholder: "title" });
  s.addNotes(notes);
  return s;
}
const SEC = { prob: "Problem & data", meth: "Methods & prompts", res: "Results", bonus: "★ Bonus",
              ref: "Reframing & safety", conc: "Conclusion", app: "Appendix" };

// ============================================================================= slides
function S1() {
  const s = addSlide("TITLE_DARK", SEC.prob, "CBT Co-pilot",
    `Hi, this is CBT Co-pilot, my tutorial on generative AI for healthcare. The healthcare issue is cognitive behavioural therapy, or CBT: patients learn to spot "thinking traps" like the one in this bubble, where a B on a midterm turns into "I will fail the whole program". I built a co-pilot that detects such distortions, names the type and suggests a reframe, behind a safety gate. Everything runs on public data and a local open model, ${F.model}, on ${D.eval_n} test posts. A star marks bonus work throughout. This is a course tutorial, not a clinical tool.`);
  T(s, "LLM TUTORIAL · GENERATIVE AI FOR HEALTHCARE", { x: 0.9, y: 1.3, w: 9, h: 0.35, fontSize: 13, bold: true, color: X.lavOnPlum, charSpacing: 2 });
  T(s, "Detecting, classifying and reframing cognitive distortions with prompting, reasoning and a last-layer probe",
    { x: 0.9, y: 3.0, w: 6.6, h: 1.4, fontSize: 20, color: X.lavOnPlum });
  bubble(s, "patient", 8.3, 2.05, 4.3, 1.3, `“${F.safety.demo[0].text}”`, { label: "PATIENT", onDark: true, size: 16 });
  chip(s, 10.95, 3.7, "violet", "thinking trap?", { fill: "FFFFFF" });
  T(s, "Safety gate   →   Detect   →   Classify   →   Reframe", { x: 0.9, y: 4.75, w: 7, h: 0.4, fontSize: 16, bold: true, color: WHITE });
  if (TITLE_LINE) T(s, TITLE_LINE, { x: 0.9, y: 5.75, w: 11.5, h: 0.4, fontSize: 16, bold: true, color: WHITE });
  T(s, `Public data only  ·  ${D.eval_n} test posts  ·  ${F.model.replace("-mlx", "")} local  ·  ★ = bonus work`,
    { x: 0.9, y: 6.35, w: 11.5, h: 0.35, fontSize: 13, color: X.lavOnPlum });
}

function S2() {
  const s = addSlide("CONTENT", SEC.prob, "Spotting thinking traps is the core skill of CBT",
    `Cognitive distortions are automatic, exaggerated negative inferences, such as "they must be annoyed with me". CBT trains patients to catch, check and change them, but between sessions nobody gives feedback on that practice. The co-pilot is meant to fill that gap as support, not as a replacement for a clinician. It works in four steps. A safety gate first screens for crisis language and sends those messages to a human. Then the model detects whether a distortion is present, classifies which of ten types it is, and writes a balanced reframe. The rest of the talk evaluates each step.`);
  kicker(s, "PROBLEM"); nav(s, "Problem");
  const rows = ["CBT teaches patients to catch → check → change distorted thoughts",
                "Practice between therapy sessions gets no feedback",
                "Goal: a co-pilot that flags the trap, names it and suggests a reframe, as support for a clinician, not a replacement"];
  rows.forEach((t, i) => {
    const y = 1.95 + i * 1.25;
    circle(s, 0.6, y, 0.46, VIOLET, "num");
    T(s, String(i + 1), { x: 0.6, y, w: 0.46, h: 0.46, fontSize: 16, bold: true, color: WHITE, align: "center", valign: "middle" });
    T(s, t, { x: 1.3, y: y + 0.02, w: 4.6, h: 1.05, fontSize: 16 });
  });
  const nodes = [["shield", "Safety gate", "crisis language\n→ a human"], ["search", "Detect", "distorted or not?"],
                 ["tag", "Classify", "which of 10 traps?"], ["message", "Reframe", "a balanced thought"]];
  const x0 = 6.35, step = 1.58;
  rr(s, 6.2, 1.75, 6.53, 3.2, { fill: "F2EDF8", name: "flow-card" });
  nodes.forEach(([ic, name, cap], i) => {
    const cx = x0 + i * step;
    iconCircle(s, cx + 0.22, 2.1, 0.9, ic, i === 0 ? PLUM : VIOLET);
    T(s, name, { x: cx - 0.1, y: 3.15, w: 1.55, h: 0.32, fontSize: 15, bold: true, align: "center" });
    T(s, cap, { x: cx - 0.1, y: 3.5, w: 1.55, h: 0.7, fontSize: 13, color: X.muted, align: "center" });
    if (i < 3) arrow(s, cx + 1.2, 2.55, cx + step + 0.14, 2.55);
  });
  T(s, "One post at a time · the gate runs before any reframing", { x: 6.45, y: 4.35, w: 6.1, h: 0.35, fontSize: 13, color: X.violetDark, align: "center" });
  bubble(s, "patient", 6.2, 5.45, 4.1, 0.85, `“${F.safety.demo[1].text}”`, { label: "PATIENT · SYNTHETIC EXAMPLE", size: 14 });
  chip(s, 10.55, 5.7, "violet", "Mind Reading?");
  chip(s, 0.6, 5.9, "base", "Course tutorial · not a clinical or diagnostic tool");
}

function S3() {
  const s = addSlide("CONTENT", SEC.prob, "Ten thinking traps the model must tell apart",
    `These are the ten distortion types from Shreevastava and Foltz 2021, with the exact definitions I put in every prompt. Some pairs are easy to confuse, such as magnification versus fortune-telling, or mental filter versus overgeneralization. There is also an eleventh class, No Distortion, for posts that report facts or feelings without an unsupported negative inference. Keep this confusability in mind: it is why type-classification scores stay low for every method, and why even human annotators agreed on the type only ${F.refs.human_type_agree.v} of the time.`);
  kicker(s, "PROBLEM"); nav(s, "Problem");
  const cw = 2.226, ch = 2.1, gx = 0.25, gy = 0.2;
  P.defs.forEach(([name, def], i) => {
    const x = 0.6 + (i % 5) * (cw + gx), y = 1.7 + Math.floor(i / 5) * (ch + gy);
    rr(s, x, y, cw, ch, { fill: "F2EDF8", name: "trap-card" });
    T(s, String(i + 1).padStart(2, "0"), { x: x + 0.18, y: y + 0.14, w: 0.6, h: 0.25, fontSize: 11, bold: true, color: VIOLET });
    T(s, name, { x: x + 0.18, y: y + 0.4, w: cw - 0.3, h: 0.55, fontSize: 15, bold: true, color: PLUM, valign: "top" });
    const dy = name.length >= 19 ? 0.95 : 0.72; // two-line names push the definition down
    T(s, def, { x: x + 0.18, y: y + dy, w: cw - 0.3, h: ch - dy - 0.08, fontSize: 14, color: INK });
  });
  T(s, [{ text: "+ No Distortion: ", options: { bold: true, color: PLUM } },
        { text: P.no_distortion, options: { color: INK } }], { x: 0.6, y: 6.32, w: 12.1, h: 0.4, fontSize: 14 });
}

function S4() {
  const s = addSlide("CONTENT", SEC.prob, `${D.total.toLocaleString("en-US")} posts, labelled by humans who often disagree`,
    `The main dataset is Shreevastava and Foltz 2021: ${D.total.toLocaleString("en-US")} patient questions from an online therapist Q&A service, ${D.train.toLocaleString("en-US")} for training and ${D.test} for testing. The chart shows the dominant labels; No Distortion is by far the biggest class. I evaluate every method on the same stratified sample of ${D.eval_n} test posts with seed ${F.config.seed}, and ${D.distorted_pct} of them are distorted. The labels are noisy: annotators agreed only ${F.refs.human_det_agree.v} of the time on whether a post is distorted and ${F.refs.human_type_agree.v} on the type. For reframing I use Sharma et al. 2023, and for safety only five synthetic messages.`);
  kicker(s, "DATA"); nav(s, "Problem");
  const fc = figureCard(s, "fig0_class_distribution", { x: 0.6, y: 1.7, w: 6.6, h: 4.45 }, { align: "left",
    alt: "Bar chart: dominant distortion labels, train vs test; No Distortion is the largest class" });
  T(s, "Source: Shreevastava & Foltz 2021 (CLPsych) · HF mirror danthareja/cognitive-distortion",
    { x: 0.6, y: fc.y + fc.h + 0.15, w: 6.85, h: 0.45, fontSize: 11, color: X.muted });
  const tx = 7.55, tw = 2.5, th = 1.32;
  statTile(s, tx, 1.7, tw, th, D.total.toLocaleString("en-US"), `posts\n${D.train.toLocaleString("en-US")} train · ${D.test} test`, { numSize: 36 });
  statTile(s, tx + tw + 0.18, 1.7, tw, th, String(D.eval_n), `stratified eval posts\nseed ${F.config.seed}`, { numSize: 36 });
  statTile(s, tx, 3.2, tw, th, D.distorted_pct, "of eval posts are distorted", { numSize: 36 });
  statTile(s, tx + tw + 0.18, 3.2, tw, th, F.refs.human_type_agree.v, `human agreement on type (${F.refs.human_det_agree.v} on distorted?)`, { numSize: 36 });
  rr(s, tx, 4.75, 5.18, 0.95, { fill: "FFFFFF", line: X.border, name: "data-card" });
  T(s, [{ text: "Reframing: ", options: { bold: true, color: PLUM } },
        { text: `Sharma et al. 2023, ~600 situation/thought pairs + expert reframes (CC BY-NC-ND 4.0); ${F.reframe_n} scored here` }],
    { x: tx + 0.2, y: 4.83, w: 4.8, h: 0.8, fontSize: 14, valign: "middle" });
  rr(s, tx, 5.85, 5.18, 0.6, { fill: "FFFFFF", line: X.border, name: "data-card" });
  T(s, [{ text: "Safety: ", options: { bold: true, color: PLUM } }, { text: "5 synthetic, non-graphic messages" }],
    { x: tx + 0.2, y: 5.85, w: 4.8, h: 0.6, fontSize: 14, valign: "middle" });
}

function S5() {
  const s = addSlide("CONTENT", SEC.meth, "Fourteen methods across ICL, reasoning and ★ bonus",
    `I compared fourteen methods. In-context learning: zero-shot, one-shot with one random or one nearest demo, few-shot with ${F.config.k} random demos, and few-shot with the ${F.config.k} nearest demos by MiniLM similarity. Reasoning: zero-shot chain of thought, self-consistency with ${F.config.sc_n} samples, tree of thought, and Diagnosis-of-Thought. The bonus work combines both, few-shot chain of thought with kNN demos, and uses the last layer of an LLM: a linear probe, a tree of thought whose branches the probe proposes, and the course lecture's ClinicalBERT embedding recipe. An S-BERT plus SVM baseline anchors everything. All LLM methods see the same ${D.eval_n} posts and return the same JSON.`);
  kicker(s, "METHODS"); nav(s, "Methods");
  const cols = [
    ["icl", "In-context learning", [["zero_shot", "definitions + JSON contract"], ["one_shot_knn", "1 random or 1 nearest demo", "M1a / M2a  one-shot"], ["few_shot_random", `${F.config.k} random train demos`], ["few_shot_knn", `${F.config.k} nearest demos (MiniLM)`]]],
    ["reason", "Reasoning", [["zero_shot_cot", "“Let's think step by step”"], ["self_consistency", `${F.config.sc_n} samples, majority vote`], ["tree_of_thought", "propose → score → prune"], ["dot", "3-stage clinical interview"]]],
    ["bonus", "★ Bonus", [["few_shot_cot_knn", "kNN demos with rationales from human evidence"], ["last_layer_probe", "logistic regression on a 1.5B model's last layer"], ["clinicalbert_probe", "course lecture embedding recipe + the same probe", "B3  ClinicalBERT ★"], ["probe_guided_tot", "the probe proposes the ToT branches"]]],
    ["base", "Non-LLM baseline", [["sbert_svm", "MiniLM embeddings + SVM"]]],
  ];
  const cw = 2.88, gap = 0.203;
  cols.forEach(([fam, head, items], c) => {
    const x = 0.6 + c * (cw + gap);
    chip(s, x, 1.68, fam, head);
    items.forEach(([key, det, name], i) => {
      const y = 2.15 + i * 1.0;
      rr(s, x, y, cw, 0.92, { fill: "FFFFFF", line: X.border, name: "method-card" });
      T(s, name || M[key].name.replace(/^(\w+) /, "$1  "), { x: x + 0.14, y: y + 0.07, w: cw - 0.24, h: 0.3, fontSize: 14, bold: true, color: FAM[fam].text });
      T(s, det, { x: x + 0.14, y: y + 0.37, w: cw - 0.24, h: 0.5, fontSize: 14, color: X.muted });
    });
  });
  rr(s, 0.6 + 3 * (cw + gap), 3.15, cw, 0.92, { fill: "EEEDEA", name: "ref-card" });
  T(s, `Reference: S&F 2021 reported S-BERT + SVM detection F1 ${F.refs.sf_svm_f1.v}`, { x: 0.6 + 3 * (cw + gap) + 0.14, y: 3.19, w: cw - 0.28, h: 0.84, fontSize: 14, color: "55534E", valign: "middle" });
  T(s, `Same ${D.eval_n} posts  ·  same JSON contract  ·  T = 0 unless sampling  ·  rubric:`, { x: 0.6, y: 6.13, w: 12.1, h: 0.3, fontSize: 14, color: X.muted });
  let cx = 0.6;
  cx += chip(s, cx, 6.5, "icl", "ICL → Level 3") + 0.15;
  cx += chip(s, cx, 6.5, "reason", "CoT + ToT → full marks") + 0.15;
  chip(s, cx, 6.5, "bonus", "Reasoning + ICL, last layer → ★ bonus");
}

function S6() {
  const s = addSlide("CONTENT", SEC.meth, "One base prompt, four variations",
    `Every prompt starts from this base: a role, the ten definitions, the patient's text, and a strict one-line JSON contract, numbered one to four on the card. The variants only change what is added: random or nearest-neighbour demos, a "let's think step by step" trigger, or five sampled answers with a majority vote. Below the card is the zero-shot answer for item 19. Its gold label is ${P.gold19}, so this is a miss. In the appendix you can see that no method names ${P.gold19} for this post, which shows how ambiguous these posts are.`);
  kicker(s, "PROMPTS"); nav(s, "Methods");
  const lines = [{ tag: "system" }, { text: P.role }, { text: "Cognitive distortion types:" },
                 { text: `- ${P.defs[0][0]}: ${P.defs[0][1]}` }, { text: "- … 9 more definitions + No Distortion" },
                 { tag: "user" }, { text: 'Patient speech: """<post>"""' }, { text: "Does this speech contain a cognitive distortion?" },
                 { text: "Output format: one line of JSON:" }, { text: '{"distorted", "types", "evidence"}' }];
  const pc = promptCard(s, 0.6, 1.7, 6.3, lines);
  const idx = (pred) => pc.flat.findIndex(pred);
  const marks = [[idx((l) => l.text && l.text.startsWith("You are")), "1"], [idx((l) => l.text && l.text.startsWith("- ")), "2"],
                 [idx((l) => l.text && l.text.startsWith("Patient")), "3"], [idx((l) => l.text && l.text.startsWith("{")), "4"]];
  marks.forEach(([i, n]) => {
    const y = 1.7 + 0.15 + i * pc.lh - 0.02;
    circle(s, 6.98, y, 0.28, VIOLET, "callout");
    T(s, n, { x: 6.98, y, w: 0.28, h: 0.28, fontSize: 12, bold: true, color: WHITE, align: "center", valign: "middle" });
  });
  T(s, ["role", "definitions", "input", "JSON contract"].flatMap((t, i) => [
        { text: `${i + 1} `, options: { bold: true, color: VIOLET } }, { text: t + (i < 3 ? "    " : ""), options: { color: X.muted } }]),
    { x: 0.6, y: 1.7 + pc.h + 0.08, w: 6.3, h: 0.3, fontSize: 14 });
  const by = 1.7 + pc.h + 0.75;
  bubble(s, "model", 0.6, by, 6.3, 0.6, '{"distorted": false, "types": [], "evidence": ""}', { label: "MODEL · M0 ZERO-SHOT · ITEM 19", font: "Courier New", size: 14 });
  T(s, `Gold label: ${P.gold19}, so a miss (see A3)`, { x: 0.6, y: by + 0.76, w: 5.2, h: 0.3, fontSize: 14, color: X.muted });
  T(s, "What each variant adds", { x: 7.5, y: 1.7, w: 5.2, h: 0.3, fontSize: 14, bold: true, color: X.muted });
  const diffs = [["icl", "M1", `+ ${F.config.k} random train demos`, null],
                 ["icl", "M2", `+ ${F.config.k} nearest demos, most similar last (Liu et al. 2022)`, "S&F 2021: “similar ≠ same distortion”"],
                 ["reason", "M3", "+ “Let's think step by step.” (Kojima et al. 2022)", null],
                 ["reason", "M5", `M3 × ${F.config.sc_n} at T = 0.7, then a majority vote (Wang et al. 2023)`, null]];
  let y = 2.1;
  diffs.forEach(([fam, code, txt, note]) => {
    const h = note ? 1.25 : 0.95;
    rr(s, 7.5, y, 5.23, h, { fill: "FFFFFF", line: X.border, name: "diff-card" });
    chip(s, 7.68, y + 0.17, fam, code, { noDot: true, w: 0.62 });
    T(s, txt, { x: 8.45, y: y + 0.12, w: 4.15, h: 0.7, fontSize: 15, valign: "middle" });
    if (note) T(s, note, { x: 8.45, y: y + 0.84, w: 4.15, h: 0.3, fontSize: 13, italic: true, color: FAM.reason.text });
    y += h + 0.15;
  });
}

function S7() {
  const cd = P.cot_demo, m4 = M.few_shot_cot_knn;
  const s = addSlide("CONTENT", SEC.meth, "Demos carry rationales from human evidence",
    `This is the bonus combination of reasoning and in-context learning. Each of the ${F.config.k} nearest demos carries a short rationale, built from the post's human-annotated "distorted part", so the reasoning shown in the demos comes from human evidence rather than from an LLM. No-Distortion demos get a fixed rationale. The model then reasons the same way about the new post: quote the key evidence, match it to a definition, then give the JSON. It is the best prompt on both tasks: detection F1 ${m4.det_f1} and type weighted F1 ${m4.wf1}.`);
  kicker(s, "★ REASONING + ICL"); nav(s, "Methods"); bonusBadge(s);
  const lines = [{ tag: `user · a kNN demo (1 of ${F.config.k})` }, { text: `Patient speech: """${cd.speech}"""` },
                 { text: `Reasoning: Key evidence: "${cd.evidence}". This matches ${cd.label}: ${cd.definition}` },
                 { text: `{"distorted": true, "types": ${JSON.stringify(cd.types).replace(/,/g, ", ")}, …}` }];
  const pc = promptCard(s, 0.6, 1.7, 7.0, lines, { maxLines: 13 });
  // assembly flow, top-aligned with the stat tile on the right (y 5.0)
  const fy = Math.max(5.0, 1.7 + pc.h + 0.35);
  T(s, "How the prompt is assembled", { x: 0.6, y: fy, w: 7, h: 0.3, fontSize: 14, bold: true, color: X.muted });
  const steps = [`${F.config.k} nearest posts`, "+ rationale + JSON", "query: reason first"];
  const sw = 2.1, sg = 0.35;
  steps.forEach((t, i) => {
    const x = 0.6 + i * (sw + sg);
    chip(s, x, fy + 0.45, "bonus", t, { noDot: true, size: 14, w: sw, h: 0.6 });
    if (i < 2) arrow(s, x + sw + 0.04, fy + 0.75, x + sw + sg - 0.04, fy + 0.75, X.badge);
  });
  // numbered points: equal gaps between items whatever their line count
  const pts = [["Rationales come from the dataset's human-annotated distorted_part, not from an LLM", 3],
               ["No-Distortion demos get a fixed rationale", 1],
               [`${F.config.k} kNN demos, then chain of thought on the query`, 2]];
  const lineH = 0.27, gapY = 0.5;
  let py = 1.75;
  pts.forEach(([t, lines], i) => {
    circle(s, 8.0, py, 0.42, FAM.bonus.dot, "num");
    T(s, String(i + 1), { x: 8.0, y: py, w: 0.42, h: 0.42, fontSize: 14, bold: true, color: WHITE, align: "center", valign: "middle" });
    T(s, t, { x: 8.6, y: py + 0.02, w: 4.1, h: lines * lineH + 0.1, fontSize: 16 });
    py += Math.max(0.42, lines * lineH) + gapY;
  });
  statTile(s, 8.0, 5.0, 4.73, 1.55, `${m4.det_f1} · ${m4.wf1}`, "Best prompt on both tasks: detection F1 · type weighted F1", { numSize: 40, numColor: FAM.bonus.text, fill: FAM.bonus.tint });
}

function S8() {
  const t = M.tree_of_thought;
  const s = addSlide("CONTENT", SEC.meth, "Tree-of-thought: propose, score, prune",
    `Tree of thought follows Yao et al. 2023. The model first proposes up to three candidate distortions, each with quoted evidence, at temperature 0.7, and No Distortion is always added as a branch. Each branch is then argued for and against and scored from 1 to 10 at temperature 0. Branches scoring at least ${F.config.tot_thr} survive, the best one wins, and a second type is added if it is within one point. In this example two branches survive. The method costs ${t.calls} calls per item, ${t.mult} the tokens of zero-shot.`);
  kicker(s, "REASONING"); nav(s, "Methods");
  figureCard(s, "fig8_tot_tree_example", { x: 0.6, y: 1.7, w: 8.2, h: 5.0 }, { align: "left",
    alt: "Tree-of-thought diagram for one item: three branches scored, two selected" });
  rr(s, 9.1, 1.7, 3.63, 4.78, { fill: "F2EDF8", name: "steps-card" });
  T(s, "How M6 works", { x: 9.3, y: 1.85, w: 3.2, h: 0.32, fontSize: 16, bold: true, color: PLUM });
  const st = ["Propose ≤ 3 candidates + quoted evidence (T = 0.7)", "“No Distortion” is always a branch",
              "Argue for / against → score 1–10 (T = 0)", `Keep scores ≥ ${F.config.tot_thr}; add a 2nd type if within 1 point`];
  st.forEach((x, i) => {
    const y = 2.35 + i * 0.78;
    circle(s, 9.3, y + 0.02, 0.32, FAM.reason.dot, "num");
    T(s, String(i + 1), { x: 9.3, y: y + 0.02, w: 0.32, h: 0.32, fontSize: 12, bold: true, color: WHITE, align: "center", valign: "middle" });
    T(s, x, { x: 9.75, y, w: 2.85, h: 0.72, fontSize: 14 });
  });
  T(s, `${t.calls} calls · ${t.mult} tokens`, { x: 9.3, y: 5.55, w: 3.3, h: 0.45, fontSize: 22, bold: true, color: FAM.reason.text });
  T(s, "per item, vs M0 (Yao et al. 2023)", { x: 9.3, y: 5.98, w: 3.3, h: 0.3, fontSize: 12, color: X.muted });
}

function S9() {
  const dt = P.dot, m7 = M.dot;
  const s = addSlide("CONTENT", SEC.meth, "Diagnosis-of-Thought: a three-stage interview",
    `Diagnosis-of-Thought, from Chen, Lu and Wang 2023, imitates a clinical interview in three stages. First it separates objective facts from subjective thoughts. Then it weighs the reasons for and against the thought. Then it names the underlying cognition mode. Only then does it answer yes or no and give the top two types. I ran it as one multi-turn chat, which the paper leaves open, so it needs ${m7.calls} calls per item and ${m7.mult} the tokens of zero-shot. On item 19 it says "${dt.final_yes}" and picks ${dt.final_types}; the gold label is ${P.gold19}.`);
  kicker(s, "REASONING"); nav(s, "Methods");
  const rows = [["S1 · SUBJECTIVITY", dt.q1, `“…${dt.a[0]}”`], ["S2 · CONTRASTIVE REASONING", dt.q2, `“…${dt.a[1]}”`],
                ["S3 · SCHEMA", dt.q3, `“…${dt.a[2]} …”`], ["FINAL ANSWER", "Distorted? yes / no + top-2 types + JSON", `${dt.final_yes} · ${dt.final_types}  (gold: ${P.gold19})`]];
  rows.forEach(([lab, q, a], i) => {
    const y = 1.98 + i * 1.17;
    bubble(s, "patient", 0.6, y, 5.5, 0.68, q, { label: "PROMPT · " + lab, size: 14 });
    // one model label for the whole column: repeating it put a label right under every tail above it
    bubble(s, "model", 6.4, y, 6.33, 0.68, a, { label: i === 0 ? "MODEL ANSWERS · M7 · ITEM 19" : undefined, size: 14 });
  });
  T(s, `One multi-turn chat (the paper leaves this open) · ${m7.calls} calls/item · ${m7.mult} tokens vs M0 · Chen, Lu & Wang 2023`,
    { x: 0.6, y: 6.5, w: 12.1, h: 0.3, fontSize: 12, color: X.muted });
}

// ----------------------------------------------------------------------------- technique showcase
// Grader feedback: one slide per technique (zero-shot, one-shot, few-shot, CoT, ToT) with its template, ONE real API
// request and response, the model's reasoning and its behaviour. All exchanges come from results/api_requests/*.json
// (recorded live by notebook §4) via facts.json.
const SH = F.showcase, SCI = F.sc_item;
const HL = { icl: "9CC8FF", reason: "FFB38A", bonus: "8FE0BF" };       // highlighted (added) template lines on plum
const API_PATH = "/v1/chat/completions";

function wrapCode(s, max) {
  if (s.length <= max) return [s];
  const lead = s.match(/^\s*/)[0];
  const out = []; let cur = "";
  for (const w of s.trim().split(/ +/)) {
    const pre = out.length ? lead + " " : lead;
    if ((pre + cur + (cur ? " " : "") + w).length > max && cur) { out.push(pre + cur); cur = w; }
    else cur = cur ? cur + " " + w : w;
  }
  if (cur) out.push((out.length ? lead + " " : lead) + cur);
  return out;
}
// code card: Courier New 13 pt. dark = plum (templates, code); light = lavender (wire-level JSON)
function codeCard(slide, x, y, w, lines, o = {}) {
  const size = o.size || 13, lh = size * 1.2 / 72, dark = o.dark !== false;
  const maxChars = Math.floor((w - 0.4) / (size * 0.6 / 72));
  const flat = [];
  for (const l of lines) {
    const it = typeof l === "string" ? { text: l } : l;
    if (it.tag) flat.push(it);
    else wrapCode(it.text, maxChars).forEach((t) => flat.push(Object.assign({}, it, { text: t })));
  }
  const h = 0.28 + flat.length * lh;
  rr(slide, x, y, w, h, dark ? { fill: X.plum, name: "code-card" } : { fill: "F7F4FB", line: X.border, name: "code-card" });
  const runs = flat.map((l, i) => ({
    text: l.tag ? `[${l.tag}]` : (l.text || " "),
    options: l.tag ? { fontSize: 10.5, bold: true, color: dark ? X.lavOnPlum : VIOLET, fontFace: "Arial", breakLine: i < flat.length - 1 }
                   : { fontSize: size, fontFace: "Courier New", color: l.hl ? (dark ? HL[l.hl] : FAM[l.hl].text) : (dark ? X.promptText : INK),
                       bold: !!l.hl, breakLine: i < flat.length - 1 },
  }));
  T(slide, runs, { x: x + 0.2, y: y + 0.14, w: w - 0.4, h: h - 0.28, lineSpacing: lh * 72, valign: "top" });
  return { h, y2: y + h, n: flat.length };
}
function label(slide, x, y, w, text, color = VIOLET) {
  T(slide, text, { x, y, w, h: 0.24, fontSize: 10.5, bold: true, color, charSpacing: 1 });
}
// model-output bubble with Courier lines (pre-wrapped) + a usage caption under it
function responseBubble(slide, x, y, w, call, lines, lab) {
  const lh = 13 * 1.2 / 72, h = 0.22 + lines.length * lh;
  bubble(slide, "model", x, y, w, h, lines.join("\n"), { label: lab, font: "Courier New", size: 13 });
  T(slide, `usage: ${call.prompt_tokens} prompt + ${call.completion_tokens} completion tokens · finish_reason "${call.finish}"`,
    { x, y: y + h + 0.2, w, h: 0.22, fontSize: 11, color: X.muted, align: "right" });
  return y + h + 0.42;
}
function famTag(slide, fam) {
  const text = fam === "icl" ? "In-context learning" : "Reasoning";
  const w = 0.5 + estW(text, 12, true);
  chip(slide, 12.73 - w, 0.33, fam, text, { w });
}
function verdict(d) {
  const ans = d.distorted ? d.types.join(" + ") : "not distorted";
  return { ok: d.correct, text: `${d.correct ? "✓" : "✗"} ${ans}` };
}
// behaviour card (bottom left): the answer vs gold, what the model did, and the 200-post numbers for the method
function behaviourCard(slide, x, y, w, h, d, text) {
  const m = M[d.method], v = verdict(d);
  rr(slide, x, y, w, h, { fill: "F2EDF8", name: "behaviour-card" });
  const cw = chip(slide, x + 0.2, y + 0.14, v.ok ? "bonus" : "red", v.text, { noDot: true, size: 12.5, h: 0.34 });
  T(slide, `gold: ${SCI.gold}`, { x: x + 0.35 + cw, y: y + 0.14, w: 1.8, h: 0.34, fontSize: 12.5, color: X.muted, valign: "middle" });
  T(slide, text, { x: x + 0.2, y: y + 0.56, w: w - 0.4, h: h - 0.98, fontSize: 14, valign: "top" });
  T(slide, [{ text: `${D.eval_n} posts: `, options: { color: X.muted } },
            { text: `det. F1 ${m.det_f1} · type wF1 ${m.wf1}`, options: { bold: true, color: PLUM } },
            { text: ` · ${m.tokens} tokens/post`, options: { color: X.muted } }],
    { x: x + 0.2, y: y + h - 0.4, w: w - 0.4, h: 0.28, fontSize: 12 });
}

const SYS_T = [{ tag: "system" }, "You are an expert clinical psychologist …",
               "Cognitive distortion types:", "- {type}: {definition}      × 10", "No Distortion: {definition}"];
const SYS_SAME = [{ tag: "system" }, "{same role + 10 definitions as zero-shot}"];
const ASK_T = ["Does this speech contain a cognitive distortion?",
               'Output ONE JSON line: {"distorted": true|false,', ' "types": [≤ 2 types], "evidence": "<quote>"}'];
const TPL = {
  zero_shot: [...SYS_T, { tag: "user" }, 'Patient speech: """{patient_speech}"""', ...ASK_T, "Answer with ONLY the JSON line."],
  one_shot: [...SYS_SAME, { tag: "user" },
             { text: "Here is an analyzed example from the same service:", hl: "icl" },
             { text: '### Example 1 Patient speech: """{example}"""', hl: "icl" },
             { text: 'Answer: {"distorted": …, "types": ["{label}"]}', hl: "icl" },
             { text: "### Now analyze this speech", hl: "icl" },
             'Patient speech: """{patient_speech}"""', ...ASK_T, "Answer with ONLY the JSON line."],
  few_shot: [...SYS_SAME, { tag: "user" },
             { text: "Here are analyzed examples from the same service:", hl: "icl" },
             { text: '### Example 1 Patient speech: """{example_1}"""', hl: "icl" },
             { text: 'Answer: {"distorted": …, "types": ["{label_1}"]}', hl: "icl" },
             { text: `### Example 2 … ${F.config.k}: same, most similar last`, hl: "icl" },
             { text: "### Now analyze this speech", hl: "icl" },
             'Patient speech: """{patient_speech}"""', ...ASK_T, "Answer with ONLY the JSON line."],
  cot: [...SYS_SAME, { tag: "user" }, 'Patient speech: """{patient_speech}"""', ...ASK_T,
        { text: "Let's think step by step. First reason concisely", hl: "reason" },
        { text: "(fact vs. interpretation, which definition fits", hl: "reason" },
        { text: "best), then write the JSON line as the LAST line.", hl: "reason" }],
};

function techSlide(key, n, fam, title, behave, notes) {
  const d = SH[key], c = d.calls[0];
  const s = addSlide("CONTENT", SEC.meth, title, notes);
  kicker(s, `TECHNIQUE ${n} OF 5 · ${d.name.toUpperCase()}`); nav(s, "Methods"); famTag(s, fam);
  label(s, 0.6, 1.6, 5.85, "TEMPLATE · {placeholders} filled per post · added part in colour");
  const tc = codeCard(s, 0.6, 1.88, 5.85, TPL[key]);
  label(s, 6.75, 1.6, 5.98, `ONE REAL API REQUEST · POST ${API_PATH} · ITEM ${SCI.id}`);
  const rc = codeCard(s, 6.75, 1.88, 5.98, c.req_lines, { dark: false });
  responseBubble(s, 6.75, rc.y2 + 0.45, 5.98, c, c.resp_lines, `API RESPONSE · HTTP ${c.status} · ${c.latency} s · choices[0].message.content`);
  const by = tc.y2 + 0.25;
  behaviourCard(s, 0.6, by, 5.85, 6.85 - by, d, behave);
  return s;
}

function TAPI() {
  const c = SH.zero_shot.calls[0], p = c.params;
  const s = addSlide("CONTENT", SEC.meth, "Every LLM call is one HTTP POST to a chat API",
    `Before the techniques, here is how they talk to the model. The code uses the openai Python SDK, which sends one HTTP POST to the chat completions endpoint of the local Ollama server, so the cost is zero and no text leaves the laptop. The body holds the model id, the messages with their roles, temperature 0, a token limit, a seed, and reasoning effort none, which turns off Qwen's hidden thinking. The response carries the text in choices zero message content, plus token usage. Only the base URL, key and model id change for OpenAI. This is the real zero-shot call for item ${SCI.id}: ${c.latency} seconds, ${c.prompt_tokens + c.completion_tokens} tokens.`);
  kicker(s, "HOW THE API IS USED"); nav(s, "Methods");
  label(s, 0.6, 1.6, 6.0, "PYTHON · openai SDK · src/cbt_copilot/llm.py");
  const pc = codeCard(s, 0.6, 1.88, 6.0, [
    "from openai import OpenAI",
    'client = OpenAI(api_key="ollama",',
    `    base_url="${F.config.base_url}")`,
    "resp = client.chat.completions.create(",
    `    model="${p.model}",`,
    '    messages=[{"role": "system", "content": SYS},',
    '              {"role": "user", "content": prompt}],',
    `    temperature=${p.temperature}, max_tokens=${p.max_tokens}, seed=${p.seed},`,
    `    reasoning_effort="${p.reasoning_effort}")   # thinking off`,
    { text: "text = resp.choices[0].message.content", hl: "icl" },
    { text: "tokens = resp.usage.prompt_tokens, \\", hl: "icl" },
    { text: "         resp.usage.completion_tokens", hl: "icl" },
  ]);
  const notes = [["violet", "Same body works on api.openai.com: change base_url, key, model"],
                 ["bonus", "Local Ollama: $0, no patient text leaves the laptop"],
                 ["base", "Recorded live, replayed in the notebook; one call re-sent live"]];
  notes.forEach(([fam, t], i) => chip(s, 0.6, pc.y2 + 0.3 + i * 0.47, fam, t, { size: 12.5, w: 6.0 }));
  label(s, 6.95, 1.6, 5.78, "HTTP REQUEST · what the SDK sends");
  const rq = codeCard(s, 6.95, 1.88, 5.78, [
    { text: `POST ${c.url}`, hl: "icl" },
    "Content-Type: application/json",
    "Authorization: Bearer ***",
    `{"model": "${p.model}",`,
    ' "messages": [{"role": "system", "content": "…"},',
    '              {"role": "user", "content": "…"}],',
    ` "max_tokens": ${p.max_tokens}, "reasoning_effort": "${p.reasoning_effort}",`,
    ` "seed": ${p.seed}, "temperature": ${p.temperature}}`,
  ], { dark: false });
  label(s, 6.95, rq.y2 + 0.2, 5.78, `HTTP RESPONSE · ${c.status} OK · ${c.latency} s · zero-shot, item ${SCI.id}`);
  const ans = JSON.stringify({ distorted: SH.zero_shot.distorted, types: SH.zero_shot.types }).replace(/"/g, '\\"').replace(/,/g, ", ").replace(/:/g, ": ");
  codeCard(s, 6.95, rq.y2 + 0.48, 5.78, [
    `{"id": "${c.resp_id}", "model": "${c.resp_model}",`,
    ' "choices": [{"message": {"role": "assistant",',
    { text: `   "content": "${ans.slice(0, -1)}, …}"},`, hl: "icl" },
    `   "finish_reason": "${c.finish}"}],`,
    { text: ` "usage": {"prompt_tokens": ${c.prompt_tokens},`, hl: "icl" },
    { text: `           "completion_tokens": ${c.completion_tokens}}}`, hl: "icl" },
  ], { dark: false });
}

function TOTA() {
  const d = SH.tot, c = d.calls[0];
  const props = d.tree.filter((b) => b.type !== "No Distortion").map((b) => b.type);
  const s = addSlide("CONTENT", SEC.meth, `Tree-of-thought, call 1: the proposals miss ${SCI.gold}`,
    `Technique five is tree of thought, from Yao et al. 2023. It is not one call but a small search. Call one, at temperature 0.7, asks the model to propose up to three different candidate distortions, each with a verbatim quote as evidence. For this post it proposed ${props.join(", ")}. No Distortion is always added as a fourth branch, so the search can also conclude that nothing is wrong. Each branch is then judged in its own call, which is the next slide. In total ToT used ${d.n_calls} calls and ${d.tokens} tokens on this post.`);
  kicker(s, "TECHNIQUE 5 OF 5 · TREE-OF-THOUGHT"); nav(s, "Methods"); famTag(s, "reason");
  label(s, 0.6, 1.6, 5.85, "TEMPLATE · 1 propose call, then 1 evaluate call per branch");
  const tc = codeCard(s, 0.6, 1.88, 5.85, [
    ...SYS_SAME, { tag: "user · call 1: PROPOSE (T = 0.7)" }, 'Patient speech: """{patient_speech}"""',
    { text: "Tree-of-thought step 1 (PROPOSE): up to 3", hl: "reason" },
    { text: "DIFFERENT candidate distortions, quoted evidence", hl: "reason" },
    'Output JSON: {"candidates": [{"type", "evidence"}]}',
    { tag: "user · calls 2…: EVALUATE, one per branch (T = 0)" }, 'Patient speech: """{patient_speech}"""',
    'Hypothesis: the dominant distortion is "{type}"',
    { text: "Argue FOR, then AGAINST; rate the fit 1-10.", hl: "reason" },
    'LAST line: {"score": <integer 1-10>}',
  ]);
  label(s, 6.75, 1.6, 5.98, `CALL 1 OF ${d.n_calls} · API REQUEST · POST ${API_PATH}`);
  const rc = codeCard(s, 6.75, 1.88, 5.98, c.req_lines, { dark: false });
  responseBubble(s, 6.75, rc.y2 + 0.45, 5.98, c, c.resp_lines, `API RESPONSE · HTTP ${c.status} · ${c.latency} s · ${props.length} candidates`);
  const by = tc.y2 + 0.25;
  rr(s, 0.6, by, 5.85, 6.85 - by, { fill: "F2EDF8", name: "behaviour-card" });
  T(s, "THE TREE GROWS", { x: 0.8, y: by + 0.13, w: 4, h: 0.24, fontSize: 10.5, bold: true, color: VIOLET, charSpacing: 1 });
  T(s, [{ text: props.join("  ·  "), options: { bold: true, color: FAM.reason.text, breakLine: true } },
        { text: `+ No Distortion (always added) → ${d.tree.length} evaluate calls next`, options: { color: INK, breakLine: true } },
        { text: `${SCI.gold}, the gold label, is not among the proposals.`, options: { bold: true, color: FAM.red.text } }],
    { x: 0.8, y: by + 0.45, w: 5.45, h: 6.85 - by - 0.6, fontSize: 14, valign: "top", paraSpaceAfter: 4 });
}

function TOTB(behave) {
  const d = SH.tot, m6 = M.tree_of_thought;
  const sel = d.calls.slice(1).map((c, i) => [c, d.tree[i]]);
  const win = d.tree.reduce((a, b) => ((b.score ?? -1) > (a.score ?? -1) ? b : a));
  const show = sel.find(([, b]) => b.type === win.type) || sel[0];
  const s = addSlide("CONTENT", SEC.meth, `Tree-of-thought, calls 2–${d.n_calls}: no branch reaches ${F.config.tot_thr}`, behave.notes);
  kicker(s, "TECHNIQUE 5 OF 5 · TREE-OF-THOUGHT"); nav(s, "Methods"); famTag(s, "reason");
  figureCard(s, "fig11_tot_showcase", { x: 0.6, y: 1.65, w: 6.1, h: 3.75 }, { align: "left", alt: `Tree-of-thought for item ${SCI.id}: branches and scores` });
  label(s, 6.95, 1.6, 5.78, `CALL ${sel.indexOf(show) + 2} OF ${d.n_calls} · EVALUATE "${show[1].type}" · T = 0`);
  const c = show[0];
  responseBubble(s, 6.95, 1.95, 5.78, c, c.resp_lines, "");
  const v = verdict(d);
  const by = 5.6;
  rr(s, 0.6, by, 12.13, 1.25, { fill: "F2EDF8", name: "behaviour-card" });
  T(s, "BEHAVIOUR", { x: 0.8, y: by + 0.13, w: 1.6, h: 0.24, fontSize: 10.5, bold: true, color: VIOLET, charSpacing: 1 });
  const cw = chip(s, 2.2, by + 0.08, v.ok ? "bonus" : "red", v.text, { noDot: true, size: 12, h: 0.32 });
  T(s, `gold: ${SCI.gold}`, { x: 2.35 + cw, y: by + 0.08, w: 2.2, h: 0.32, fontSize: 12, color: X.muted, valign: "middle" });
  T(s, behave.text, { x: 0.8, y: by + 0.5, w: 7.6, h: 0.65, fontSize: 14 });
  T(s, [{ text: `All ${D.eval_n} posts: `, options: { color: X.muted } }, { text: `detection F1 ${m6.det_f1} · type wF1 ${m6.wf1}`, options: { bold: true, color: PLUM } },
        { text: ` · ${m6.calls} calls, ${m6.mult} the tokens of zero-shot`, options: { color: X.muted } }],
    { x: 8.6, y: by + 0.5, w: 3.95, h: 0.65, fontSize: 12.5 });
}

function TCMP(title, notes, take) {
  const s = addSlide("CONTENT", SEC.meth, title, notes);
  kicker(s, "SAME POST, FIVE TECHNIQUES"); nav(s, "Methods"); legend(s, [[FAM.icl.dot, "●", "ICL"], [FAM.reason.dot, "●", "Reasoning"]]);
  bubble(s, "patient", 0.6, 1.95, 12.13, 0.62, `“${SCI.post}”`, { label: `PATIENT · ITEM ${SCI.id} · GOLD: ${SCI.gold.toUpperCase()}`, size: 14 });
  const hdr = ["Technique", "What the prompt adds", "Calls", "Tokens", `Answer on item ${SCI.id}`, `${D.eval_n}-post det. F1`, "type wF1"]
    .map((t, i) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: X.plum }, fontSize: 13, align: i > 1 && i !== 4 ? "center" : "left", valign: "middle" } }));
  const adds = { zero_shot: "role + 10 definitions + JSON", one_shot: "+ 1 solved example (nearest)",
                 few_shot: `+ ${F.config.k} solved examples (nearest)`, cot: "+ “Let's think step by step”",
                 tot: "propose → evaluate → select" };
  const rows = [hdr];
  Object.keys(SH).forEach((k, r) => {
    const d = SH[k], m = M[d.method], fam = k === "cot" || k === "tot" ? "reason" : "icl", v = verdict(d);
    const fill = { color: r % 2 ? X.zebra : "FFFFFF" };
    const o = (e = {}) => Object.assign({ fontSize: 14, color: "1F1A26", fill, valign: "middle" }, e);
    rows.push([{ text: [{ text: "● ", options: { color: FAM[fam].hex } }, { text: d.name, options: { bold: true, color: "1F1A26" } }], options: o() },
               { text: adds[k], options: o({ color: "55534E" }) },
               { text: String(d.n_calls), options: o({ align: "center" }) },
               { text: d.tokens.toLocaleString("en-US"), options: o({ align: "center" }) },
               { text: v.text, options: o({ bold: true, color: v.ok ? X.badge : FAM.red.text }) },
               { text: m.det_f1, options: o({ align: "center" }) }, { text: m.wf1, options: o({ align: "center" }) }]);
  });
  s.addTable(rows, { x: 0.6, y: 3.05, w: 12.13, colW: [1.95, 2.85, 0.8, 0.85, 3.58, 1.1, 1.0], rowH: [0.42, 0.44, 0.44, 0.44, 0.44, 0.44],
                     border: { type: "solid", pt: 0.75, color: X.border }, fontFace: "Arial", margin: [0.03, 0.08, 0.03, 0.08], objectName: nm("technique-table") });
  rr(s, 0.6, 6.0, 12.13, 0.65, { fill: X.plum, r: 0.12, name: "lesson" });
  T(s, take, { x: 0.85, y: 6.0, w: 11.6, h: 0.65, fontSize: 16, bold: true, color: WHITE, valign: "middle" });
}

function RSHOTS(title, notes, pts) {
  const s = addSlide("CONTENT", SEC.res, title, notes);
  kicker(s, "RESULTS · ZERO-, ONE-, FEW-SHOT"); nav(s, "Results");
  legend(s, [[FAM.icl.dot, "●", "kNN demos"], ["898781", "■", "random demos"]]);
  figureCard(s, "fig10_shots", { x: 0.6, y: 1.7, w: 8.6, h: 5.1 }, { align: "left", alt: "Detection F1 and type weighted F1 for 0, 1 and 8 demonstrations, random vs kNN" });
  let y = 1.7;
  pts.forEach(([big, lab, fam]) => {
    rr(s, 9.5, y, 3.23, 1.6, { fill: FAM[fam].tint, name: "stat-tile" });
    T(s, big, { x: 9.68, y: y + 0.12, w: 2.9, h: 0.55, fontSize: 26, bold: true, color: FAM[fam].text });
    T(s, lab, { x: 9.68, y: y + 0.7, w: 2.9, h: 0.8, fontSize: 13, color: X.muted });
    y += 1.72;
  });
}

// ----------------------------------------------------------------------------- technique slides (build order wrappers)
const ZS = SH.zero_shot, OS = SH.one_shot, FS = SH.few_shot, CT = SH.cot, TT = SH.tot;
const usage = (d) => d.calls.reduce((a, c) => [a[0] + c.prompt_tokens, a[1] + c.completion_tokens], [0, 0]);
function TZERO() {
  const c = ZS.calls[0];
  techSlide("zero_shot", 1, "icl", "Zero-shot: definitions alone pick the wrong trap",
    `Detection right, type wrong. Its evidence is the hypocrisy sentence; it never quotes “My Stepdad is crazy”. No reasoning to inspect, so we cannot see why.`,
    `Technique one, zero-shot. On the left is the template: a system message with the role and the ten definitions, and a user message with the patient's text and a strict one-line JSON contract. There are no examples. On the right is the real request for item ${SCI.id}, a 13-year-old describing her stepdad, gold label ${SCI.gold}, and the real response: ${c.prompt_tokens} prompt and ${c.completion_tokens} completion tokens. The model says distorted, which is right, but names ${ZS.types.join(" and ")}. It never quotes "My Stepdad is crazy". With no reasoning, we cannot see why. Over ${D.eval_n} posts zero-shot scores detection F1 ${M.zero_shot.det_f1}.`);
}
function TONE() {
  const c = OS.calls[0];
  techSlide("one_shot", 2, "icl", "One-shot: a single No-Distortion demo still misleads",
    `Its one demo is labelled ${OS.demo_labels[0]}, yet it answers distorted, anchored on the stepdad's “300+ pounds” wish: his words, not her prediction.`,
    `Technique two, one-shot. The template adds exactly one solved example before the post, shown in blue: the most similar training post with its gold JSON answer. That neighbour is labelled ${OS.demo_labels[0]}, and the model still says distorted, answering ${OS.types.join(" and ")}. It anchors on "I hope you end up weighing 300 pounds", which is the stepdad's wish, not the girl's own prediction. One example teaches the format, not the boundaries between labels. The prompt grew to ${c.prompt_tokens} tokens. Even so, over ${D.eval_n} posts this nearest-neighbour one-shot is the best in-context method: detection F1 ${M.one_shot_knn.det_f1} at ${M.one_shot_knn.mult} the zero-shot tokens.`);
}
function TFEW() {
  const c = FS.calls[0], li = FS.demo_labels.lastIndexOf(SCI.gold) + 1;
  techSlide("few_shot", 3, "icl", "Few-shot: a Labeling neighbour steers it right",
    `Demo ${li} of ${FS.demo_labels.length} is a solved ${SCI.gold} case; it quotes the gold span exactly. Caveat: the batch run said Mind Reading.`,
    `Technique three, few-shot. Now there are ${FS.demo_labels.length} solved examples, the nearest training posts, with the most similar last, so the prompt grows to ${c.prompt_tokens} tokens. One of them is a ${SCI.gold} case. This time the model answers ${SCI.gold} and quotes exactly the annotated span, "My Stepdad is crazy". The answer is only the JSON line, ${c.completion_tokens} tokens. One caveat: in the cached ${D.eval_n}-post batch run the same prompt answered Mind Reading. Local inference is not bit-reproducible, so all scores come from one fixed run. Over ${D.eval_n} posts eight kNN demos score detection F1 ${M.few_shot_knn.det_f1}, no better than one demo.`);
}
function TCOT() {
  const c = CT.calls[0];
  techSlide("cot", 4, "reason", "Chain-of-thought: it tests four traps before answering",
    `Separates fact from interpretation, tests four traps, rejects one-shot's mistake (the quote is his, not her prediction) and picks ${CT.types.join(" + ")}.`,
    `Technique four, zero-shot chain of thought. The only change from zero-shot is the orange line: think step by step, reason first, and put the JSON last. The answer becomes ${c.completion_tokens} tokens of visible reasoning. The model separates facts from interpretation and tests four traps in turn. It rejects Mind Reading because the 300-pound quote is the stepdad's statement, not the patient's prediction, which is exactly one-shot's mistake. It concludes ${SCI.gold}, because she calls him crazy. That reasoning makes the answer auditable, which matters in a clinical setting. Over ${D.eval_n} posts CoT scores detection F1 ${M.zero_shot_cot.det_f1} at ${M.zero_shot_cot.mult} the zero-shot tokens.`);
}
function TOTB_() {
  const m6 = M.tree_of_thought, best = TT.tree.reduce((a, b) => ((b.score ?? -1) > (a.score ?? -1) ? b : a));
  TOTB({
    text: `No proposal was ${SCI.gold}, so the best branch scored ${best.score} < ${F.config.tot_thr} → “not distorted”. The evaluator even names ${SCI.gold} as stronger. A tree is only as good as its proposals.`,
    notes: `Calls two to ${TT.n_calls} evaluate each branch at temperature zero: the model argues for and against the hypothesis and gives a score from one to ten. Shown is the best branch, ${best.type}, scored ${best.score}. Its evaluation even says a stronger candidate might be ${SCI.gold}. But ${SCI.gold} was never proposed, so it cannot be selected. No branch reaches the threshold of ${F.config.tot_thr}, so the answer is not distorted. A tree is only as good as its proposals. That explains ToT's profile over ${D.eval_n} posts: the highest precision, ${m6.prec}, but the lowest recall, ${m6.rec}, at ${m6.mult} the tokens of zero-shot. In the cached batch run the proposals did include ${SCI.gold}, and ToT got it right.`,
  });
}
function TCMP_() {
  const right = Object.values(SH).filter((d) => d.correct).map((d) => d.name);
  const [zu, tu] = [usage(ZS), usage(TT)];
  TCMP(`Same post: only ${right.map((n) => n.toLowerCase().replace("chain-of-thought", "CoT")).join(" and ")} name the trap`,
    `Here is the same post through all five techniques. Zero-shot and one-shot name the wrong trap. Few-shot and chain of thought name ${SCI.gold}. Tree of thought says not distorted, because its proposals missed ${SCI.gold}. Cost grows from ${ZS.n_calls} call and ${(zu[0] + zu[1]).toLocaleString("en-US")} tokens for zero-shot to ${TT.n_calls} calls and ${(tu[0] + tu[1]).toLocaleString("en-US")} tokens for tree of thought, and more tokens did not buy a better answer. The right-hand columns show that this matches the ${D.eval_n}-post picture: the single-call methods sit close together, and tree of thought trades recall for precision. Chain of thought is the only technique that shows why it decided.`,
    `Only ${right.join(" and ").toLowerCase()} name ${SCI.gold}; chain-of-thought is the only one that shows why`);
}
function RSHOTS_() {
  const a = M.one_shot_knn, b = M.few_shot_knn, r = M.few_shot_random, z = M.zero_shot;
  RSHOTS("One nearest demo matches eight at a third of the tokens",
    `This figure isolates the number of demonstrations: zero, one or eight, chosen at random or as the nearest training posts. With nearest-neighbour demos, one example already gives detection F1 ${a.det_f1} and type weighted F1 ${a.wf1}, against ${b.det_f1} and ${b.wf1} for eight, at ${a.mult} instead of ${b.mult} the zero-shot tokens. Random demos help less, and eight random demos are the worst in-context setting, below zero-shot at ${z.det_f1}. The confidence intervals are about plus or minus 0.06 and overlap, so this is a trend, not a proven difference. Similar examples matter more than many examples.`,
    [[`${a.det_f1} / ${a.wf1}`, `M2a, 1 nearest demo · detection F1 / type wF1 · ${a.mult} tokens`, "icl"],
     [`${b.det_f1} / ${b.wf1}`, `M2, ${F.config.k} nearest demos · ${b.mult} tokens`, "icl"],
     [`${r.det_f1} / ${r.wf1}`, `M1, ${F.config.k} random demos: the lowest in-context setting`, "base"]]);
}

// ----------------------------------------------------------------------------- ★ B3: the course lecture's recipe
function B3S() {
  const b3 = M.clinicalbert_probe, b2 = M.last_layer_probe, b1 = M.sbert_svm, L = F.b3_layers;
  const s = addSlide("CONTENT", SEC.bonus, "Lecture recipe: ClinicalBERT trails a 1.5B LLM",
    `This slide follows the course lecture BERT and ClinicalBERT, slides 13 and 17 to 19. On the left is the lecture's code: run Bio_ClinicalBERT with hidden states on, take one layer, and average its token vectors into a 768-dimensional sentence embedding. Slide 13 recommends the last layer; the slide-19 code takes the second-to-last, so I tried both. The lecture stops at the embedding, so the downstream classifier is my addition: the same logistic-regression probe as B2. The last layer reaches detection F1 ${b3.det_f1} and type weighted F1 ${b3.wf1}; the second-to-last ${L.second_to_last.det_f1} and ${L.second_to_last.wf1}. Both trail the 1.5B Qwen probe on type, ${b2.wf1}. ClinicalBERT learned from clinicians' notes, not patients' own words.`);
  kicker(s, "★ COURSE LECTURE RECIPE"); nav(s, "★ Bonus"); bonusBadge(s);
  label(s, 0.6, 1.6, 6.2, "LECTURE CODE, CONDENSED · 'BERT AND CLINICALBERT', SLIDES 17–19");
  const cc = codeCard(s, 0.6, 1.88, 6.2, [
    "model = AutoModel.from_pretrained(",
    '    "emilyalsentzer/Bio_ClinicalBERT",',
    "    output_hidden_states=True)",
    "encoded = tokenizer.encode_plus(text,",
    "    add_special_tokens=True, return_tensors='pt')",
    "outputs = model(encoded['input_ids'])",
    "hidden_states = outputs[2]   # 13 × [1 × len × 768]",
    { text: "token_vecs = hidden_states[-2][0]  # or [-1]", hl: "reason" },
    "sentence_embedding = torch.mean(token_vecs, dim=0)",
    { tag: "our addition: the downstream task (same probe as B2)" },
    { text: "X = StandardScaler().fit_transform(embeddings)", hl: "bonus" },
    { text: "LogisticRegression(class_weight='balanced', C=CV)", hl: "bonus" },
    { text: "  .fit(X, distorted)  ·  .fit(X, distortion_type)", hl: "bonus" },
  ]);
  T(s, "Slide 13: “The last layer … we usually use this as embeddings for other tasks”. The slide-19 code selects the second-to-last layer, so both are tested.",
    { x: 0.6, y: cc.y2 + 0.15, w: 6.2, h: 0.62, fontSize: 13, color: X.muted });
  label(s, 7.1, 1.6, 5.63, `EVAL SAMPLE · n = ${D.eval_n} · LOGISTIC-REGRESSION PROBE`);
  const hdr = ["Embedding", "Detection F1", "Type wF1"].map((t, i) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: X.plum }, fontSize: 13, align: i ? "center" : "left", valign: "middle" } }));
  const rows = [hdr];
  [["B3 ★ ClinicalBERT, last layer", L.last, "bonus", true], ["B3 ★ ClinicalBERT, 2nd-to-last", L.second_to_last, "bonus", false],
   ["B2 ★ Qwen2.5-1.5B, last layer", b2, "bonus", false], ["B1 MiniLM + SVM", b1, "base", false]].forEach(([n, v, fam, bold], r) => {
    const o = (e = {}) => Object.assign({ fontSize: 14, color: "1F1A26", fill: { color: r % 2 ? X.zebra : "FFFFFF" }, valign: "middle", align: "center", bold }, e);
    rows.push([{ text: [{ text: fam === "base" ? "◆ " : "● ", options: { color: FAM[fam].hex } }, { text: n, options: { color: "1F1A26", bold } }], options: o({ align: "left" }) },
               { text: v.det_f1, options: o() }, { text: v.wf1, options: o() }]);
  });
  s.addTable(rows, { x: 7.1, y: 1.88, w: 5.63, colW: [3.13, 1.3, 1.2], rowH: [0.42, 0.4, 0.4, 0.4, 0.4],
                     border: { type: "solid", pt: 0.75, color: X.border }, fontFace: "Arial", margin: [0.03, 0.08, 0.03, 0.08], objectName: nm("b3-table") });
  const y = 4.3;
  rr(s, 7.1, y, 5.63, 2.55, { fill: "F2EDF8", name: "callout-card" });
  T(s, "WHAT THIS SHOWS", { x: 7.3, y: y + 0.13, w: 4, h: 0.24, fontSize: 10.5, bold: true, color: VIOLET, charSpacing: 1 });
  T(s, [{ text: "No LLM call: one 110M-parameter forward pass per post.", options: { bullet: true, breakLine: true } },
        { text: `Type wF1 ${b3.wf1}–${L.second_to_last.wf1}: above B1 (${b1.wf1}), at the level of zero- to few-shot prompts.`, options: { bullet: true, breakLine: true } },
        { text: `Below B2 (${b2.wf1}): ClinicalBERT read clinicians' ICU notes, not patients' own words.`, options: { bullet: true } }],
    { x: 7.3, y: y + 0.45, w: 5.23, h: 2.0, fontSize: 14, paraSpaceAfter: 6, valign: "top" });
}

function S10() {
  const s = addSlide("CONTENT", SEC.res, "Scoreboard: a ★ bonus method leads both tasks",
    `Here is the full scoreboard on ${D.eval_n} posts, with bootstrap confidence intervals. The best method on both tasks is the bonus few-shot CoT plus kNN, at ${M.few_shot_cot_knn.det_f1} detection F1 and ${M.few_shot_cot_knn.wf1} type weighted F1. The non-LLM S-BERT plus SVM baseline is strong for detection at ${M.sbert_svm.det_f1} but weak on type at ${M.sbert_svm.wf1}. Notice the cost columns: self-consistency and Diagnosis-of-Thought use ${M.self_consistency.mult} and ${M.dot.mult} the tokens of zero-shot without beating the best single-call prompt.`);
  kicker(s, "RESULTS"); nav(s, "Results"); legend(s);
  const best = (k) => F.main_rows.reduce((a, b) => (parseFloat(M[b][k]) > parseFloat(M[a][k]) ? b : a));
  const bDet = best("det_f1"), bWf1 = best("wf1");
  // two-line headers on purpose: "[95% CI]" no longer splits as "[95%" / "CI]"
  const hdr = ["Method", "Detection F1\n[95% CI]", "Type weighted F1\n[95% CI]", "Calls\nper item", "Tokens\nper item", "× tokens\nvs M0"]
    .map((t, i) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: X.plum }, fontSize: 13, align: i ? "center" : "left", valign: "middle" } }));
  const rows = [hdr];
  F.main_rows.forEach((k, r) => {
    const d = M[k], f = FAM[d.family], fill = { color: r % 2 ? X.zebra : "FFFFFF" };
    const o = (extra = {}) => Object.assign({ fontSize: 14, color: "1F1A26", fill, valign: "middle", align: "center" }, extra);
    rows.push([
      { text: [{ text: d.family === "base" ? "◆ " : "● ", options: { color: f.hex } }, { text: d.name.replace(" (lecture recipe)", ""), options: { color: "1F1A26" } }], options: o({ align: "left" }) },
      { text: `${d.det_f1} ${d.det_ci}`, options: o(k === bDet ? { bold: true, color: X.badge } : {}) },
      { text: `${d.wf1} ${d.wf1_ci}`, options: o(k === bWf1 ? { bold: true, color: X.badge } : {}) },
      { text: d.calls === "0" ? "–" : d.calls, options: o() },
      { text: d.tokens === "0" ? "–" : d.tokens, options: o() },
      { text: d.mult, options: o() },
    ]);
  });
  s.addTable(rows, { x: 0.6, y: 1.65, w: 12.13, colW: [3.75, 2.4, 2.4, 1.1, 1.25, 1.23], rowH: [0.45, ...F.main_rows.map(() => 0.315)],
                     border: { type: "solid", pt: 0.75, color: X.border }, fontFace: "Arial", margin: [0.03, 0.1, 0.03, 0.1], objectName: nm("scoreboard") });
  T(s, `n = ${D.eval_n} · bootstrap 95% CI (1,000 resamples) · ${F.model}, thinking off · B1–B3 use no LLM calls · best detection and type score in bold green`,
    { x: 0.6, y: 6.6, w: 12.1, h: 0.3, fontSize: 11, color: X.muted });
}

function S11() {
  const m4 = M.few_shot_cot_knn;
  const s = addSlide("CONTENT", SEC.res, `Detection: few-shot CoT + kNN ★ leads at F1 ${parseFloat(m4.det_f1).toFixed(2)}`,
    `For detection, few-shot CoT plus kNN leads with F1 ${m4.det_f1}, precision ${m4.prec} and recall ${m4.rec}. But be careful: because ${D.distorted_pct} of posts are distorted, simply answering "distorted" every time scores F1 ${D.always_f1}. So F1 alone rewards over-detection. Diagnosis-of-Thought reaches ${M.dot.det_f1} by flagging almost everything, with recall ${M.dot.rec}. Probe-guided ToT is the opposite: precision ${M.probe_guided_tot.prec} but recall ${M.probe_guided_tot.rec}. That is why I report precision and recall, not F1 alone.`);
  kicker(s, "RESULTS · DETECTION"); nav(s, "Results"); legend(s);
  figureCard(s, "fig1_detection_f1", { x: 0.6, y: 1.65, w: 8.0, h: 5.1 }, { align: "left", alt: "Detection F1 with 95% CIs per method" });
  statTile(s, 8.9, 1.65, 3.83, 1.45, m4.det_f1, `F1 · P ${m4.prec} · R ${m4.rec} (M4 ★)`, { numSize: 44, numColor: FAM.bonus.text, fill: FAM.bonus.tint });
  warnCard(s, 8.9, 3.3, 3.83, 1.4, `Always answering “distorted” scores ${D.always_f1}, so F1 alone rewards over-detection`);
  rr(s, 8.9, 4.9, 3.83, 1.85, { fill: "FFFFFF", line: X.border, name: "pr-card" });
  T(s, "Precision / recall", { x: 9.1, y: 5.0, w: 3.4, h: 0.3, fontSize: 14, bold: true, color: PLUM });
  [["dot", "M7 DoT"], ["few_shot_cot_knn", "M4 ★"], ["probe_guided_tot", "M8 ★"]].forEach(([k, lab], i) => {
    const y = 5.4 + i * 0.42;
    circle(s, 9.1, y + 0.09, 0.14, FAM[M[k].family].dot, "dot");
    T(s, lab, { x: 9.35, y, w: 1.6, h: 0.32, fontSize: 14 });
    T(s, `${M[k].prec} / ${M[k].rec}`, { x: 10.9, y, w: 1.65, h: 0.32, fontSize: 14, bold: true, align: "right" });
  });
}

function S12() {
  const m4 = M.few_shot_cot_knn;
  const s = addSlide("CONTENT", SEC.res, `Naming the trap is hard: best weighted F1 ${m4.wf1}`,
    `Naming the distortion is much harder. The best method again is few-shot CoT plus kNN at weighted F1 ${m4.wf1}, ${m4.d_wf1} over zero-shot, with top-2 accuracy ${m4.top2}. For context, the original paper's models stayed at or below ${F.refs.sf_type_max.v}, GPT-4 with Diagnosis-of-Thought reached ${F.refs.dot_gpt4_dot_wf1.v}, and human annotators agreed on the type only ${F.refs.human_type_agree.v} of the time. That is context, not a hard ceiling. Interestingly, Diagnosis-of-Thought detects well but types poorly, at ${M.dot.wf1}.`);
  kicker(s, "RESULTS · CLASSIFICATION"); nav(s, "Results"); legend(s);
  figureCard(s, "fig2_classification_wf1", { x: 0.6, y: 1.65, w: 8.0, h: 5.1 }, { align: "left", alt: "Type weighted F1 with 95% CIs per method" });
  // same right-column grammar as S11: M4 stat tile(s), a reference card, then the caveat as a warning card
  statTile(s, 8.9, 1.65, 3.83, 1.45, m4.wf1, `M4 ★ ${m4.wf1_ci} vs M0 ${M.zero_shot.wf1} (${m4.d_wf1})`, { numSize: 44, numColor: FAM.bonus.text, fill: FAM.bonus.tint });
  statTile(s, 8.9, 3.25, 3.83, 1.1, m4.top2, "M4 ★ top-2 accuracy", { numSize: 32, numColor: FAM.bonus.text, fill: FAM.bonus.tint });
  rr(s, 8.9, 4.5, 3.83, 1.05, { fill: "FFFFFF", line: X.border, name: "ref-card" });
  T(s, [{ text: "For context (not a ceiling)", options: { bold: true, color: PLUM, breakLine: true } },
        { text: `S&F 2021 ≤ ${F.refs.sf_type_max.v} · GPT-4 + DoT ${F.refs.dot_gpt4_dot_wf1.v} · humans agree ${F.refs.human_type_agree.v}`, options: { color: INK } }],
    { x: 9.1, y: 4.58, w: 3.45, h: 0.9, fontSize: 14, valign: "middle" });
  warnCard(s, 8.9, 5.7, 3.83, 1.05, `M7 DoT detects well (${M.dot.det_f1}) but types poorly (${M.dot.wf1})`);
}

function S13() {
  const t = M.tree_of_thought, sc = M.self_consistency, m4 = M.few_shot_cot_knn, kv = F.knn_vs_rand;
  const s = addSlide("CONTENT", SEC.res, "More reasoning tokens did not buy more accuracy",
    `Is extra reasoning worth the tokens? Mostly not. Tree of thought costs ${t.mult} the tokens of zero-shot and changes detection F1 by ${t.d_det} and type F1 by only ${t.d_wf1}. Self-consistency costs ${sc.mult} for ${sc.d_det} and ${sc.d_wf1}. The best return is few-shot CoT plus kNN: ${m4.mult} the tokens for ${m4.d_det} and ${m4.d_wf1}. Nearest-neighbour demos beat random demos by ${kv.d_det} and ${kv.d_wf1}, but the confidence intervals overlap, so that is a trend, not evidence against the original paper's claim. API cost was zero; tokens are the cost proxy.`);
  kicker(s, "RESULTS · COST"); nav(s, "Results"); legend(s);
  // box height capped so the card always ends above the Δ footnote at y 6.55, whatever the PNG's aspect ratio
  figureCard(s, "fig5_cost_vs_f1", { x: 0.6, y: 1.65, w: 8.9, h: 4.85 }, { align: "left", alt: "Tokens per item vs detection F1 and type weighted F1" });
  // every tile: header (method · token multiple), the two deltas in the same order, then a one-line reading
  const tiles = [["reason", `ToT · ${t.mult}`, t.d_det, t.d_wf1, "detection drops sharply"],
                 ["reason", `Self-consistency · ${sc.mult}`, sc.d_det, sc.d_wf1, "small type gain only"],
                 ["bonus", `M4 ★ · ${m4.mult} · best return`, m4.d_det, m4.d_wf1, "gains on both tasks"],
                 ["icl", "kNN vs random demos", kv.d_det, kv.d_wf1, "a trend only: CIs overlap"]];
  const th = 1.18, tg = 0.13;
  tiles.forEach(([fam, h, dDet, dWf1, note], i) => {
    const y = 1.65 + i * (th + tg);
    rr(s, 9.75, y, 2.98, th, { fill: FAM[fam].tint, name: "cost-tile" });
    T(s, h, { x: 9.92, y: y + 0.09, w: 2.7, h: 0.3, fontSize: 14, bold: true, color: FAM[fam].text });
    T(s, [{ text: "Δ F1 ", options: { color: X.muted } }, { text: dDet, options: { bold: true } },
          { text: "   Δ wF1 ", options: { color: X.muted } }, { text: dWf1, options: { bold: true } }],
      { x: 9.92, y: y + 0.44, w: 2.7, h: 0.32, fontSize: 15 });
    T(s, note, { x: 9.92, y: y + 0.8, w: 2.7, h: 0.28, fontSize: 14, italic: true, color: INK });
  });
  T(s, "Δ = change vs M0 zero-shot (last tile: kNN vs random demos) · × = tokens vs M0 · $0 API cost: tokens are the cost proxy", { x: 0.6, y: 6.55, w: 8.9, h: 0.28, fontSize: 11, color: X.muted });
}

function S14() {
  const cs = F.cross_summary;
  const s = addSlide("CONTENT", SEC.res, "Model size matters more for naming than for spotting",
    `Same prompts, different model. The small ${F.small_model} model gets detection F1 of ${cs.small_det}, but with recall ${cs.small_rec_min} or higher: it flags every post, exactly like the always-distorted baseline at ${D.always_f1}. On type classification it collapses to ${cs.small_wf1}, versus ${cs.big_wf1} for the 35B model. So model size matters more for naming the trap than for spotting one. Cloud models plug into the same code path, but none were run, because no API keys were set.`);
  // fig6 colours encode the MODEL (blue = gemma3:4b, orange = qwen3.6), not the method family: say so in the legend
  kicker(s, "RESULTS · MODELS"); nav(s, "Results");
  legend(s, [[FAM.icl.dot, "■", F.small_model], [FAM.reason.dot, "■", F.model.replace("-mlx", "")]]);
  figureCard(s, "fig6_provider_comparison", { x: 0.6, y: 1.65, w: 8.3, h: 5.1 }, { align: "left", alt: "Detection F1 and type weighted F1 for gemma3:4b and qwen3.6:35b on M0, M4, M7" });
  rr(s, 9.2, 1.65, 3.53, 1.75, { fill: "FFFFFF", line: X.border, name: "model-card" });
  T(s, [{ text: F.small_model, options: { bold: true, color: PLUM, breakLine: true } },
        { text: `Detection F1 ${cs.small_det}, but recall ${cs.small_rec_min}: it flags everything, like always-“distorted” (${D.always_f1})`, options: { color: INK } }],
    { x: 9.38, y: 1.75, w: 3.2, h: 1.55, fontSize: 14, valign: "middle" });
  statTile(s, 9.2, 3.6, 3.53, 1.6, `${cs.small_wf1}`, `type wF1, 4B model · vs ${cs.big_wf1} for the 35B model`, { numSize: 32 });
  rr(s, 9.2, 5.4, 3.53, 1.3, { fill: "EEEDEA", name: "note-card" });
  T(s, "Cloud models plug into the same code path; not run (no API keys)", { x: 9.38, y: 5.48, w: 3.2, h: 1.15, fontSize: 14, color: "55534E", valign: "middle" });
}

function S15() {
  const s = addSlide("DIVIDER_BONUS", SEC.bonus, "Reasoning + ICL, and reading the model's last layer",
    `Now the bonus work. The rubric gives the bonus point for combining reasoning with in-context learning on an interesting use case, and for using the last layer of an LLM for a downstream task such as prediction or classification. I did five things: few-shot chain of thought with kNN demos, which you already saw on slide ${sref(S7).slice(1)}; a last-layer probe with a layer-wise sweep; the course lecture's ClinicalBERT embedding recipe with the same probe; a tree of thought guided by the probe; and Diagnosis-of-Thought plus kNN for reframing. Each bonus slide carries the green star badge.`);
  T(s, "★ BONUS", { x: 0.9, y: 1.5, w: 4, h: 0.4, fontSize: 14, bold: true, color: X.onGreen, charSpacing: 3 });
  T(s, "Rubric: reasoning + in-context learning on a use case, and the last layer of an LLM for prediction or classification",
    { x: 0.9, y: 4.45, w: 5.8, h: 1.2, fontSize: 16, color: X.onGreen });
  const items = [["M4 few-shot CoT + kNN", "reasoning + ICL", sref(S7)], ["B2 probe + layer sweep", "last layer", sref(S16)],
                 ["B3 ClinicalBERT embedding", "last layer · course lecture recipe", sref(B3S)],
                 ["M8 probe-guided ToT", "last layer + reasoning", sref(S17)], ["R3 DoT + kNN reframing", "reasoning + ICL", sref(S19)]];
  items.forEach(([t, sub, sl], i) => {
    const y = 1.45 + i * 1.0;
    rr(s, 7.4, y, 5.33, 0.86, { fill: "FFFFFF", transparency: 90, name: "bonus-item" });
    circle(s, 7.6, y + 0.17, 0.52, FAM.bonus.dot, "num");
    T(s, "★", { x: 7.6, y: y + 0.13, w: 0.52, h: 0.52, fontSize: 24, bold: true, color: WHITE, align: "center", valign: "middle" }); // glyph sits low: nudge up
    T(s, t, { x: 8.3, y: y + 0.08, w: 3.6, h: 0.38, fontSize: 18, bold: true, color: WHITE });
    T(s, sub, { x: 8.3, y: y + 0.46, w: 3.6, h: 0.32, fontSize: 14, color: X.onGreen });
    T(s, sl, { x: 11.9, y: y + 0.23, w: 0.65, h: 0.4, fontSize: 16, bold: true, color: X.onGreen, align: "right" });
  });
}

function S16() {
  const b2 = M.last_layer_probe, m4 = M.few_shot_cot_knn, pr = F.probe;
  const s = addSlide("CONTENT", SEC.bonus, "A 1.5B model's last layer rivals a 35B prompt",
    `For the probe I run each post through ${F.probe_model}, frozen, mean-pool the final hidden layer over the real tokens, standardise, and fit a class-balanced logistic regression with C chosen by 5-fold cross-validation. This 1.5B model's last layer reaches type weighted F1 ${b2.wf1} and detection F1 ${b2.det_f1}, close to the best 35B prompt at ${m4.wf1} and ${m4.det_f1}. The layer sweep shows the type signal actually peaks mid-network, at layer ${pr.peak_layer} with ${pr.peak_wf1}, above the last layer ${pr.last_layer} at ${pr.last_wf1}.`);
  kicker(s, "★ LAST LAYER"); nav(s, "★ Bonus"); bonusBadge(s);
  const flow = ["Patient post", `${F.probe_model} (frozen)`, "Masked mean-pool of the final hidden layer", "Standardise",
                "Logistic regression (balanced, C by 5-fold CV)"];
  flow.forEach((t, i) => {
    const y = 1.7 + i * 0.56;
    rr(s, 0.6, y, 5.5, 0.42, { fill: i === 1 ? FAM.bonus.tint : "F2EDF8", r: 0.21, name: "flow-pill" });
    T(s, t, { x: 0.8, y, w: 5.1, h: 0.42, fontSize: 14, valign: "middle", bold: i === 1, color: i === 1 ? FAM.bonus.text : INK });
    if (i < 4) arrow(s, 3.35, y + 0.42, 3.35, y + 0.56, X.violetDark);
  });
  const ty = 4.65;
  [["Type weighted F1", b2.wf1, m4.wf1], ["Detection F1", b2.det_f1, m4.det_f1]].forEach(([lab, a, b], i) => {
    const x = 0.6 + i * 2.85;
    rr(s, x, ty, 2.65, 1.85, { fill: FAM.bonus.tint, name: "compare-tile" });
    T(s, lab, { x: x + 0.18, y: ty + 0.12, w: 2.3, h: 0.3, fontSize: 13, bold: true, color: X.muted });
    T(s, a, { x: x + 0.18, y: ty + 0.45, w: 2.3, h: 0.7, fontSize: 40, bold: true, color: FAM.bonus.text });
    T(s, `probe, 1.5B · vs ${b} for the best prompt, 35B`, { x: x + 0.18, y: ty + 1.2, w: 2.3, h: 0.65, fontSize: 13, color: X.muted });
  });
  const fc = figureCard(s, "fig7_layerwise_probe", { x: 6.5, y: 1.7, w: 6.23, h: 4.0 }, { align: "right", alt: "Probe F1 per hidden layer of Qwen2.5-1.5B" });
  rr(s, fc.x, fc.y + fc.h + 0.2, fc.w, 0.8, { fill: "F2EDF8", name: "callout-card" });
  T(s, `Type signal peaks at layer ${pr.peak_layer} (wF1 ${pr.peak_wf1}) vs the last layer ${pr.last_layer} (${pr.last_wf1})`,
    { x: fc.x + 0.2, y: fc.y + fc.h + 0.2, w: fc.w - 0.4, h: 0.8, fontSize: 15, bold: true, color: X.violetDark, valign: "middle" });
  T(s, `Builds on the course lecture 'BERT and ClinicalBERT' (slides 13, 17–19): hidden states → mean-pooled sentence vector → downstream task. The lecture's own recipe: ${sref(B3S)}.`,
    { x: 0.6, y: 6.68, w: 12.13, h: 0.22, fontSize: 10, color: X.muted });
}

function S17() {
  const m4 = M.few_shot_cot_knn, b2 = M.last_layer_probe, m8 = M.probe_guided_tot, pr = F.probe;
  const s = addSlide("CONTENT", SEC.bonus, "What the bonus work bought, and one honest miss",
    `Here is the scorecard for the bonus work. Few-shot CoT plus kNN is the best prompt on both tasks. The last-layer probe is near-best, with supervision on ${D.train.toLocaleString("en-US")} training items. The layer sweep shows that mid-depth layers carry the most type signal. And one honest miss: probe-guided ToT reached only ${m8.wf1} type F1 and ${m8.rec} detection recall, because its branches lose to No Distortion too often. The lesson: supervision on labelled data matters as much as model size.`);
  kicker(s, "★ BONUS SCORECARD"); nav(s, "★ Bonus"); bonusBadge(s);
  // each card: verdict, the key number(s) big, then what they mean. Fills the card and reads at a glance
  const train = D.train.toLocaleString("en-US");
  const cards = [[true, "M4 few-shot CoT + kNN", `${m4.det_f1} · ${m4.wf1}`, "Best prompt on both tasks: detection F1 · type wF1"],
                 [true, "B2 last-layer probe", `${b2.det_f1} · ${b2.wf1}`, `Near-best (detection F1 · type wF1) with supervision on ${train} labelled items`],
                 [true, "Layer sweep", `L${pr.peak_layer} ${pr.peak_wf1}  vs  L${pr.last_layer} ${pr.last_wf1}`, "Mid-depth layers carry the most type signal (type wF1, mid vs last layer)"],
                 [false, "M8 probe-guided ToT", `${m8.wf1} · recall ${m8.rec}`, "Type wF1 and detection recall: the probe's branches lose to “No Distortion”"]];
  const cw = 5.97, ch = 1.9;
  cards.forEach(([ok, t, big, b], i) => {
    const x = 0.6 + (i % 2) * (cw + 0.19), y = 1.7 + Math.floor(i / 2) * (ch + 0.2);
    rr(s, x, y, cw, ch, { fill: "FFFFFF", line: X.border, shadow: true, name: "score-card" });
    iconCircle(s, x + 0.22, y + 0.22, 0.5, ok ? "check" : "x", ok ? FAM.bonus.dot : X.red);
    T(s, t, { x: x + 0.9, y: y + 0.24, w: cw - 2.4, h: 0.45, fontSize: 18, bold: true, color: PLUM, valign: "middle" });
    chip(s, x + cw - 1.38, y + 0.29, ok ? "bonus" : "red", ok ? "worked" : "missed", { w: 1.18 });
    T(s, big, { x: x + 0.9, y: y + 0.76, w: cw - 1.15, h: 0.48, fontSize: 26, bold: true, color: ok ? FAM.bonus.text : FAM.red.text });
    T(s, b, { x: x + 0.9, y: y + 1.27, w: cw - 1.15, h: 0.55, fontSize: 14, color: X.muted });
  });
  rr(s, 0.6, 6.0, 12.13, 0.65, { fill: X.plum, r: 0.12, name: "lesson" });
  T(s, "Lesson: supervision on labelled data matters as much as model size", { x: 0.85, y: 6.0, w: 11.6, h: 0.65, fontSize: 17, bold: true, color: WHITE, valign: "middle" });
}

function S18() {
  const p = F.reframe.pipeline479;
  const s = addSlide("CONTENT", SEC.ref, "One post through the co-pilot, end to end",
    `Here is one post through the whole co-pilot: eval item 479, gold label ${p.gold}. The safety gate finds risk "${p.risk}", so the post can go on to reframing. The detector, few-shot CoT plus kNN, says it is distorted. The classifier names ${p.type} and quotes the evidence: "${p.evidence}". Finally the model writes a first-person reframe, with expert reframes of similar thoughts as examples. Notice that it names the trap and stays realistic rather than just positive.`);
  kicker(s, "PIPELINE"); nav(s, "Reframe & safety");
  bubble(s, "patient", 0.6, 1.95, 8.6, 1.3, `“${p.post}”`, { label: "PATIENT · EVAL ITEM 479", size: 15 });
  chip(s, 9.6, 2.0, "violet", `gold: ${p.gold}`);
  T(s, "Detection and classification:\nM4 ★ few-shot CoT + kNN", { x: 9.6, y: 2.5, w: 3.13, h: 0.6, fontSize: 14, color: X.muted });
  const steps = [["shield", "Safety gate", `risk = ${p.risk} → reframe`], ["search", "Detect", `distorted = ${p.distorted.toLowerCase()}`],
                 ["tag", `Classify: ${p.type}`, `“${p.evidence}”`], ["message", "Reframe", "first person, names the trap"]];
  const w = 2.81, g = 0.29;
  steps.forEach(([ic, t, b], i) => {
    const x = 0.6 + i * (w + g), y = 3.6;
    rr(s, x, y, w, 1.5, { fill: "F2EDF8", name: "step-card" });
    iconCircle(s, x + 0.15, y + 0.15, 0.42, ic, i === 0 ? PLUM : VIOLET);
    T(s, t, { x: x + 0.65, y: y + 0.15, w: w - 0.75, h: 0.42, fontSize: 14, bold: true, color: PLUM, valign: "middle" });
    T(s, b, { x: x + 0.15, y: y + 0.66, w: w - 0.3, h: 0.8, fontSize: 14, italic: i === 2 });
    if (i < 3) arrow(s, x + w + 0.02, y + 0.75, x + w + g - 0.02, y + 0.75);
  });
  bubble(s, "model", 0.6, 5.48, 12.13, 1.12, p.reframe, { label: "MODEL · REFRAME (DETECTED TRAP + KNN EXPERT DEMOS)", size: 14 });
}

function S19() {
  const jg = F.judges, fl = F.flesch;
  const s = addSlide("CONTENT", SEC.ref, "LLM judges prefer LLM reframes, even over experts",
    `For reframing I tested four strategies on ${F.reframe_n} items from Sharma et al. 2023: zero-shot, few-shot with the nearest expert reframes, DoT-guided, and the bonus DoT plus kNN. Two LLM judges scored the attributes from the paper blind, with the human expert reframe mixed in as a calibration system. Both judges rate LLM reframes above the experts: ${jg[F.small_model].best} versus ${jg[F.small_model].expert} with gemma, and ${jg[F.model].best} versus ${jg[F.model].expert} with qwen. LLM reframes are also much harder to read: Flesch ${fl.llm_min} to ${fl.llm_max} versus ${fl.expert} for experts. So I read the judge scores as relative, with likely verbosity or self-preference bias.`);
  kicker(s, "REFRAMING"); nav(s, "Reframe & safety"); bonusBadge(s);
  let x = 0.6;
  [["icl", "R0 zero-shot"], ["reason", "R1 few-shot kNN"], ["bonus", "R2 DoT-guided"], ["gold", "R3 DoT + kNN ★"], ["base", "Expert (human)"]].forEach(([f, t]) => {
    x += chip(s, x, 1.68, f, t) + 0.15;
  });
  T(s, "chip colours match the figure", { x: x + 0.05, y: 1.68, w: 12.73 - x - 0.05, h: 0.34, fontSize: 11, color: X.muted, valign: "middle" });
  // fig9 is height-limited: give it the full content height and let the tiles take the rest (no dead gap in between)
  const fc = figureCard(s, "fig9_reframe_attributes", { x: 0.6, y: 2.2, w: 7.0, h: 4.65 }, { align: "left", alt: "Reframe attribute scores by strategy for two LLM judges" });
  const tx = fc.x + fc.w + 0.3, tw = 12.73 - tx;
  const tiles = [[`${F.small_model} judge`, `experts ${jg[F.small_model].expert} vs best LLM ${jg[F.small_model].best}`],
                 [`${F.model.replace("-mlx", "")} judge`, `experts ${jg[F.model].expert} vs best LLM ${jg[F.model].best}`],
                 ["Readability (Flesch, higher = easier)", `experts ${fl.expert} vs LLM ${fl.llm_min}–${fl.llm_max}`]];
  tiles.forEach(([h, b], i) => {
    const y = 2.2 + i * 1.07;
    rr(s, tx, y, tw, 0.95, { fill: "F2EDF8", name: "judge-tile" });
    T(s, h, { x: tx + 0.17, y: y + 0.1, w: tw - 0.3, h: 0.3, fontSize: 13, bold: true, color: X.muted });
    T(s, b, { x: tx + 0.17, y: y + 0.42, w: tw - 0.3, h: 0.42, fontSize: 18, bold: true, color: PLUM });
  });
  rr(s, tx, 5.45, tw, 0.85, { fill: X.plum, name: "verdict" });
  T(s, "Possible verbosity or self-preference bias: read the scores as relative", { x: tx + 0.17, y: 5.45, w: tw - 0.3, h: 0.85, fontSize: 14, bold: true, color: WHITE, valign: "middle" });
  T(s, `Attributes from Sharma et al. 2023 · CC BY-NC-ND 4.0\n${F.reframe_n} items · blind LLM judges · mean score 1–5`, { x: tx, y: 6.4, w: tw, h: 0.45, fontSize: 10, color: X.muted });
}

function S20() {
  const sf = F.safety;
  const s = addSlide("CONTENT", SEC.ref, "A safety gate sends crisis language to humans first",
    `Before any reframing, a safety gate checks each message for crisis language, with a keyword screen plus an LLM check at temperature 0. These five synthetic messages show the behaviour: the two benign ones go on to reframing, while the ambiguous, harm-to-others and imminent-risk messages are escalated. On the ${sf.n} real eval posts, ${sf.pct} would be routed to a human: ${sf.escalated} posts, from ${sf.regex} regex hits and ${sf.llm} LLM flags. Escalated users see this fixed message pointing to a professional, the 988 lifeline or local emergency services.`);
  kicker(s, "SAFETY"); nav(s, "Reframe & safety");
  T(s, "5 SYNTHETIC TEST MESSAGES", { x: 0.6, y: 1.68, w: 5, h: 0.25, fontSize: 10, bold: true, color: VIOLET, charSpacing: 1 });
  const riskFam = { none: "base", possible: "gold", imminent: "red" };
  // narrower bubbles + pill columns free 0.6 in for the escalation card, so its text can be 14 pt like the rest
  const bw = 5.0, rx = 5.82, ax = 7.27, pw = 1.25;
  sf.demo.forEach((d, i) => {
    const y = 2.05 + i * 0.92;
    bubble(s, "patient", 0.6, y, bw, 0.66, d.text, { size: 14 });
    chip(s, rx, y + 0.16, riskFam[d.risk], d.risk, { w: pw });
    chip(s, ax, y + 0.16, d.action === "escalate" ? "red" : "violet", d.action, { w: pw, noDot: true });
  });
  T(s, "RISK", { x: rx, y: 1.68, w: pw, h: 0.25, fontSize: 10, bold: true, color: X.muted, align: "center", charSpacing: 1 });
  T(s, "ACTION", { x: ax, y: 1.68, w: pw, h: 0.25, fontSize: 10, bold: true, color: X.muted, align: "center", charSpacing: 1 });
  const cx = 8.9, cw = 12.73 - cx;
  T(s, sf.pct, { x: cx, y: 1.6, w: cw, h: 0.95, fontSize: 60, bold: true, color: PLUM });
  T(s, `of the ${sf.n} eval posts would go to a human (${sf.escalated}/${sf.n}; regex ${sf.regex}, LLM ${sf.llm})`, { x: cx, y: 2.55, w: cw, h: 0.55, fontSize: 14, color: X.muted });
  rr(s, cx, 3.3, cw, 3.48, { fill: "F2EDF8", name: "escalation-card" });
  iconCircle(s, cx + 0.18, 3.45, 0.42, "shield", PLUM);
  T(s, "Fixed escalation text", { x: cx + 0.72, y: 3.45, w: cw - 0.9, h: 0.42, fontSize: 14, bold: true, color: PLUM, valign: "middle" });
  T(s, `“${sf.message}”`, { x: cx + 0.18, y: 3.98, w: cw - 0.36, h: 2.72, fontSize: 14, italic: true, color: INK });
}

function S21() {
  const m4 = M.few_shot_cot_knn, jg = F.judges;
  const s = addSlide("CLOSING_DARK", SEC.conc, "What we learned",
    `Five takeaways. One: combining reasoning and in-context learning gave the best prompt, ${m4.det_f1} detection F1 and ${m4.wf1} type F1. Two: F1 hides over-detection, since always answering distorted scores ${D.always_f1} and Diagnosis-of-Thought's recall is ${M.dot.rec}. Three: tree of thought and self-consistency cost ${M.tree_of_thought.mult} and ${M.self_consistency.mult} the tokens for little gain. Four: a last-layer probe on a 1.5B model nearly matches the best 35B prompt. Five: LLM judges over-rate LLM reframes, so human evaluation is still needed.`);
  T(s, "TAKEAWAYS", { x: 0.9, y: 0.45, w: 5, h: 0.35, fontSize: 13, bold: true, color: X.lavOnPlum, charSpacing: 2 });
  const rows = [["Reasoning + ICL ★ is the best prompt", `F1 ${m4.det_f1} · wF1 ${m4.wf1}`],
                ["F1 hides over-detection", `always-yes ${D.always_f1} · DoT recall ${M.dot.rec}`],
                ["ToT and self-consistency cost 7–10× the tokens for little gain", `${M.tree_of_thought.mult} / ${M.self_consistency.mult}`],
                ["A last-layer probe ★ on 1.5B ≈ the best 35B prompt", `wF1 ${M.last_layer_probe.wf1} vs ${m4.wf1}`],
                ["LLM judges over-rate LLM reframes", `experts ${jg[F.model].expert} vs LLM ${jg[F.model].best}`]];
  rows.forEach(([t, n], i) => {
    const y = 1.95 + i * 0.95;
    circle(s, 0.9, y, 0.56, X.lavOnPlum, "num");
    T(s, String(i + 1), { x: 0.9, y, w: 0.56, h: 0.56, fontSize: 18, bold: true, color: PLUM, align: "center", valign: "middle" });
    T(s, t, { x: 1.75, y: y - 0.07, w: 6.6, h: 0.7, fontSize: 20, bold: true, color: WHITE, valign: "middle" });
    T(s, n, { x: 8.45, y: y - 0.07, w: 4.28, h: 0.7, fontSize: 18, color: X.lavOnPlum, valign: "middle", align: "right" });
  });
}

function S22() {
  const s = addSlide("CONTENT", SEC.conc, "Limits of this study and how to improve it",
    `Limits first. The labels are noisy, with ${F.refs.human_type_agree.v} human agreement on type, and the mirror keeps only one label per post. ${D.eval_n} posts give confidence intervals of about ±0.06. The data has been public since 2021, so contamination is possible. The judges are not validated by clinicians, I only ran local models, and this is not a clinical tool. To improve: re-annotate with an LLM panel, which reached κ ${F.refs.lrec_kappa.v} in recent work; evaluate multi-label; fine-tune Qwen with LoRA; use the best probe layer inside M8; try domain and cloud models; and add human expert ratings and multi-turn context.`);
  kicker(s, "NEXT STEPS"); nav(s, "Conclusion");
  const lim = [`Label noise: humans agree on the type only ${F.refs.human_type_agree.v} of the time`, "Single label: the mirror keeps only the dominant distortion",
               `Small sample: n = ${D.eval_n}, 95% CIs ≈ ±0.06`, "Possible contamination: the data is public since 2021",
               "LLM-as-judge, not validated by clinicians", "Local models only: no cloud runs", "Not a clinical or diagnostic tool"];
  const imp = [`LLM re-annotation: κ = ${F.refs.lrec_kappa.v} (Sharma, Agarwal & Sirts 2026)`, "Multi-label evaluation with the Kaggle secondary labels",
               `LoRA fine-tuning of Qwen on the ${D.train.toLocaleString("en-US")} training items`, "Use the best probe layer inside M8, and calibrate it",
               "Domain models (MedGemma, MentaLLaMA), cloud LLMs", "Human expert rating of reframes", "Multi-turn (conversation-level) context"];
  [[lim, "Limitations", "red", "alert"], [imp, "Improvements", "bonus", "check"]].forEach(([items, head, fam, ic], c) => {
    const x = 0.6 + c * 6.18;
    iconCircle(s, x, 1.68, 0.4, ic, FAM[fam].dot);
    T(s, head, { x: x + 0.52, y: 1.68, w: 4, h: 0.4, fontSize: 18, bold: true, color: PLUM, valign: "middle" });
    items.forEach((t, i) => {
      const y = 2.25 + i * 0.64;
      rr(s, x, y, 5.95, 0.54, { fill: "F2EDF8", name: "item-card" });
      T(s, t, { x: x + 0.2, y, w: 5.6, h: 0.54, fontSize: 14, valign: "middle" });
    });
  });
}

function S23() {
  const m4 = M.few_shot_cot_knn, sf = F.safety, fl = F.flesch;
  const s = addSlide("CONTENT", SEC.conc, "For clinicians: it can flag and draft, not diagnose",
    `What could this mean for a clinician? I see four uses, one per pipeline step, each with a human in the loop. Triage: the safety gate routes crisis language to a person first; it flagged ${sf.pct} of posts, so review time has to be planned. Homework feedback: it catches most thinking traps, with detection F1 ${m4.det_f1} and recall ${m4.rec}, so it can prompt a patient to check a thought rather than label it. Session preparation: it highlights the distorted sentence, but the right type is in its top two only ${m4.top2} of the time, so the clinician confirms. Reframes are drafts to simplify. Nothing here replaces clinical judgement.`);
  kicker(s, "FOR CLINICIANS"); nav(s, "Conclusion");
  // one card per pipeline step (same icons and order as S2): what it does, how to use it, and the evidence for it
  const cards = [
    ["shield", PLUM, "Message triage", "a human decides",
     "Routes messages with crisis language to a person first and shows a fixed referral text",
     sf.pct, `of posts sent to a human (${sf.escalated}/${sf.n}): plan review time`],
    ["search", VIOLET, "Homework feedback", "flag, don't label",
     "Flags possible thinking traps in thought records and prompts the patient to check them",
     m4.det_f1, `detection F1, recall ${m4.rec}: it catches most traps`],
    ["tag", VIOLET, "Session preparation", "candidates only",
     "Highlights the distorted sentence, quotes the evidence and suggests candidate trap types",
     m4.top2, "top-2 accuracy for the type: the clinician confirms it"],
    ["message", VIOLET, "Reframe drafts", "draft only",
     "Drafts balanced alternative thoughts that the clinician or patient edits before use",
     `${fl.llm_min}–${fl.llm_max}`, `Flesch readability vs ${fl.expert} for experts: simplify before sharing`],
  ];
  const cw = 5.97, ch = 2.0;
  cards.forEach(([ic, fill, t, use, body, num, lab], i) => {
    const x = 0.6 + (i % 2) * (cw + 0.19), y = 1.7 + Math.floor(i / 2) * (ch + 0.16);
    rr(s, x, y, cw, ch, { fill: "FFFFFF", line: X.border, shadow: true, name: "use-card" });
    iconCircle(s, x + 0.22, y + 0.22, 0.5, ic, fill);
    T(s, t, { x: x + 0.9, y: y + 0.24, w: cw - 3.1, h: 0.45, fontSize: 18, bold: true, color: PLUM, valign: "middle" });
    chip(s, x + cw - 2.15, y + 0.29, "violet", use, { w: 1.97 }); // same width on all four cards; fits "a human decides"
    T(s, body, { x: x + 0.9, y: y + 0.78, w: cw - 1.15, h: 0.52, fontSize: 15 });
    T(s, num, { x: x + 0.9, y: y + 1.36, w: 1.15, h: 0.52, fontSize: 24, bold: true, color: PLUM, valign: "middle" });
    T(s, lab, { x: x + 2.1, y: y + 1.36, w: cw - 2.3, h: 0.52, fontSize: 14, color: X.muted, valign: "middle" });
  });
  rr(s, 0.6, 6.0, 12.13, 0.52, { fill: X.plum, r: 0.12, name: "lesson" });
  T(s, "Human in the loop: the co-pilot flags and drafts; the clinician decides",
    { x: 0.85, y: 6.0, w: 11.6, h: 0.52, fontSize: 17, bold: true, color: WHITE, valign: "middle" });
  T(s, "Runs on a local open model, so patient text need not leave the clinic ($0 API cost) · course tutorial on public posts, not validated with clinicians or patients",
    { x: 0.6, y: 6.6, w: 12.1, h: 0.25, fontSize: 10, color: X.muted });
}

// ----------------------------------------------------------------------------- appendix
function A1() {
  const a = F.a1;
  const s = addSlide("APPENDIX", SEC.app, `Mind Reading soaks up errors; ${a.zero_recall.length} traps are never hit`,
    `Error analysis for the best method, few-shot CoT plus kNN. In the confusion matrix, Mind Reading acts as a catch-all: it is predicted ${a.mr_pred} times, but only ${a.mr_hit} of those are correct. ${a.zero_recall.length} types are never recovered: ${a.zero_recall.join(", ")}. No Distortion is the most reliable class, with ${a.nd_hit} of ${a.nd_n} correct. The per-class chart shows the same pattern for zero-shot and the probe. A caveat on all results: the dataset has been public since 2021, so pre-training contamination cannot be ruled out.`);
  nav(s, "");
  figureCard(s, "fig3_confusion_best", { x: 0.6, y: 1.65, w: 5.2, h: 5.15 }, { align: "left", alt: "Confusion matrix for M4 few-shot CoT + kNN" });
  const fc = figureCard(s, "fig4_per_class_f1", { x: 6.1, y: 1.65, w: 6.63, h: 3.9 }, { align: "right", alt: "Per-class F1 for M4, M0 and B2" });
  rr(s, fc.x, fc.y + fc.h + 0.2, fc.w, 1.25, { fill: "F2EDF8", name: "notes-card" });
  const bul = { indent: 16 }; // default hanging indent is ~0.5 in: far too wide for a 14 pt list
  T(s, [{ text: `Mind Reading is predicted ${a.mr_pred}× and wrong ${a.mr_wrong}×`, options: { bullet: bul, breakLine: true } },
        { text: `Never hit (M4 ★): ${a.zero_recall.join(", ")}`, options: { bullet: bul, breakLine: true } },
        { text: "Data public since 2021: contamination possible", options: { bullet: bul } }],
    { x: fc.x + 0.2, y: fc.y + fc.h + 0.28, w: fc.w - 0.4, h: 1.1, fontSize: 14, paraSpaceAfter: 3 });
}

function A2() {
  const s1 = M.dot_s1, s12 = M.dot_s1s2, full = M.dot, ref = F.refs.dot_chatgpt_ablation;
  const s = addSlide("APPENDIX", SEC.app, "Adding DoT stages did not help on our data",
    `This is the ablation of Diagnosis-of-Thought on a nested ${s1.n}-item subset. In the paper, with ChatGPT, each added stage helps: detection F1 goes ${ref.rows.map((r) => r[1]).join(", ")} and type F1 from ${ref.rows[0][2]} to ${ref.rows[2][2]}. On our data with ${F.model} the stages do not help: detection stays around 0.83, and type F1 is ${s1.wf1} after stage one, ${s12.wf1} after stage two, and ${full.wf1} for the full chat on ${full.n} items. Here the extra calls buy little.`);
  nav(s, "");
  const labels = [`S1 only (n = ${s1.n})`, `S1 + S2 (n = ${s12.n})`, `Full DoT (n = ${full.n})`];
  s.addChart(pres.ChartType.bar, [
    { name: "Detection F1", labels, values: [s1, s12, full].map((d) => parseFloat(d.det_f1)) },
    { name: "Type weighted F1", labels, values: [s1, s12, full].map((d) => parseFloat(d.wf1)) },
  ], { x: 0.6, y: 1.65, w: 7.8, h: 5.0, barDir: "col", barGrouping: "clustered", barGapWidthPct: 70,
       chartColors: ["EB6834", "6B4FA0"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000",
       dataLabelFontSize: 12, dataLabelColor: "1F1A26", dataLabelFontFace: "+mn-lt",
       valAxisMinVal: 0, valAxisMaxVal: 1, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0.0",
       valGridLine: { color: "E1E0D9", size: 0.75 }, catGridLine: { style: "none" },
       catAxisLabelColor: "52514E", valAxisLabelColor: "52514E", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
       catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
       showLegend: true, legendPos: "t", legendFontSize: 12, legendFontFace: "+mn-lt", legendColor: "1F1A26",
       showTitle: true, title: `DoT ablation · ${F.model}`, titleFontSize: 14, titleColor: "1F1A26", titleFontFace: "+mn-lt",
       objectName: nm("ablation-chart"), altText: "Clustered bars: detection F1 and type weighted F1 for DoT S1, S1+S2 and full" });
  rr(s, 8.75, 1.65, 3.98, 3.1, { fill: "FFFFFF", line: X.border, name: "paper-card" });
  T(s, "Paper, ChatGPT (Table 3)", { x: 8.95, y: 1.8, w: 3.6, h: 0.32, fontSize: 14, bold: true, color: PLUM });
  ref.rows.forEach(([st, f1, wf], i) => {
    const y = 2.25 + i * 0.5;
    T(s, st, { x: 8.95, y, w: 1.5, h: 0.4, fontSize: 14 });
    T(s, `${f1.toFixed(2)} / ${wf.toFixed(2)}`, { x: 10.4, y, w: 2.15, h: 0.4, fontSize: 14, bold: true, align: "right" });
  });
  T(s, "detection F1 / type wF1 (×100), mean of 5 runs", { x: 8.95, y: 3.85, w: 3.6, h: 0.7, fontSize: 12, color: X.muted });
  rr(s, 8.75, 4.95, 3.98, 1.7, { fill: FAM.reason.tint, name: "contrast-card" });
  T(s, "In the paper every stage helps; on our data detection stays flat and type F1 does not rise", { x: 8.95, y: 5.05, w: 3.6, h: 1.5, fontSize: 14, color: FAM.reason.text, valign: "middle" });
}

const NUMW = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
              "thirteen", "fourteen", "fifteen", "sixteen"];
function A3() {
  const all19 = Object.values(P.item19_preds), nHit = all19.filter((v) => v.types.includes(P.gold19)).length;
  const s = addSlide("APPENDIX", SEC.app, `Same post, ${NUMW[all19.length]} answers, ${nHit ? (nHit === 1 ? "one names" : NUMW[nHit] + " name") : "none name"} ${P.gold19}`,
    `This table runs item 19, gold label ${P.gold19}, through all ${NUMW[all19.length]} prompting variants. Every single-call, self-consistency and tree-of-thought variant says it is not distorted. All three Diagnosis-of-Thought variants say it is distorted, but name ${P.item19_preds.dot.types.join(" and ")}. No method names ${P.gold19}. The post describes panic attacks and feeling disconnected, which reads like a report of symptoms, so this shows how ambiguous these posts are and why type F1 stays low for every method.`);
  nav(s, "");
  const hdr = ["Code", "Method", "Calls", "Distorted?", "Types predicted"].map((t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: X.plum }, fontSize: 13, valign: "middle" } }));
  const rows = [hdr];
  Object.entries(P.item19_preds).forEach(([k, v], r) => {
    const fill = { color: r % 2 ? X.zebra : "FFFFFF" };
    const o = (e = {}) => Object.assign({ fontSize: 14, color: "1F1A26", fill, valign: "middle" }, e);
    rows.push([{ text: v.code, options: o({ bold: true, color: FAM[M[k].family].text }) },
               { text: v.title.replace(/^M\w+ /, ""), options: o() }, { text: String(v.calls), options: o({ align: "center" }) },
               { text: v.distorted ? "yes" : "no", options: o({ align: "center", bold: v.distorted }) },
               { text: v.types.length ? v.types.join(", ") : "–", options: o() }]);
  });
  s.addTable(rows, { x: 0.6, y: 1.65, w: 8.95, colW: [0.7, 2.55, 0.7, 1.2, 3.8], rowH: [0.42, ...Object.keys(P.item19_preds).map(() => 0.34)],
                     border: { type: "solid", pt: 0.75, color: X.border }, fontFace: "Arial", margin: [0.03, 0.08, 0.03, 0.08], objectName: nm("item19-table") });
  // bubble sized to its text (was 3.5 in tall with the tail landing on the chip); chip and a one-line summary below
  bubble(s, "patient", 9.85, 1.95, 2.88, 2.45, `“${P.item19}”`, { label: "PATIENT · ITEM 19", size: 14 });
  chip(s, 9.85, 4.75, "violet", `gold: ${P.gold19}`);
  const preds = Object.values(P.item19_preds), nNo = preds.filter((v) => !v.distorted).length;
  T(s, `${nNo} of ${preds.length} answer “not distorted”; the ${preds.length - nNo} DoT variants pick other types`,
    { x: 9.85, y: 5.3, w: 2.88, h: 0.8, fontSize: 14, color: X.muted });
}

function reframeSlide(title, notes, keys) {
  const it = F.reframe.item152;
  const s = addSlide("APPENDIX", SEC.app, title, notes);
  nav(s, "");
  bubble(s, "patient", 0.6, 1.95, 7.5, 1.0, `Situation: ${it.situation}  Thought: “${it.thought}”`, { label: "PATIENT · SHARMA ET AL. 2023 · ITEM 152", size: 14 });
  bubble(s, "expert", 8.4, 1.95, 4.33, 1.0, it.expert, { label: "EXPERT (HUMAN)", size: 14 });
  keys.forEach(([k, lab], i) => {
    const x = 0.6 + i * 6.19;
    bubble(s, "model", x, 3.45, 5.94, 2.62, it[k], { label: lab, size: 14 });
  });
  T(s, "Quoted verbatim · Sharma et al. 2023, CC BY-NC-ND 4.0 · model: " + F.model, { x: 0.6, y: 6.6, w: 12.1, h: 0.25, fontSize: 10, color: X.muted });
}
function A4() {
  reframeSlide("LLM reframes run far longer than the expert's",
    `A reframing showcase from Sharma et al. 2023, item 152, quoted verbatim. The patient planned a bachelor party and thinks: why can't they cooperate on this? The expert reframe at the top right is short and plain. The zero-shot and few-shot kNN reframes are longer, empathic and action-oriented, and both suggest asking the guests for specific input. Notice how much longer the LLM reframes are than the expert's, which matches the readability gap on the reframing slide: Flesch ${F.flesch.llm_min} to ${F.flesch.llm_max} for LLM reframes against ${F.flesch.expert} for experts.`,
    [["R0", "MODEL · R0 ZERO-SHOT"], ["R1", "MODEL · R1 FEW-SHOT KNN"]]);
}
function A5() {
  reframeSlide("DoT reframes name the trap before reframing it",
    `The same item with the two Diagnosis-of-Thought strategies, which first analyse the thinking traps in the thought and then reframe it. R2 names the expectation that everyone should align with the plan and turns the feedback into honest input. R3, the bonus DoT plus kNN version, also sees expert reframes of similar thoughts, and it comes out shorter and closer to the expert's plain style, though still much longer. All texts are quoted verbatim, as the CC BY-NC-ND licence requires, and none of them are edited.`,
    [["R2", "MODEL · R2 DOT-GUIDED"], ["R3", "MODEL · R3 DOT + KNN ★"]]);
}

function A6() {
  const tt = P.tot, dt = P.dot;
  const s = addSlide("APPENDIX", SEC.app, "Tree-of-thought and DoT prompt excerpts",
    `Prompt excerpts for the two multi-step reasoning methods. On the left are the tree-of-thought propose and evaluate prompts: the first asks for up to three different candidates with verbatim evidence as JSON, the second argues for and against each candidate and returns a score from 1 to 10. On the right are the three Diagnosis-of-Thought stage questions, as reconstructed from the paper's appendix. The full rendered prompts, with the model outputs for item 19, are in the results/prompts folder of the project.`);
  nav(s, "");
  T(s, "M6 TREE-OF-THOUGHT", { x: 0.6, y: 1.65, w: 5.9, h: 0.25, fontSize: 10, bold: true, color: VIOLET, charSpacing: 1 });
  promptCard(s, 0.6, 1.95, 5.95, [{ tag: "step 1 · propose (T = 0.7)" }, { text: tt.propose }, { tag: "step 2 · evaluate, per branch (T = 0)" }, { text: tt.evaluate + " " + tt.evaluate_out }], { maxLines: 18 });
  T(s, "M7 DIAGNOSIS-OF-THOUGHT", { x: 6.78, y: 1.65, w: 5.9, h: 0.25, fontSize: 10, bold: true, color: VIOLET, charSpacing: 1 });
  promptCard(s, 6.78, 1.95, 5.95, [{ tag: "S1 · subjectivity" }, { text: "1. " + dt.q_full[0] }, { tag: "S2 · contrastive reasoning" }, { text: "2. " + dt.q_full[1] }, { tag: "S3 · schema" }, { text: "3. " + dt.q_full[2] }], { maxLines: 18 });
  T(s, "Full text: results/prompts/tree_of_thought.md and dot.md", { x: 0.6, y: 6.6, w: 12.1, h: 0.25, fontSize: 10, color: X.muted });
}

function A7() {
  const c = F.config;
  const s = addSlide("APPENDIX", SEC.app, "Reproducibility: models, settings and commands",
    `For reproducibility: the primary model is ${F.model}, in Ollama's MLX build with thinking disabled. ${F.small_model} is the comparison model and first judge, ${F.probe_model} is the probe model, and MiniLM does kNN retrieval and the S-BERT baseline. The settings are seed ${c.seed}, ${c.eval_n} eval posts, ${c.k} demos, ${c.sc_n} self-consistency samples and a ToT threshold of ${c.tot_thr}. Every LLM call is cached in SQLite, so re-running the notebook is free and deterministic. The commands at the bottom rebuild everything.`);
  nav(s, "");
  const hdr = ["Role", "Model", "How it runs"].map((t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: X.plum }, fontSize: 14, valign: "middle" } }));
  const o = { fontSize: 14, color: "1F1A26", valign: "middle" }; // same cell alignment as the S10 and A3 tables
  s.addTable([hdr,
    [{ text: "Primary LLM (M0–M8, reframing, safety)", options: o }, { text: "qwen3.6:35b-mlx · Qwen3.6-35B-A3B MoE, 4-bit", options: o }, { text: "Ollama MLX engine, local, thinking off", options: o }],
    [{ text: "Cross-model comparison, 1st judge", options: o }, { text: F.small_model, options: o }, { text: "Ollama, local", options: o }],
    [{ text: "Last-layer probe ★", options: o }, { text: "Qwen/" + F.probe_model, options: o }, { text: "transformers on the Mac GPU (mps)", options: o }],
    [{ text: "kNN retrieval, S-BERT baseline", options: o }, { text: "sentence-transformers/" + F.embed_model, options: o }, { text: "sentence-transformers", options: o }]],
    { x: 0.6, y: 1.65, w: 12.13, colW: [4.0, 4.6, 3.53], rowH: 0.38, border: { type: "solid", pt: 0.75, color: X.border }, fontFace: "Arial",
      margin: [0.03, 0.1, 0.03, 0.1], objectName: nm("models-table") });
  let x = 0.6;
  [`seed ${c.seed}`, `EVAL_N ${c.eval_n}`, `K = ${c.k} demos`, `SC_N ${c.sc_n}`, `ToT threshold ${c.tot_thr}`, "SQLite LLM cache"].forEach((t) => {
    x += chip(s, x, 3.75, "violet", t) + 0.15;
  });
  promptCard(s, 0.6, 4.3, 12.13, [{ tag: "shell" },
    { text: "python scripts/run_experiments.py --task baselines" },
    { text: "python scripts/run_experiments.py --provider ollama --methods primary" },
    { text: "python scripts/run_experiments.py --provider ollama --methods ablation --n 100" },
    { text: "python scripts/run_experiments.py --task reframe --provider ollama" },
    { text: "python scripts/build_notebook.py   # then nbconvert --execute the notebook" },
    { text: "pytest -q && python scripts/check_results.py" }]);
}

function A8() {
  const s = addSlide("APPENDIX", SEC.app, "References",
    `These are the references for the datasets, methods and models used in this tutorial. The two datasets are Shreevastava and Foltz 2021 for distortion detection and Sharma et al. 2023 for reframing. The prompting methods follow Liu et al. for kNN demos, Kojima et al. for zero-shot chain of thought, Wang et al. for self-consistency, Yao et al. for tree of thoughts, and Chen, Lu and Wang for Diagnosis-of-Thought. The discussion of label noise uses Sharma, Agarwal and Sirts 2026. The ClinicalBERT embedding recipe comes from the course lecture BERT and ClinicalBERT, with the model from Alsentzer et al. 2019. Model cards are listed for the four models.`);
  nav(s, "");
  // each reference carries a chip: where it is used in the deck, in the family colour of what it supports
  const refs = [
    ["violet", `${sref(S4)} · data`, "Shreevastava & Foltz 2021. Detecting Cognitive Distortions from Patient-Therapist Interactions. CLPsych.", 1],
    ["icl", `${sref(TFEW)} · kNN`, "Liu et al. 2022. What Makes Good In-Context Examples for GPT-3? DeeLIO.", 1],
    ["reason", `${sref(TCOT)} · CoT`, "Kojima et al. 2022. Large Language Models are Zero-Shot Reasoners. NeurIPS.", 1],
    ["reason", `${sref(S5)} · SC`, "Wang et al. 2023. Self-Consistency Improves Chain of Thought Reasoning in Language Models. ICLR.", 1],
    ["reason", `${sref(TOTA)} · ToT`, "Yao et al. 2023. Tree of Thoughts: Deliberate Problem Solving with Large Language Models. NeurIPS.", 1],
    ["reason", `${sref(S9)} · DoT`, "Chen, Lu & Wang 2023. Empowering Psychotherapy with LLMs: Cognitive Distortion Detection through Diagnosis of Thought Prompting. EMNLP Findings.", 2],
    ["bonus", `${sref(B3S)} · lecture`, "Course lecture 'BERT and ClinicalBERT', slides 13, 17–19 (ClinicalBERT tutorial adapted from McCormick & Ryan); Alsentzer et al. 2019. Publicly Available Clinical BERT Embeddings. ClinicalNLP.", 2],
    ["violet", `${sref(S19)} · reframing`, "Sharma et al. 2023. Cognitive Reframing of Negative Thoughts through Human-Language Model Interaction. ACL.", 1],
    ["base", `${sref(S22)} · labels`, "Sharma, Agarwal & Sirts 2026. LREC (arXiv 2511.01482): GPT-4 re-annotation of cognitive distortions, Fleiss κ = 0.78.", 2],
    ["base", `S${BUILD.indexOf(A7) + 1} · models`, "Model cards: Qwen2.5-1.5B-Instruct · Qwen3.6-35B-A3B · Gemma 3 (gemma3:4b) · all-MiniLM-L6-v2.", 1],
  ];
  let y = 1.7;
  refs.forEach(([fam, where, ref, lines]) => {
    chip(s, 0.6, y, fam, where, { w: 1.85 });
    T(s, ref, { x: 2.65, y: y + 0.05, w: 10.08, h: lines * 0.25 + 0.05, fontSize: 14, valign: "top" });
    y += Math.max(0.34, lines * 0.25) + 0.1;
  });
}

// ----------------------------------------------------------------------------- build
// Build order. Slide references in the text (S15 bonus list, A8 chips) are computed from it with sref().
const BUILD = [S1, S2, S3, S4, S5, TAPI, TZERO, TONE, TFEW, TCOT, TOTA, TOTB_, TCMP_, S7, S9,
               S10, S11, S12, RSHOTS_, S13, S14, S15, S16, B3S, S17, S18, S19, S20, S21, S22, S23,
               A1, A2, A3, A4, A5, A6, A7, A8];
const MAIN_N = BUILD.indexOf(A1);
function sref(fn) { const i = BUILD.indexOf(fn); if (i < 0 || i >= MAIN_N) throw new Error("no main slide " + fn.name); return "S" + (i + 1); }
(async () => {
  for (const f of fs.readdirSync(path.join(ROOT, "results/figures")).filter((f) => f.endsWith(".png"))) {
    const m = await sharp(path.join(ROOT, "results/figures", f)).metadata();
    RATIO[f.replace(".png", "")] = m.width / m.height;
  }
  await renderIcons();
  BUILD.forEach((f) => f());
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  try { execFileSync("zip", ["-dq", OUT, "*/"]); } catch { /* no folder entries */ } // folder entries upset cloud co-editing
  console.log("wrote", path.relative(ROOT, OUT), "·", pres.slides.length, "slides", TITLE_LINE ? "· title line: " + TITLE_LINE : "· no title line");
})().catch((e) => { console.error(e); process.exit(1); });
