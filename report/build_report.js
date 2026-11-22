// Builds report/Technical-Report.docx from docs/0*.md.
//
//   cd report && npm install && npm run build
//
// Mermaid blocks are replaced by the PNGs made by docs/diagrams/render.py
// (docs/diagrams/<file>-<n>.png). Markdown images are embedded as well.
const fs = require("fs");
const path = require("path");
const { marked } = require("marked");
const {
  AlignmentType, BorderStyle, Document, ExternalHyperlink, Footer, Header, HeadingLevel,
  ImageRun, LevelFormat, Packer, PageBreak, PageNumber, Paragraph, ShadingType, Table,
  TableCell, TableOfContents, TableRow, TextRun, WidthType,
} = require("docx");

const ROOT = path.resolve(__dirname, "..");
const DOCS = path.join(ROOT, "docs");
const OUT = path.join(__dirname, "Technical-Report.docx");

const FONT = "Calibri";
const MONO = "Consolas";
const ACCENT = "1F4E79";
const PAGE_W = 11906, MARGIN = 1134;               // A4, 2 cm margins
const CONTENT_W = PAGE_W - 2 * MARGIN;             // 9638 DXA
const CONTENT_PX = Math.floor(CONTENT_W / 1440 * 96);

const TEAM = [
  ["Zain Ul Abdin Jadoon", "22i-2463"],
  ["Shafiq Ullah", "22i-2556"],
];

// ---------- helpers ----------
function imageSize(file) {
  const b = fs.readFileSync(file);
  if (b.readUInt32BE(0) === 0x89504e47) return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), type: "png", data: b };
  let i = 2; // JPEG: walk the markers until a SOF segment
  while (i < b.length) {
    const marker = b[i + 1], len = b.readUInt16BE(i + 2);
    if (marker >= 0xc0 && marker <= 0xc3) return { w: b.readUInt16BE(i + 7), h: b.readUInt16BE(i + 5), type: "jpg", data: b };
    i += 2 + len;
  }
  throw new Error("unknown image " + file);
}

function imageParagraph(file, caption, scale = 1) {
  const img = imageSize(file);
  let w = img.w * scale, h = img.h * scale;
  const maxW = CONTENT_PX, maxH = 820;
  const k = Math.min(1, maxW / w, maxH / h);
  w = Math.round(w * k); h = Math.round(h * k);
  const out = [new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 120, after: caption ? 40 : 160 }, keepNext: !!caption,
    children: [new ImageRun({ type: img.type, data: img.data, transformation: { width: w, height: h },
      altText: { title: caption || path.basename(file), description: caption || path.basename(file), name: path.basename(file) } })],
  })];
  if (caption) out.push(new Paragraph({ style: "Caption", alignment: AlignmentType.CENTER, children: [new TextRun(caption)] }));
  return out;
}

