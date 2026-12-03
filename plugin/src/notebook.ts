// Cuaderno de unidad: a whole folder of study notes as one book, in study order and in blocks.
// Pure functions here; main.ts supplies the vault, Obsidian's links and the prepared notes.

/** Kobo Libra Colour, portrait: the service narrows every notebook picture to this width. */
export const SCREEN_WIDTH = 1264;
/** What one volume may carry without AI; the service enforces the same limits. Images bound it first:
 *  a request carries at most 32 MB of them. */
export const VOLUME_LIMITS = { chars: 3_000_000, notes: 400, assets: 600, data: 32_000_000, pixels: 400_000_000 };

/** With AI the notebook keeps the editorial limit of characters the AI reads. */
export function notebookLimits(useAI: boolean): typeof VOLUME_LIMITS {
  return useAI ? { ...VOLUME_LIMITS, chars: 600_000 } : VOLUME_LIMITS;
}

const collator = new Intl.Collator("es", { numeric: true, sensitivity: "base" });

/** File explorer order: names sort naturally and a folder's own notes come before its subfolders. */
export function folderOrder(a: string, b: string): number {
  const [pa, pb] = [a.split("/"), b.split("/")];
  for (let i = 0; i < Math.min(pa.length, pb.length); i++) {
    if (pa[i] === pb[i]) continue;
    const [fileA, fileB] = [i === pa.length - 1, i === pb.length - 1];
    return fileA !== fileB ? (fileA ? -1 : 1) : collator.compare(pa[i], pb[i]) || (pa[i] < pb[i] ? -1 : 1);
  }
  return pa.length - pb.length;
}

export function isIndex(path: string): boolean {
  return /(^|\/)index\.md$/i.test(path);
}

/** «01_Teoria» reads as «Teoria»: folder numbering orders the blocks, it is not part of their name. */
export function blockTitle(folder: string): string {
  const name = folder.replace(/^\d+(?:[._-]\d+)*[ ._-]*/, "").replace(/_/g, " ").replace(/\s+/g, " ").trim();
  return name || folder;
}

/** The block a note belongs to: the first folder under the unit. Notes at the unit's root have none. */
export function blockOf(path: string, unit: string): string {
  const relative = unit ? path.slice(unit.length + 1) : path;
  const slash = relative.indexOf("/");
  return slash < 0 ? "" : blockTitle(relative.slice(0, slash));
}

/** Notes reached from an index, in reading order. Linked indexes are read where they are linked. */
export function studyRoute(start: string, linksOf: (path: string) => string[], inside: (path: string) => boolean): string[] {
  const route: string[] = [], seen = new Set<string>([start]);
  const visit = (index: string) => {
    for (const target of linksOf(index)) {
      if (seen.has(target) || !inside(target)) continue;
      seen.add(target);
      if (isIndex(target)) visit(target);
      else route.push(target);
    }
  };
  visit(start);
  return route;
}

/** Notes grouped by block. With a route, blocks and notes follow it and the rest close their block
 *  in folder order; without one, folder order (numbered folders and names sort naturally). */
export function studyOrder(paths: string[], unit: string, route: string[] = []): string[] {
  const position = new Map(route.map((path, index) => [path, index]));
  const sorted = paths.filter(path => !isIndex(path)).sort((a, b) => {
    const pa = position.get(a), pb = position.get(b);
    if (pa !== undefined || pb !== undefined) return pa === undefined ? 1 : pb === undefined ? -1 : pa - pb;
    return folderOrder(a, b);
  });
  const blocks = new Map<string, string[]>();
  for (const path of sorted) {
    const block = blockOf(path, unit);
    blocks.set(block, [...blocks.get(block) ?? [], path]);
  }
  return [...blocks.values()].flat();
}

export type VolumeAsset = { id: string; data: number; pixels: number };
export type VolumeNote = { path: string; block: string; chars: number; assets: VolumeAsset[] };

function fits(notes: VolumeNote[], limits: typeof VOLUME_LIMITS): boolean {
  const assets = new Map(notes.flatMap(note => note.assets.map(asset => [asset.id, asset] as const)));
  let data = 0, pixels = 0;
  for (const asset of assets.values()) { data += asset.data; pixels += asset.pixels; }
  return notes.length <= limits.notes && notes.reduce((sum, note) => sum + note.chars, 0) <= limits.chars
    && assets.size <= limits.assets && data <= limits.data && pixels <= limits.pixels;
}

