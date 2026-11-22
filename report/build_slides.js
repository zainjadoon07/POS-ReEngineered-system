// Builds report/Presentation.pptx for the 10-minute talk (13 slides).
//
//   cd report && npm install && node build_slides.js
//
// Optional: set APPLY_THEME_JS to the pptx skill's scripts/apply_theme.js so the
// theme colors are written into the deck (otherwise Office's stock palette is used).
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..");
const DIAG = path.join(ROOT, "docs", "diagrams");
const SHOTS = path.join(ROOT, "docs", "screenshots");
const OUT = path.join(__dirname, "Presentation.pptx");

const THEME = {
  name: "POS Reengineering",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2A33", lt1: "FFFFFF", dk2: "0B3C49", lt2: "EEF3F4",
    accent1: "0B3C49", accent2: "F26B38", accent3: "2A9D8F", accent4: "E9C46A",
    accent5: "6C8A94", accent6: "B23A48", hlink: "2A9D8F", folHlink: "6C8A94",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.author = "Zain Ul Abdin Jadoon, Shafiq Ullah";
pres.title = "Reengineering a Legacy POS System";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.33, H = 7.5, M = 0.6;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITLE_DARK",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.1, w: W - 2 * M, h: 1.6,
      fontSize: 44, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 3.9, w: W - 2 * M, h: 1.6,
      fontSize: 20, color: C.background2, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  slideNumber: { x: W - 1.0, y: H - 0.45, w: 0.5, h: 0.3, fontSize: 10, color: C.accent5 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.35, w: W - 2 * M, h: 0.9,
      fontSize: 32, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Legacy POS Reengineering", options: { x: M, y: H - 0.45, w: 5, h: 0.3,
      fontSize: 10, color: C.accent5, margin: 0 } } },
  ],
});

// ---------- helpers ----------
function pngSize(file) {
  const b = fs.readFileSync(file);
  if (b.readUInt32BE(0) === 0x89504e47) return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
  let i = 2;
  while (i < b.length) {
    const mk = b[i + 1], len = b.readUInt16BE(i + 2);
    if (mk >= 0xc0 && mk <= 0xc3) return { w: b.readUInt16BE(i + 7), h: b.readUInt16BE(i + 5) };
    i += 2 + len;
  }
}
// place an image inside a box, keeping its shape, centered
function image(slide, file, box, name) {
  const s = pngSize(file);
  const k = Math.min(box.w / s.w, box.h / s.h);
  const w = s.w * k, h = s.h * k;
  slide.addImage({ path: file, x: box.x + (box.w - w) / 2, y: box.y + (box.h - h) / 2, w, h,
    altText: name, objectName: name });
}
const text = (slide, t, o) => slide.addText(t, { isTextBox: true, margin: 0, valign: "top", color: C.text1, fontSize: 16, ...o });
function card(slide, x, y, w, h, name, fill = C.background2) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill },
    line: { type: "none" }, objectName: name });
}
// numbered circle = the deck's repeated motif
function badge(slide, x, y, label, color = C.accent2, d = 0.5) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color }, line: { type: "none" }, objectName: `badge ${label}` });
  text(slide, String(label), { x, y, w: d, h: d, align: "center", valign: "middle", bold: true, fontSize: d > 0.6 ? 20 : 15, color: C.background1 });
}
function stat(slide, x, y, w, value, label, color = C.accent2) {
  text(slide, value, { x, y, w, h: 0.9, fontSize: 48, bold: true, color, fontFace: THEME.headFontFace });
  text(slide, label, { x, y: y + 0.9, w, h: 0.7, fontSize: 14, color: C.text1 });
}
function bullets(slide, items, o) {
  slide.addText(items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })),
    { isTextBox: true, fontSize: 16, color: C.text1, paraSpaceAfter: 8, valign: "top", ...o });
}
function tbl(slide, rows, o) {
  const header = rows[0].map((h) => ({ text: h, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk2 } } }));
  const body = rows.slice(1).map((r, i) => r.map((c) => ({ text: c,
    options: { fill: { color: i % 2 ? HEX.lt2 : HEX.lt1 } } })));
  slide.addTable([header, ...body], { fontSize: 13, color: HEX.dk1, border: { type: "solid", pt: 0.5, color: "C9D3D6" },
    margin: [0.05, 0.08, 0.05, 0.08], valign: "middle", ...o });
}
let section = "";
function content(title, sectionTitle = section) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle });
  s.addText(title, { placeholder: "title" });
  return s;
}