const decode = (s) => s.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
  .replace(/&quot;/g, '"').replace(/&#39;/g, "'");

// inline tokens -> TextRun / ExternalHyperlink list
function inline(tokens, fmt = {}) {
  const runs = [];
  for (const t of tokens || []) {
    switch (t.type) {
      case "strong": runs.push(...inline(t.tokens, { ...fmt, bold: true })); break;
      case "em": runs.push(...inline(t.tokens, { ...fmt, italics: true })); break;
      case "codespan":
        runs.push(new TextRun({ text: decode(t.text), font: MONO, size: (fmt.size || 21) - 2, bold: fmt.bold,
          shading: { type: ShadingType.CLEAR, fill: "F2F2F2", color: "auto" } }));
        break;
      case "link":
        if (/^https?:/.test(t.href)) {
          runs.push(new ExternalHyperlink({ link: t.href,
            children: inline(t.tokens, { ...fmt, color: "0563C1", underline: {} }) }));
        } else runs.push(...inline(t.tokens, fmt)); // repo-relative links: keep the text only
        break;
      case "br": runs.push(new TextRun({ break: 1 })); break;
      case "text":
        if (t.tokens) runs.push(...inline(t.tokens, fmt));
        else runs.push(new TextRun({ text: decode(t.text), ...fmt }));
        break;
      case "escape": runs.push(new TextRun({ text: decode(t.text), ...fmt })); break;
      case "html": runs.push(new TextRun({ text: decode(t.text.replace(/<br\s*\/?>/g, " ")), ...fmt })); break;
      case "image": break;
      default: runs.push(new TextRun({ text: decode(t.raw || ""), ...fmt }));
    }
  }
  return runs;
}

function cellRuns(cell, header) {
  const fmt = header ? { bold: true, color: "FFFFFF", size: 18 } : { size: 18 };
  return inline(cell.tokens, fmt);
}

function table(t) {
  const cols = t.header.length;
  // column width ~ longest text in the column, within limits
  const lens = t.header.map((h, c) => Math.max(h.text.length,
    ...t.rows.map((r) => (r[c] ? r[c].text.length : 0))));
  const weights = lens.map((l) => Math.min(Math.max(l, 9), 60));
  const total = weights.reduce((a, b) => a + b, 0);
  const widths = weights.map((w) => Math.floor(CONTENT_W * w / total));
  widths[cols - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
  const borders = { top: border, bottom: border, left: border, right: border };
  const mkRow = (cells, header, zebra) => new TableRow({
    tableHeader: header, cantSplit: true,
    children: cells.map((cell, c) => new TableCell({
      width: { size: widths[c], type: WidthType.DXA }, borders,
      margins: { top: 50, bottom: 50, left: 80, right: 80 },
      shading: { type: ShadingType.CLEAR, color: "auto", fill: header ? ACCENT : zebra ? "F3F6FA" : "FFFFFF" },
      children: [new Paragraph({ spacing: { before: 0, after: 0, line: 252 }, children: cellRuns(cell, header) })],
    })),
  });
  return [new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths,
    rows: [mkRow(t.header, true), ...t.rows.map((r, i) => mkRow(r, false, i % 2 === 1))],
  }), new Paragraph({ spacing: { before: 0, after: 120 }, children: [] })];
}

function codeBlock(text) {
  const lines = text.replace(/\s+$/, "").split("\n");
  return lines.map((line, i) => new Paragraph({
    spacing: { before: i === 0 ? 80 : 0, after: i === lines.length - 1 ? 160 : 0, line: 240 },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: "F4F4F4" },
    indent: { left: 120, right: 120 },
    children: [new TextRun({ text: line || " ", font: MONO, size: 17 })],
  }));
}

let listInstance = 0; // each list restarts its numbering
function list(t, level = 0, instance = ++listInstance) {
  const out = [];
  for (const item of t.items) {
    let first = true;
    for (const tok of item.tokens) {
      if (tok.type === "list") { out.push(...list(tok, level + 1, instance)); continue; }
      const runs = inline(tok.tokens || [{ type: "text", text: tok.text || "" }]);
      out.push(new Paragraph({
        numbering: first ? { reference: t.ordered ? "numbers" : "bullets", level, instance } : undefined,
        indent: first ? undefined : { left: 720 * (level + 1) },
        spacing: { after: 60 }, children: runs,
      }));
      first = false;
    }
  }
  return out;
}

// ---------- one markdown file -> docx blocks ----------
function convert(file, chapterNo) {
  const md = fs.readFileSync(file, "utf8");
  const stem = path.basename(file, ".md");
  let mermaidNo = 0;
  const out = [];
  for (const t of marked.lexer(md)) {
    switch (t.type) {
      case "heading": {
        const level = [HeadingLevel.HEADING_1, HeadingLevel.HEADING_2, HeadingLevel.HEADING_3, HeadingLevel.HEADING_4][t.depth - 1];
        if (t.depth === 1 && chapterNo > 0) out.push(new Paragraph({ children: [new PageBreak()] }));
        out.push(new Paragraph({ heading: level, children: inline(t.tokens) }));
        break;
      }
      case "paragraph": {
        const imgs = (t.tokens || []).filter((x) => x.type === "image");
        if (imgs.length) {
          for (const im of imgs) out.push(...imageParagraph(path.join(DOCS, im.href), decode(im.text)));
        } else out.push(new Paragraph({ spacing: { after: 120 }, children: inline(t.tokens) }));
        break;
      }
      case "table": out.push(...table(t)); break;
      case "list": out.push(...list(t)); break;
      case "blockquote":
        for (const p of t.tokens) {
          out.push(new Paragraph({
            spacing: { after: 120 }, indent: { left: 360 },
            border: { left: { style: BorderStyle.SINGLE, size: 18, color: ACCENT, space: 8 } },
            children: inline(p.tokens, { italics: true }),
          }));
        }
        break;
      case "code":
        if (t.lang === "mermaid") {
          mermaidNo += 1;
          const png = path.join(DOCS, "diagrams", `${stem}-${mermaidNo}.png`);
          out.push(...imageParagraph(png, null, 0.75));
        } else out.push(...codeBlock(t.text));
        break;
      case "hr": break;
      case "space": break;
      case "html": break;
      default: console.warn("skipped token", t.type);
    }
  }
  return out;
}