/** Volumes of whole blocks while they fit; a block too large for one volume continues in the next. */
export function volumes(notes: VolumeNote[], limits = VOLUME_LIMITS): VolumeNote[][] {
  const blocks: VolumeNote[][] = [];
  for (const note of notes) {
    if (blocks.length && blocks[blocks.length - 1][0].block === note.block) blocks[blocks.length - 1].push(note);
    else blocks.push([note]);
  }
  const result: VolumeNote[][] = [];
  let current: VolumeNote[] = [];
  const close = () => { if (current.length) result.push(current); current = []; };
  for (const block of blocks) {
    if (fits([...current, ...block], limits)) { current.push(...block); continue; }
    close();
    for (const note of block) {
      if (!fits([note], limits)) throw new Error(`«${note.path}» no cabe en un tomo: tiene demasiado texto o demasiadas imágenes. Divídela en varias notas.`);
      if (!fits([...current, note], limits)) close();
      current.push(note);
    }
  }
  close();
  return result;
}

const ROMAN: [number, string][] = [[10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]];

export function volumeTitle(title: string, number: number, total: number): string {
  if (total < 2) return title;
  let rest = number, roman = "";
  for (const [value, letters] of ROMAN) while (rest >= value) { roman += letters; rest -= value; }
  return `${title} · ${roman}`;
}

/** Width and height read from the image header, without decoding it. */
export function imageSize(bytes: Uint8Array): { width: number; height: number } | null {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const ascii = (start: number, length: number) => String.fromCharCode(...bytes.subarray(start, start + length));
  if (bytes.length >= 24 && bytes[0] === 0x89 && ascii(1, 3) === "PNG")
    return { width: view.getUint32(16), height: view.getUint32(20) };
  if (bytes.length >= 10 && ascii(0, 4) === "GIF8")
    return { width: view.getUint16(6, true), height: view.getUint16(8, true) };
  if (bytes.length >= 30 && ascii(0, 4) === "RIFF" && ascii(8, 4) === "WEBP") {
    const chunk = ascii(12, 4);
    if (chunk === "VP8 ") return { width: view.getUint16(26, true) & 0x3fff, height: view.getUint16(28, true) & 0x3fff };
    if (chunk === "VP8L") {
      const bits = view.getUint32(21, true);
      return { width: (bits & 0x3fff) + 1, height: ((bits >>> 14) & 0x3fff) + 1 };
    }
    if (chunk === "VP8X")
      return { width: (view.getUint32(24, true) & 0xffffff) + 1, height: (view.getUint32(27, true) & 0xffffff) + 1 };
    return null;
  }
  if (bytes.length >= 4 && bytes[0] === 0xff && bytes[1] === 0xd8) {
    let offset = 2;
    while (offset + 9 < bytes.length && bytes[offset] === 0xff) {
      const marker = bytes[offset + 1];
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker))
        return { width: view.getUint16(offset + 7), height: view.getUint16(offset + 5) };
      offset += 2 + view.getUint16(offset + 2);
    }
  }
  return null;
}

/** Pixels of a picture once the service narrows it to the reader's screen. Unknown sizes count as a full page. */
export function readingPixels(size: { width: number; height: number } | null): number {
  if (!size || !(size.width > 0 && size.height > 0)) return SCREEN_WIDTH * 2000;
  if (size.width <= SCREEN_WIDTH) return size.width * size.height;
  return SCREEN_WIDTH * Math.max(1, Math.round(size.height * SCREEN_WIDTH / size.width));
}

type Edition = { id: string; title: string; folder?: string | null; created_at: string; replaces?: string | null };

/** Nueva versión: for each title, the newest edition made from this folder that no other edition replaces yet.
 *  Titles carry the volume («· II») and the review edition («· Repaso»), so each new book finds its own. */
export function previousVersions(editions: Edition[], folder: string): Record<string, string> {
  const replaced = new Set(editions.map(e => e.replaces).filter(Boolean));
  const result: Record<string, string> = {};
  for (const edition of [...editions].sort((a, b) => b.created_at.localeCompare(a.created_at)))
    if (edition.folder === folder && !replaced.has(edition.id) && !(edition.title in result)) result[edition.title] = edition.id;
  return result;
}
