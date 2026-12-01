import test from "node:test";
import assert from "node:assert/strict";
import { forPaper, mermaidBlocks, PAPER_WIDTH, rasterSize } from "../src/diagrams";

function sections(raw: string, ...fences: string[]) {
  return fences.map(fence => {
    const start = raw.indexOf(fence);
    return { type: "code", position: { start: { offset: start }, end: { offset: start + fence.length } } };
  });
}

test("Mermaid fences are found by Obsidian's code sections, other code stays", () => {
  const diagram = "```mermaid\nflowchart LR\n  A --> B\n```";
  const tilde = "~~~~ Mermaid\nsequenceDiagram\n  A->>B: hola\n~~~~";
  const bash = "```bash\necho ```mermaid\n```";
  const raw = `# Nota\n\n${diagram}\n\nTexto.\n\n${bash}\n\n${tilde}\n`;
  const blocks = mermaidBlocks(raw, [...sections(raw, diagram, bash, tilde), { type: "paragraph", position: { start: { offset: 0 }, end: { offset: 6 } } }]);
  assert.deepEqual(blocks.map(b => b.code), ["flowchart LR\n  A --> B", "sequenceDiagram\n  A->>B: hola"]);
  assert.equal(raw.slice(blocks[0].start, blocks[0].end), diagram);
});

test("an empty or unclosed fence keeps what it has", () => {
  const empty = "```mermaid\n```";
  const open = "```mermaid\ngraph TD\n  A-->B";
  const raw = `${empty}\n\n${open}`;
  assert.deepEqual(mermaidBlocks(raw, sections(raw, empty, open)).map(b => b.code), ["graph TD\n  A-->B"]);
});

test("diagrams are drawn in the light theme at the reader's width", () => {
  assert.match(forPaper("graph TD\nA-->B"), /^%%\{init: \{"theme": "default".*\}%%\ngraph TD\nA-->B$/);
  assert.deepEqual(rasterSize(632, 300), { width: PAPER_WIDTH, height: 600 });
  assert.deepEqual(rasterSize(100, 50), { width: 300, height: 150 });
  const tall = rasterSize(800, 20_000);
  assert.ok(tall.width * tall.height <= 8_000_000 && tall.width < PAPER_WIDTH);
  assert.throws(() => rasterSize(0, 10));
});