// ---------- title page ----------
function titlePage() {
  const p = (text, opts = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: opts.after ?? 120 },
    children: [new TextRun({ text, font: FONT, size: opts.size || 24, bold: opts.bold, color: opts.color })] });
  return [
    new Paragraph({ spacing: { before: 2400 }, children: [] }),
    p("Software Reengineering", { size: 28, color: "595959" }),
    p("Reengineering a Legacy POS System", { size: 52, bold: true, color: ACCENT, after: 200 }),
    p("From a Java Swing desktop app with text files", { size: 26 }),
    p("to a layered Python web app with a relational database", { size: 26, after: 800 }),
    p("Technical Report", { size: 32, bold: true, after: 600 }),
    ...TEAM.map(([n, id]) => p(`${n}  ·  ${id}`, { size: 26 })),
    new Paragraph({ spacing: { before: 800 }, children: [] }),
    p("Legacy source: github.com/yangzai/unit1-ca (commit 87bee5f)", { size: 20, color: "595959" }),
    p("Submission: 1 December 2026", { size: 22, color: "595959" }),
    new Paragraph({ children: [new PageBreak()] }),
    new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun("Contents")] }),
    new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
    p("(If page numbers are missing, right-click the table and choose Update Field.)", { size: 18, color: "7F7F7F" }),
  ];
}

// ---------- build ----------
const files = fs.readdirSync(DOCS).filter((f) => /^0\d-.*\.md$/.test(f)).sort();
const body = [];
files.forEach((f, i) => body.push(...convert(path.join(DOCS, f), i + 1)));

const heading = (size, before, after) => ({
  run: { font: FONT, size, bold: true, color: ACCENT },
  paragraph: { spacing: { before, after }, keepNext: true, keepLines: true },
});

const doc = new Document({
  creator: TEAM.map((t) => t[0]).join(", "),
  title: "Reengineering a Legacy POS System – Technical Report",
  features: { updateFields: true },
  styles: {
    default: {
      document: { run: { font: FONT, size: 21 }, paragraph: { spacing: { line: 276 } } },
      heading1: heading(34, 240, 160),
      heading2: heading(27, 280, 120),
      heading3: heading(23, 200, 80),
      heading4: heading(21, 160, 60),
    },
    paragraphStyles: [{ id: "Caption", name: "Caption", basedOn: "Normal", next: "Normal",
      run: { size: 18, italics: true, color: "595959" }, paragraph: { spacing: { before: 0, after: 200 } } }],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [0, 1, 2].map((level) => ({ level, format: LevelFormat.BULLET,
        text: ["•", "◦", "▪"][level], alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720 * (level + 1), hanging: 360 } } } })) },
      { reference: "numbers", levels: [0, 1, 2].map((level) => ({ level, format: LevelFormat.DECIMAL,
        text: `%${level + 1}.`, alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720 * (level + 1), hanging: 360 } } } })) },
    ],
  },
  sections: [{
    properties: { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } } },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [new TextRun({ text: "Legacy POS Reengineering – Technical Report", size: 16, color: "7F7F7F" })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: ["Page ", PageNumber.CURRENT, " of ", PageNumber.TOTAL_PAGES], size: 16, color: "7F7F7F" })] })] }) },
    children: [...titlePage(), ...body],
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log(`Wrote ${OUT} (${(buf.length / 1024).toFixed(0)} KB, ${files.length} chapters)`);
});
