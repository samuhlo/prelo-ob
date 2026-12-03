// Receta de libro: which notes of a study folder make a book, in parts, topics and sections.
// Pure functions here; main.ts supplies the notes, their frontmatter and Obsidian's YAML parser.
import { folderOrder, isIndex } from "./notebook";

export const RECIPE_FILE = "libro.md";
/** Sections of a topic, always in this study order. */
export const TOPIC_KINDS = ["resumen", "autoevaluacion", "entender", "practicas", "consultar"] as const;
/** Sections of the final review part. */
export const REVIEW_KINDS = ["chuleta", "glosario", "simulacro"] as const;
export type SectionKind = typeof TOPIC_KINDS[number] | typeof REVIEW_KINDS[number];
export const SECTION_LABELS: Record<SectionKind, string> = {
  resumen: "Resumen para el examen", autoevaluacion: "Autoevaluación", entender: "Para entender la práctica",
  practicas: "Prácticas y entregas", consultar: "Para consultar", chuleta: "Chuleta final", glosario: "Glosario", simulacro: "Simulacro final",
};

export type NoteInfo = { path: string; frontmatter: Record<string, unknown> };
export type BookSection = { kind: SectionKind; detail: string; paths: string[] };
export type BookTopic = { title: string; subtitle: string; sections: BookSection[] };
export type BookPart = { title: string; finalReview: boolean; topics: BookTopic[] };
export type BookPlan = {
  mode: "recipe" | "auto"; title: string; code: string; motto: string; color: string;
  /** The review edition carries only summaries, self-assessment and the final review. */
  edition?: "full" | "review";
  parts: BookPart[]; warnings: string[];
  /** Notes of the folder the recipe leaves out. */
  left: string[];
};

type Filter = Record<string, unknown>;
// Internal defaults select with a predicate; a recipe writes patterns and filters.
type Selector = string | Filter | ((note: NoteInfo) => boolean);
type Group = { detail: string; selectors: Selector[] };
type TopicSpec = { title: string; subtitle: string; number?: string; sections: Partial<Record<SectionKind, Group[]>> };
export type Recipe = {
  title: string; code: string; motto: string; color: string;
  parts: { title: string; topics: TopicSpec[] }[];
  /** false: no final review; undefined: chuleta, glosario and simulacro found in the folder. */
  review: false | Partial<Record<SectionKind, Group[]>> | undefined;
};