// ---------- 1. title ----------
pres.addSection({ title: "Introduction" }); section = "Introduction";
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: section });
  s.addText("Reengineering a Legacy POS System", { placeholder: "title" });
  s.addText([
    { text: "From a Java Swing app with text files to a layered Python web app", options: { breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Zain Ul Abdin Jadoon (22i-2463)   ·   Shafiq Ullah (22i-2556)", options: { bold: true } },
  ], { placeholder: "body" });
  badge(s, M, 1.35, "6", C.accent2, 0.7);
  text(s, "phases of the Software Reengineering Process Model", { x: M + 0.9, y: 1.45, w: 8, h: 0.5, color: C.background2, fontSize: 16 });
  s.addNotes("Presenter: Zain. Introduce the team and the goal: keep every feature and rule of the old souvenir-shop POS, but rebuild its structure. We followed all six phases of the reengineering model and committed after every phase.");
}

// ---------- 2. legacy at a glance ----------
{
  const s = content("The legacy system worked, but it was hard to change");
  const stats = [["3,861", "lines of Java 8 + Swing"], ["50%", "of the code is GUI code"], ["11", "plain .dat text files as the database"], ["0", "tests for the checkout money math"]];
  stats.forEach(([v, l], i) => { card(s, M + i * 3.07, 1.5, 2.8, 2.0, `stat card ${i + 1}`); stat(s, M + 0.25 + i * 3.07, 1.7, 2.4, v, l); });
  bullets(s, [
    "A university souvenir shop: checkout, members, products, discounts, low stock, reports",
    "Every \"manager\" class mixed three jobs: business rules, file reading/writing and Swing tables",
    "Rules were also hidden inside dialogs, so one rule could exist in 3 different versions",
  ], { x: M, y: 4.0, w: W - 2 * M, h: 2.4 });
  s.addNotes("Presenter: Shafiq (Inventory). Numbers come from our inventory analysis of all 91 legacy files, grouped into 52 assets classed as active, reusable or obsolete.");
}

// ---------- 3. process ----------
pres.addSection({ title: "Process" }); section = "Process";
{
  const s = content("We followed all six phases, one commit after each");
  const phases = [
    ["Inventory", "52 assets classed active / reusable / obsolete + dependency map"],
    ["Document restructuring", "Diagrams + 20 numbered business rules (BR-01…BR-20)"],
    ["Reverse engineering", "17 code smells, 13 data smells, 11 bugs"],
    ["Code restructuring", "12 Fowler refactorings, 6 per member"],
    ["Data restructuring", "9 normalized tables + checked migration"],
    ["Forward engineering", "Layered Flask + SQLAlchemy web app, 91 tests"],
  ];
  phases.forEach(([t, d], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = M + col * 4.1, y = 1.55 + row * 2.6;
    card(s, x, y, 3.8, 2.3, `phase ${i + 1}`);
    badge(s, x + 0.25, y + 0.25, i + 1);
    text(s, t, { x: x + 0.9, y: y + 0.28, w: 2.75, h: 0.5, bold: true, fontSize: 18, color: C.text2, valign: "middle" });
    text(s, d, { x: x + 0.25, y: y + 0.95, w: 3.3, h: 1.2, fontSize: 15 });
  });
  s.addNotes("Presenter: Shafiq. Walk the six phases quickly. Every change traces back to an ID from the inventory (S-, L-, C-, D-) or the smell report (CS-, DS-, BUG-).");
}

// ---------- 4. proving bugs ----------
pres.addSection({ title: "Findings" }); section = "Findings";
{
  const s = content("We ran the real legacy code to prove the bugs");
  text(s, "LegacyProbe.java runs the old classes on the sample data with no windows, and saves every answer to a golden file.",
    { x: M, y: 1.4, w: W - 2 * M, h: 0.6, fontSize: 16 });
  text(s, "BUG-01: member sales turn into PUBLIC sales", { x: M, y: 2.15, w: 7, h: 0.5, bold: true, fontSize: 20, color: C.accent6 });
  tbl(s, [["", "Sale 1", "Sale 3"],
    ["File before", "F42563743156", "R64565FG4"],
    ["After loading", "PUBLIC", "PUBLIC"],
    ["File after one new sale", "PUBLIC", "PUBLIC"]],
  { x: M, y: 2.75, w: 7.2, colW: [2.8, 2.2, 2.2] });
  text(s, "The `if` was upside down, and the whole file is rewritten after every sale, so member history was lost forever.",
    { x: M, y: 4.3, w: 7.2, h: 0.9, fontSize: 15 });
  const others = [["BUG-02", "Crash (NullPointerException) when stock goes low"], ["BUG-03", "Lower-case category IDs can never be found"],
    ["BUG-04", "Duplicate discount silently ignored"], ["BUG-05", "Money as double: −6.349999999999994"]];
  card(s, 8.3, 2.15, 4.43, 4.2, "other bugs card");
  others.forEach(([id, d], i) => {
    text(s, id, { x: 8.55, y: 2.4 + i * 0.98, w: 1.2, h: 0.4, bold: true, color: C.accent2, fontSize: 15 });
    text(s, d, { x: 8.55, y: 2.75 + i * 0.98, w: 4.0, h: 0.55, fontSize: 14 });
  });
  s.addNotes("Presenter: Zain (Reverse engineering). Instead of guessing, we compiled the legacy code on JDK 25 and ran it headless. The probe output is in pos/tests/golden/legacy_golden.json. Five bugs are proven this way; six more were found by reading the code.");
}

// ---------- 5-6. architecture before / after ----------
pres.addSection({ title: "New design" }); section = "New design";
{
  const s = content("Before: two tiers, and managers that do everything");
  image(s, path.join(DIAG, "02-legacy-system-documentation-2.png"), { x: M, y: 1.4, w: W - 2 * M, h: 3.3 }, "Legacy architecture diagram");
  const pains = [["Rules + files + Swing", "in every manager class (CS-01)"], ["Rules inside dialogs", "payment and redeem checks (CS-04)"], ["Hard-coded wiring", "paths and constants in main() (CS-09)"]];
  pains.forEach(([h, d], i) => {
    const x = M + i * 4.1;
    card(s, x, 4.95, 3.8, 1.5, `pain ${i + 1}`);
    text(s, h, { x: x + 0.25, y: 5.1, w: 3.3, h: 0.45, bold: true, fontSize: 17, color: C.accent6 });
    text(s, d, { x: x + 0.25, y: 5.6, w: 3.3, h: 0.6, fontSize: 15 });
  });
  s.addNotes("Presenter: Shafiq (Document restructuring). We rebuilt this picture from the imports and constructor calls, because the old documents did not match the code.");
}
{
  const s = content("After: clean layers with one job each");
  image(s, path.join(DIAG, "06-forward-engineering-1.png"), { x: M, y: 1.35, w: 7.0, h: 5.3 }, "New layered architecture diagram");
  tbl(s, [["Layer", "May not use"],
    ["Web (controllers)", "repositories, SQL"],
    ["Services", "Flask, web"],
    ["Domain", "Flask, SQLAlchemy"],
    ["Repositories", "services, web"]],
  { x: 7.95, y: 1.5, w: 4.78, colW: [2.2, 2.58], fontSize: 14 });
  text(s, "test_architecture.py fails the build if anyone breaks these rules.", { x: 7.95, y: 3.75, w: 4.78, h: 0.7, fontSize: 15, italic: true });
  text(s, "Patterns: MVC · Repository · Unit of Work · Strategy · Observer · Factory · Singleton per app",
    { x: 7.95, y: 4.65, w: 4.78, h: 1.2, fontSize: 15, color: C.text2, bold: true });
  s.addNotes("Presenter: Shafiq (Forward engineering). Controllers only call services; services hold all rules; repositories are the only code that touches the database. Tech choices: Python, Flask, SQLAlchemy, SQLite, pytest; switching to PostgreSQL is one setting.");
}

// ---------- 6. data ----------
{
  const s = content("Data: 11 text files became 9 normalized tables");
  image(s, path.join(DIAG, "05-data-restructuring-1.png"), { x: M, y: 1.4, w: 7.4, h: 5.2 }, "ER diagram of the new database");
  const fixes = [["2NF", "Sales split into sale + sale_item (no repeated member/date)"],
    ["Links", "4 vendors stored once + 20 category links (were copied in 5 files)"],
    ["No magic", "NULL / true-false replace ALWAYS, -1, M/A and PUBLIC"],
    ["Safe", "Hashed passwords, exact NUMERIC money, CHECK + foreign keys"]];
  fixes.forEach(([h, d], i) => {
    badge(s, 8.35, 1.5 + i * 1.25, i + 1, C.accent3, 0.45);
    text(s, h, { x: 9.0, y: 1.45, w: 3.7, h: 0.4, bold: true, fontSize: 16, color: C.text2, ...{ y: 1.45 + i * 1.25 } });
    text(s, d, { x: 9.0, y: 1.85 + i * 1.25, w: 3.7, h: 0.75, fontSize: 14 });
  });
  s.addNotes("Presenter: Zain (Data restructuring). The migration script imports everything in one transaction and writes a report: every row is imported, fixed, rejected or flagged. Ang Lee has -1 points but owns a sale: we flagged it as a warning instead of guessing, because changing it would change his discount.");
}

// ---------- 7. refactorings ----------
{
  const s = content("12 refactorings, 6 by each of us");
  const zain = ["R-01 Separate domain from presentation", "R-02 Consolidate duplicate redeem rule", "R-04 Money as Decimal, not double",
    "R-09 Extract Repository base class", "R-10 Factory + dependency injection", "R-11 Observer event bus"];
  const shafiq = ["R-03 Move rules out of the GUI", "R-05 Magic numbers → configuration", "R-06 Conditional → Strategy rules",
    "R-07 Replace -1 sentinel with a field", "R-08 Error codes → exceptions", "R-12 Remove dead code"];
  [[zain, "Zain Ul Abdin Jadoon", C.accent2], [shafiq, "Shafiq Ullah", C.accent3]].forEach(([list, who, col], k) => {
    const x = M + k * 6.15;
    card(s, x, 1.45, 5.9, 5.0, `${who} card`);
    text(s, who, { x: x + 0.3, y: 1.65, w: 5.3, h: 0.5, bold: true, fontSize: 20, color: col });
    list.forEach((r, i) => text(s, r, { x: x + 0.3, y: 2.35 + i * 0.66, w: 5.3, h: 0.5, fontSize: 16 }));
  });
  s.addNotes("Both presenters. Each of us explains one refactoring in detail. Zain: R-02, the redeem limit was written 3 times and one copy compared points with dollars; now one method points_covering(). Shafiq: R-06, the long instanceof / -1 / code-string filter became four small rule classes.");
}

// ---------- 8. screens ----------
{
  const s = content("The new system: same features, in a browser");
  image(s, path.join(SHOTS, "2-payment.jpg"), { x: M, y: 1.4, w: 5.9, h: 3.7 }, "Payment screen screenshot");
  image(s, path.join(SHOTS, "3-receipt.jpg"), { x: 6.83, y: 1.4, w: 5.9, h: 3.7 }, "Receipt screenshot");
  bullets(s, ["Same rules and messages: 10% member discount, 1 point = $5, \"Insufficient Amount\"",
    "New: receipts are saved and can be opened again from the report"],
  { x: M, y: 5.35, w: W - 2 * M, h: 1.3 });
  s.addNotes("Presenter: Shafiq. Live demo here if time allows: python run.py, log in, sell 10 x CLO/2 to member F42563743156, redeem 20 points, pay 12.50. The receipt shows transaction 4 and 142 points, exactly like the legacy probe.");
}

// ---------- 9. testing ----------
pres.addSection({ title: "Evidence" }); section = "Evidence";
{
  const s = content("91 tests prove the new system matches the old one");
  s.addChart(pres.charts.BAR, [{ name: "Tests", labels: ["Domain rules", "Services", "Golden (legacy)", "Web pages", "Architecture", "Migration"], values: [30, 28, 14, 10, 6, 3] }], {
    x: M, y: 1.4, w: 6.4, h: 5.0, barDir: "bar", chartColors: [HEX.accent3], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFontSize: 12, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 13, catAxisLabelColor: HEX.dk1, catAxisLabelFontFace: "+mn-lt", catAxisOrientation: "maxMin",
    valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Tests per file", titleFontSize: 14, titleColor: HEX.dk2, titleFontFace: "+mn-lt",
  });
  tbl(s, [["Scenario", "Legacy", "New"],
    ["G1 public, no discount", "change $6.35", "$6.35"],
    ["G2 new member, 20% off", "2 points", "2 points"],
    ["G3 redeem 20 points", "142 points", "142 points"],
    ["G4 redeem capped 5 → 1", "249 points", "249 points"],
    ["G5 pays too little", "Insufficient", "Insufficient"]],
  { x: 7.3, y: 1.5, w: 5.43, colW: [2.45, 1.5, 1.48] });
  text(s, "Golden testing: the same inputs go to the old Java code and the new Python code; answers must match to the cent.",
    { x: 7.3, y: 3.75, w: 5.43, h: 1.2, fontSize: 15 });
  s.addNotes("Presenter: Zain (Testing). Every test uses a fresh in-memory database and a fixed clock. Where the legacy answer was a bug, the test checks the bug is gone. All 91 pass in about 5 seconds.");
}

// ---------- 10. comparison ----------
{
  const s = content("Before and after");
  tbl(s, [["", "Legacy", "Reengineered"],
    ["Structure", "2 tiers, rules mixed with files + Swing", "3 layers + pure domain"],
    ["Storage", "11 text files, whole-file rewrite", "SQL, transactions, foreign keys"],
    ["Money", "double (rounding errors)", "Decimal / NUMERIC(10,2)"],
    ["Errors", "16 × printStackTrace, silent false", "Clear messages + rollback"],
    ["Longest method", "~200 lines", "40 lines"],
    ["Tests", "45, checkout untested", "91, every rule BR-01…BR-20"],
    ["Security", "Plain-text passwords", "Hashed passwords, login + CSRF"]],
  { x: M, y: 1.45, w: W - 2 * M, colW: [2.6, 4.75, 4.78], fontSize: 15 });
  [["6 → 0", "business classes importing Swing"], ["3 → 1", "copies of the redeem rule"], ["11", "bugs fixed or flagged"]].forEach(([v, l], i) =>
    stat(s, M + i * 4.1, 5.0, 3.8, v, l, i === 2 ? C.accent3 : C.accent2));
  s.addNotes("Presenter: Shafiq. Each row has evidence in the report: the architecture test, the schema, the money test, refactoring R-08, and the metrics table in chapter 4.4.");
}

// ---------- 11. risks ----------
{
  const s = content("Risks we managed");
  const risks = [["20", "Missing a hidden rule", "Rules catalog + golden tests from the real legacy code"],
    ["15", "Losing data in migration", "One transaction, row-by-row report, refuses to run twice"],
    ["15", "Old tests could not run", "Built our own legacy probe instead"],
    ["12", "Bug fixes changing prices", "Kept odd rules (1 point = $5); flagged conflicts as warnings"]];
  risks.forEach(([score, r, m], i) => {
    const y = 1.5 + i * 1.22;
    badge(s, M, y + 0.05, score, C.accent6, 0.7);
    text(s, r, { x: M + 0.95, y, w: 4.2, h: 0.8, bold: true, fontSize: 17, color: C.text2, valign: "middle" });
    text(s, m, { x: 5.9, y, w: 6.8, h: 0.8, fontSize: 15, valign: "middle" });
  });
  text(s, "Score = likelihood × impact (1–5 each). Full register with 14 risks in the report.", { x: M, y: 6.45, w: 10, h: 0.4, fontSize: 12, color: C.accent5 });
  s.addNotes("Presenter: Shafiq (Risk register). Highlight RK-01 and RK-03: the biggest danger in reengineering is silently changing behavior, which is why we tested against the real legacy outputs.");
}

// ---------- 12. work split ----------
{
  const s = content("Who did what");
  tbl(s, [["", "Zain Ul Abdin Jadoon (22i-2463)", "Shafiq Ullah (22i-2556)"],
    ["Phases led", "Reverse engineering, data restructuring, testing", "Inventory, document restructuring, forward-engineering write-up, risks"],
    ["Code", "Domain pricing, checkout, models, repositories, events, migration, legacy probe", "Discount policy, member/auth/catalog/report services, web layer + templates"],
    ["Refactorings", "R-01, R-02, R-04, R-09, R-10, R-11", "R-03, R-05, R-06, R-07, R-08, R-12"]],
  { x: M, y: 1.45, w: W - 2 * M, colW: [2.0, 5.07, 5.06], fontSize: 15 });
  card(s, M, 4.6, W - 2 * M, 1.6, "shared work card");
  badge(s, M + 0.3, 5.1, "2", C.accent3, 0.6);
  text(s, "Together: Phase 4 refactoring log, these slides, and reviewing the final report. Each of us committed and can explain our own code.",
    { x: M + 1.15, y: 4.95, w: 10.6, h: 0.9, fontSize: 16, valign: "middle" });
  s.addNotes("Both. Each member can explain and change their own part; the full signed distribution table is in the report.");
}

// ---------- 13. close ----------
pres.addSection({ title: "Close" });
{
  const s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Close" });
  s.addText("Same shop rules. Clean structure. Proven by tests.", { placeholder: "title" });
  s.addText("Questions?   ·   Code, docs and full history in our private Git repository", { placeholder: "body" });
  s.addNotes("Both. Offer the live demo or open the repo if there are questions.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  if (process.env.APPLY_THEME_JS) {
    const { applyTheme } = require(process.env.APPLY_THEME_JS);
    await applyTheme(OUT, THEME);
  }
  console.log("Wrote " + OUT);
})();
