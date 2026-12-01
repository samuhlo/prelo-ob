// Mermaid diagrams travel to the Kobo as pictures: e-readers run no scripts.
// Obsidian's own Mermaid draws them here, so the Mac service needs no browser.

type CodeSection = { type: string; position: { start: { offset: number }; end: { offset: number } } };
export type DiagramBlock = { start: number; end: number; code: string };

/** Kobo Libra Colour, portrait. */
export const PAPER_WIDTH = 1264;
const MAX_PIXELS = 8_000_000;
const FENCE = /^(`{3,}|~{3,})[ \t]*mermaid[ \t]*$/i;

/** Mermaid fences of a note, located by Obsidian's code sections. Offsets cover the whole fence. */
export function mermaidBlocks(raw: string, sections: CodeSection[] = []): DiagramBlock[] {
  const blocks: DiagramBlock[] = [];
  for (const section of sections) {
    if (section.type !== "code") continue;
    const { offset: start } = section.position.start, { offset: end } = section.position.end;
    const lines = raw.slice(start, end).split(/\r?\n/);
    const fence = FENCE.exec(lines[0])?.[1];
    if (!fence) continue;
    const closed = lines.length > 1 && lines[lines.length - 1].trim().startsWith(fence);
    const code = lines.slice(1, closed ? -1 : undefined).join("\n").trim();
    if (code) blocks.push({ start, end, code });
  }
  return blocks;
}

/** The diagram as it should look on paper: the light theme, whatever theme Obsidian uses. */
export function forPaper(code: string): string {
  return `%%{init: {"theme": "default", "themeVariables": {"background": "#ffffff"}}}%%\n${code}`;
}

/** Canvas size for a drawing of this size: the reader's width, never upscaled past 3x or over the pixel budget. */
export function rasterSize(width: number, height: number): { width: number; height: number } {
  if (!(width > 0 && height > 0)) throw new Error("Esquema sin tamaño.");
  let scale = Math.min(PAPER_WIDTH / width, 3);
  scale = Math.min(scale, Math.sqrt(MAX_PIXELS / (width * height)));
  return { width: Math.max(1, Math.floor(width * scale)), height: Math.max(1, Math.floor(height * scale)) };
}

export type Mermaid = { render: (id: string, code: string) => Promise<{ svg: string }> };

/** PNG of a Mermaid diagram on a white page. Runs inside Obsidian: it needs the DOM and a canvas. */
export async function drawDiagram(mermaid: Mermaid, code: string, id: string): Promise<Uint8Array> {
  const { svg } = await mermaid.render(id, forPaper(code));
  const root = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement;
  const box = (root.getAttribute("viewBox") ?? "").split(/[\s,]+/).map(Number);
  const size = rasterSize(box[2], box[3]);
  // Mermaid sizes the drawing with a max-width style; the picture needs explicit pixels.
  root.removeAttribute("style");
  root.setAttribute("width", String(size.width));
  root.setAttribute("height", String(size.height));
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(root)], { type: "image/svg+xml" }));
  try {
    const image = new Image();
    await new Promise<void>((resolve, reject) => {
      image.onload = () => resolve();
      image.onerror = () => reject(new Error("No se pudo dibujar el esquema."));
      image.src = url;
    });
    const canvas = document.createElement("canvas");
    canvas.width = size.width;
    canvas.height = size.height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("No se pudo dibujar el esquema.");
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, size.width, size.height);
    context.drawImage(image, 0, 0, size.width, size.height);
    const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, "image/png"));
    if (!blob) throw new Error("No se pudo dibujar el esquema.");
    return new Uint8Array(await blob.arrayBuffer());
  } finally {
    URL.revokeObjectURL(url);
  }
}