const BLOCK = /^(`{3,}|~{3,})[ \t]*prelo-libro[ \t]*\r?\n([\s\S]*?)\r?\n\1[ \t]*$/m;

/** The text of the note's prelo-libro block, or null when it has none. */
export function recipeSource(markdown: string): string | null {
  return BLOCK.exec(markdown)?.[2] ?? null;
}

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null && !Array.isArray(value);

function text(value: unknown, where: string, required = false): string {
  if (value === undefined || value === null || value === "") {
    if (required) throw new Error(`Falta «titulo» en ${where}.`);
    return "";
  }
  if (typeof value !== "string" && typeof value !== "number") throw new Error(`${where}: se esperaba un texto.`);
  return String(value).trim();
}

function known(value: Record<string, unknown>, allowed: string[], where: string) {
  const unknown = Object.keys(value).find(key => !allowed.includes(key));
  if (unknown) throw new Error(`${where}: no se reconoce «${unknown}». Claves admitidas: ${allowed.join(", ")}.`);
}

function selectors(value: unknown, where: string): Selector[] {
  const list = Array.isArray(value) ? value : [value];
  return list.map(item => {
    if (typeof item === "string" && item.trim()) return item.trim();
    if (isObject(item) && Object.keys(item).length) return item;
    throw new Error(`${where}: cada entrada es un patrón de ruta o un filtro de propiedades.`);
  });
}

/** `[...]`, `"patrón"` or `{detalle: [...]}` for one section key. */
function groups(value: unknown, where: string): Group[] {
  if (isObject(value) && !Array.isArray(value) && Object.values(value).every(v => Array.isArray(v) || typeof v === "string"))
    return Object.entries(value).map(([detail, list]) => ({ detail: detail.trim(), selectors: selectors(list, where) }));
  if (Array.isArray(value) && !value.length) return [{ detail: "", selectors: [] }];
  return [{ detail: "", selectors: selectors(value, where) }];
}

export function parseRecipe(source: string, parseYaml: (text: string) => unknown): Recipe {
  let raw: unknown;
  try { raw = parseYaml(source); } catch { throw new Error("La receta no es YAML válido. Revisa sangrías y comillas."); }
  if (!isObject(raw) || !Array.isArray(raw.partes)) throw new Error("La receta necesita una lista «partes».");
  known(raw, ["titulo", "codigo", "lema", "color", "partes", "repaso_final"], "La receta");
  if (!raw.partes.length) throw new Error("La receta necesita al menos una parte.");
  const color = text(raw.color, "color");
  if (color && !/^#[0-9a-f]{6}$/i.test(color)) throw new Error("«color» debe ser un color como #d97706.");
  const parts = raw.partes.map((part, p) => {
    const where = `la parte ${p + 1}`;
    if (!isObject(part) || !Array.isArray(part.temas) || !part.temas.length) throw new Error(`Falta la lista «temas» en ${where}.`);
    known(part, ["titulo", "temas"], `En ${where}`);
    return {
      title: text(part.titulo, where, true),
      topics: part.temas.map((topic, t) => {
        const at = `el tema ${t + 1} de ${where}`;
        if (!isObject(topic)) throw new Error(`Revisa ${at}.`);
        known(topic, ["titulo", "subtitulo", "numero", ...TOPIC_KINDS], `En ${at}`);
        const sections: TopicSpec["sections"] = {};
        for (const kind of TOPIC_KINDS) if (topic[kind] !== undefined) sections[kind] = groups(topic[kind], `${at}, «${kind}»`);
        return { title: text(topic.titulo, at, true), subtitle: text(topic.subtitulo, at), number: text(topic.numero, at) || undefined, sections };
      }),
    };
  });
  let review: Recipe["review"];
  if (raw.repaso_final === false) review = false;
  else if (raw.repaso_final !== undefined && raw.repaso_final !== null) {
    if (!isObject(raw.repaso_final)) throw new Error("«repaso_final» es false o una lista de secciones.");
    known(raw.repaso_final, [...REVIEW_KINDS], "En «repaso_final»");
    review = {};
    for (const kind of REVIEW_KINDS) if (raw.repaso_final[kind] !== undefined) review[kind] = groups(raw.repaso_final[kind], `«repaso_final», «${kind}»`);
  }
  return { title: text(raw.titulo, "titulo"), code: text(raw.codigo, "codigo"), motto: text(raw.lema, "lema"), color, parts, review };
}

/** Accents, case, underscores and spacing do not distinguish frontmatter values. */
function plain(value: unknown): string {
  const result = String(value).normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[_\s]+/g, " ").trim();
  return /^\d+$/.test(result) ? String(Number(result)) : result;
}

function globRegex(pattern: string): RegExp {
  let source = "";
  for (let i = 0; i < pattern.length; i++) {
    const c = pattern[i];
    if (c === "*" && pattern[i + 1] === "*") {
      source += pattern[i + 2] === "/" ? "(?:.*/)?" : ".*";
      i += pattern[i + 2] === "/" ? 2 : 1;
    } else if (c === "*") source += "[^/]*";
    else if (c === "?") source += "[^/]";
    else if (c === "[" && pattern.indexOf("]", i + 2) > 0) {
      const end = pattern.indexOf("]", i + 2);
      const body = pattern.slice(i + 1, end).replace(/\\/g, "\\\\");
      source += "[" + (body.startsWith("!") ? "^" + body.slice(1) : body) + "]";
      i = end;
    } else source += c.replace(/[.+^${}()|\\/\]]/g, "\\$&");
  }
  return new RegExp("^" + source + "$", "u");
}

function matches(selector: Selector, note: NoteInfo, unit: string): boolean {
  if (typeof selector === "function") return selector(note);
  if (typeof selector === "string") {
    const relative = (unit ? note.path.slice(unit.length + 1) : note.path).normalize("NFC");
    return globRegex(selector.normalize("NFC")).test(relative);
  }
  return Object.entries(selector).every(([key, wanted]) => {
    const value = note.frontmatter[key];
    const have = (Array.isArray(value) ? value : [value]).filter(v => v !== undefined && v !== null).map(plain);
    return (Array.isArray(wanted) ? wanted : [wanted]).some(w => have.includes(plain(w)));
  });
}

/** What a note is for, from its frontmatter (tipo, material) and its path. */
export function kindOf(note: NoteInfo): SectionKind {
  const tipo = plain(note.frontmatter.tipo ?? ""), material = plain(note.frontmatter.material ?? ""), path = plain(note.path);
  if (material.includes("chuleta")) return "chuleta";
  if (material.includes("glosario") || /(^|\/)glosario[^/]*$/.test(path)) return "glosario";
  if (material.includes("simulacro") || path.includes("simulacro")) return "simulacro";
  if (/sencilla|facil/.test(material) || path.includes("explicado facil")) return "entender";
  if (tipo === "resumen") return "resumen";
  if (/cuestionario|examen|autoevaluacion/.test(material) || path.includes("/examenes/")) return "autoevaluacion";
  if (/practica|guia|entrega|laboratorio/.test(`${tipo} ${material}`) || tipo === "ejercicio") return "practicas";
  return "consultar";
}

const topicNumber = (note: NoteInfo): string => {
  const value = plain(note.frontmatter.tema_numero ?? "");
  return /^\d+$/.test(value) ? value : "";
};

const candidates = (notes: NoteInfo[]) =>
  notes.filter(n => !isIndex(n.path) && n.path.split("/").pop()?.toLowerCase() !== RECIPE_FILE).sort((a, b) => folderOrder(a.path, b.path));

export function recipeBook(recipe: Recipe, unit: string, notes: NoteInfo[]): BookPlan {
  const pool = candidates(notes), used = new Set<string>(), warnings: string[] = [];
  const pick = (selectorsOf: Selector[], where: string): string[] => {
    const found: string[] = [];
    for (const selector of selectorsOf) for (const note of pool) {
      if (!matches(selector, note, unit) || found.includes(note.path)) continue;
      if (used.has(note.path)) { warnings.push(`«${note.path}» ya está en otra sección; se queda en la primera (${where}).`); continue; }
      used.add(note.path);
      found.push(note.path);
    }
    return found;
  };
  const sections = (specs: Partial<Record<SectionKind, Group[]>>, kinds: readonly SectionKind[], where: string, defaults: Partial<Record<SectionKind, Group[]>> = {}) =>
    kinds.flatMap(kind => (specs[kind] ?? defaults[kind] ?? []).flatMap(group => {
      const label = `${where} · ${SECTION_LABELS[kind]}${group.detail ? " · " + group.detail : ""}`;
      const paths = pick(group.selectors, label);
      if (!paths.length && specs[kind]) warnings.push(`Sección vacía: ${label}.`);
      return paths.length ? [{ kind, detail: group.detail, paths }] : [];
    }));
  const parts: BookPart[] = recipe.parts.map(part => ({
    title: part.title, finalReview: false,
    topics: part.topics.flatMap(topic => {
      // The default summary is the topic's own: a simple explanation or a cheat sheet is not one.
      const own = (note: NoteInfo) => kindOf(note) === "resumen" && topicNumber(note) === plain(topic.number);
      const defaults = topic.number ? { resumen: [{ detail: "", selectors: [own] }] } : {};
      const found = sections(topic.sections, TOPIC_KINDS, topic.title, defaults);
      if (!found.length) warnings.push(`El tema «${topic.title}» no tiene notas; no se incluye.`);
      return found.length ? [{ title: topic.title, subtitle: topic.subtitle, sections: found }] : [];
    }),
  })).filter(part => part.topics.length);
  if (recipe.review !== false) {
    const byKind = (kind: SectionKind): Group[] => [{ detail: "", selectors: [(note: NoteInfo) => kindOf(note) === kind] }];
    const defaults = recipe.review === undefined ? Object.fromEntries(REVIEW_KINDS.map(kind => [kind, byKind(kind)])) : {};
    const found = sections(recipe.review ?? {}, REVIEW_KINDS, "Repaso final", defaults);
    if (found.length) parts.push(finalReview(found));
  }
  if (!parts.length) throw new Error("La receta no encuentra ninguna nota en la carpeta. Revisa los patrones.");
  const title = recipe.title || unit.split("/").pop() || "Cuaderno de estudio";
  return { mode: "recipe", title, code: recipe.code, motto: recipe.motto, color: recipe.color, parts, warnings,
    left: pool.filter(n => !used.has(n.path)).map(n => n.path) };
}

const finalReview = (sections: BookSection[]): BookPart => ({
  title: "Repaso final", finalReview: true,
  topics: [{ title: "Repaso final", subtitle: "Chuleta, glosario y simulacro", sections }],
});

/** Without a recipe: one topic per tema_numero, sections by kind, the final review last.
 *  null when no note has a tema_numero: the folder is then read block by block. */
export function autoBook(unit: string, notes: NoteInfo[], titleOf: (path: string) => string): BookPlan | null {
  const pool = candidates(notes);
  if (!pool.some(note => topicNumber(note))) return null;
  const topics = new Map<string, NoteInfo[]>(), review: NoteInfo[] = [], others: NoteInfo[] = [];
  for (const note of pool) {
    const kind = kindOf(note), number = topicNumber(note);
    if ((REVIEW_KINDS as readonly string[]).includes(kind)) review.push(note);
    else if (number) topics.set(number, [...topics.get(number) ?? [], note]);
    else others.push(note);
  }
  const bySection = (list: NoteInfo[], kinds: readonly SectionKind[]): BookSection[] =>
    kinds.map(kind => ({ kind, detail: "", paths: list.filter(n => kindOf(n) === kind).map(n => n.path) })).filter(s => s.paths.length);
  const warnings: string[] = [];
  const built: BookTopic[] = [...topics.entries()].sort(([a], [b]) => Number(a) - Number(b)).map(([number, list]) => {
    const summary = list.find(n => kindOf(n) === "resumen");
    const title = summary ? titleOf(summary.path).replace(/^tema\s*\d+\s*[·:.\-–—]\s*/i, "").trim() : "";
    return { title: title || `Tema ${number}`, subtitle: "", sections: bySection(list, TOPIC_KINDS) };
  });
  if (others.length) {
    built.push({ title: "Otros materiales", subtitle: "Notas sin tema", sections: bySection(others, TOPIC_KINDS) });
    warnings.push(`${others.length} ${others.length === 1 ? "nota no tiene" : "notas no tienen"} tema_numero: van a «Otros materiales». Una receta (${RECIPE_FILE}) las ordena por temas.`);
  }
  const parts: BookPart[] = [{ title: "Temas", finalReview: false, topics: built }];
  const closing = bySection(review, REVIEW_KINDS);
  if (closing.length) parts.push(finalReview(closing));
  return { mode: "auto", title: unit.split("/").pop() || "Cuaderno de estudio", code: "", motto: "", color: "", parts, warnings, left: [] };
}

/** Every note of the book, in reading order. */
export function bookPaths(book: BookPlan): string[] {
  return book.parts.flatMap(part => part.topics.flatMap(topic => topic.sections.flatMap(section => section.paths)));
}

/** The book without the notes taken out of the selection; empty sections, topics and parts go too. */
export function keepOnly(book: BookPlan, keep: Set<string>): BookPlan {
  const parts = book.parts.map(part => ({
    ...part,
    topics: part.topics.map(topic => ({
      ...topic, sections: topic.sections.map(section => ({ ...section, paths: section.paths.filter(path => keep.has(path)) })).filter(s => s.paths.length),
    })).filter(topic => topic.sections.length),
  })).filter(part => part.topics.length);
  return { ...book, parts };
}

/** One key per topic: a volume holds whole topics while they fit. */
export function topicKeys(book: BookPlan): Map<string, string> {
  const keys = new Map<string, string>();
  book.parts.forEach((part, p) => part.topics.forEach((topic, t) => {
    for (const section of topic.sections) for (const path of section.paths) keys.set(path, `${p}.${t}`);
  }));
  return keys;
}

export type BookRequest = {
  code: string; motto: string; color: string; edition: "full" | "review";
  parts: { title: string; final_review: boolean; topics: { title: string; subtitle: string;
    sections: { kind: SectionKind; detail: string; source_ids: string[] }[] }[] }[];
};

/** The `book` field of one volume's request: its notes, by their service ids, in the book's order. */
export function bookRequest(book: BookPlan, volume: Set<string>, idOf: (path: string) => string): BookRequest {
  const own = keepOnly(book, volume);
  return {
    code: book.code, motto: book.motto, color: book.color, edition: book.edition ?? "full",
    parts: own.parts.map(part => ({
      title: part.title, final_review: part.finalReview,
      topics: part.topics.map(topic => ({
        title: topic.title, subtitle: topic.subtitle,
        sections: topic.sections.map(section => ({ kind: section.kind, detail: section.detail, source_ids: section.paths.map(idOf) })),
      })),
    })),
  };
}

/** Edición de repaso: each topic's summary and self-assessment, and the whole final review.
 *  null when no topic has either: the review would only repeat the final part. */
export function reviewBook(book: BookPlan): BookPlan | null {
  const parts = book.parts.map(part => part.finalReview ? part : {
    ...part,
    topics: part.topics.map(topic => ({ ...topic, sections: topic.sections.filter(s => s.kind === "resumen" || s.kind === "autoevaluacion") }))
      .filter(topic => topic.sections.length),
  }).filter(part => part.topics.length);
  if (!parts.some(part => !part.finalReview)) return null;
  return { ...book, title: `${book.title} · Repaso`, edition: "review", parts };
}
