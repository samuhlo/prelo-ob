import test from "node:test";
import assert from "node:assert/strict";
import { autoBook, bookPaths, bookRequest, keepOnly, parseRecipe, recipeBook, recipeSource, reviewBook, topicKeys, NoteInfo } from "../src/recipe";

const UNIT = "Máster/MP5161";
const at = (path: string) => `${UNIT}/${path}`;
// JSON is valid YAML: the tests do not need Obsidian's parser.
const yaml = (text: string) => JSON.parse(text);
const note = (path: string, frontmatter: Record<string, unknown> = {}): NoteInfo => ({ path: at(path), frontmatter });
const titleOf = (path: string) => path.split("/").pop()!.replace(/\.md$/, "");

const VAULT: NoteInfo[] = [
  note("index.md"), note("libro.md"),
  note("04_Resumenes/tema_01_linux.md", { tipo: "resumen", material: "resumen de tema", tema_numero: 1 }),
  note("04_Resumenes/tema_02_ec2.md", { tipo: "resumen", material: "resumen de tema", tema_numero: "2" }),
  note("04_Resumenes/chuleta_final.md", { tipo: "resumen", material: "chuleta final" }),
  note("04_Resumenes/explicado_facil/facil_01_kvm.md", { tipo: "resumen", material: "explicación sencilla", tema_numero: 1 }),
  note("01_Teoria/Apuntes_Linux/Apuntes_10_extra.md", { tipo: "apunte", material: "teoria" }),
  note("01_Teoria/Apuntes_Linux/Apuntes_2_usuarios.md", { tipo: "apunte", material: "teoria" }),
  note("01_Teoria/Apuntes_Linux/Apuntes_1_terminal.md", { tipo: "apunte", material: "teoria" }),
  note("01_Teoria/Apuntes_Linux/sub/Apuntes_1_anexo.md", { tipo: "apunte", material: "teoria" }),
  note("01_Teoria/Complementos/01 Videos EC2.md", { tipo: "apunte", material: "teoria", unidad_didactica: "UD02" }),
  note("01_Teoria/Complementos/02 PDF EC2.md", { tipo: "apunte", material: "teoria", unidad_didactica: "UD02" }),
  note("02_Ejercicios/examenes/UD02/01 Cuestionario EC2.md", { tipo: "ejercicio", material: "cuestionario resuelto", unidad_didactica: "UD02" }),
  note("02_Ejercicios/examenes/99_Simulacro/Simulacro.md", { tipo: "ejercicio", material: "simulacro" }),
  note("03_Practicas/KVM/Preparacion.md", { tipo: "practica", material: "guia de laboratorio" }),
  note("00_Pendiente/borrador.md", { tipo: "apunte" }),
];

const RECIPE = `# Libro de MP5161

Texto libre alrededor de la receta.

\`\`\`prelo-libro
{"titulo": "Recursos de computación en la nube", "codigo": "MP5161", "lema": "Linux y EC2", "color": "#d97706",
 "partes": [
  {"titulo": "Linux para la nube", "temas": [
    {"titulo": "Linux: terminal", "subtitulo": "Apuntes 1 y 2", "numero": 1,
     "consultar": ["01_Teoria/Apuntes_Linux/Apuntes_*"],
     "practicas": ["03_Practicas/KVM/Preparacion*"],
     "entender": ["04_Resumenes/explicado_facil/facil_01_*"],
     "autoevaluacion": []}
  ]},
  {"titulo": "Cómputo en AWS", "temas": [
    {"titulo": "EC2", "numero": 2,
     "autoevaluacion": [{"unidad_didactica": "UD02", "material": "cuestionario resuelto"}],
     "consultar": {"vídeos": ["01_Teoria/Complementos/01 *"], "PDF": ["01_Teoria/Complementos/0[2-9] *", "01_Teoria/Apuntes_Linux/Apuntes_1_*"]}}
  ]}
 ]}
\`\`\`
`;

test("the recipe is the prelo-libro block of a note; other notes have none", () => {
  assert.match(recipeSource(RECIPE) ?? "", /^\{"titulo"/);
  assert.equal(recipeSource("# Nota\n\n```yaml\nx: 1\n```\n"), null);
});

test("a recipe builds parts, topics and sections in Prelo's fixed order, with the final review from the vault", () => {
  const book = recipeBook(parseRecipe(recipeSource(RECIPE)!, yaml), UNIT, VAULT);
  assert.equal(book.mode, "recipe");
  assert.deepEqual([book.title, book.code, book.motto, book.color], ["Recursos de computación en la nube", "MP5161", "Linux y EC2", "#d97706"]);
  assert.deepEqual(book.parts.map(p => [p.title, p.finalReview, p.topics.map(t => t.title)]),
    [["Linux para la nube", false, ["Linux: terminal"]], ["Cómputo en AWS", false, ["EC2"]], ["Repaso final", true, ["Repaso final"]]]);
  const [linux] = book.parts[0].topics;
  assert.equal(linux.subtitle, "Apuntes 1 y 2");
  // Written in any order, sections follow the study order; the summary comes from tema_numero.
  assert.deepEqual(linux.sections.map(s => [s.kind, s.paths]), [
    ["resumen", [at("04_Resumenes/tema_01_linux.md")]],
    ["entender", [at("04_Resumenes/explicado_facil/facil_01_kvm.md")]],
    ["practicas", [at("03_Practicas/KVM/Preparacion.md")]],
    // `*` stays inside its folder and numbers sort naturally.
    ["consultar", [at("01_Teoria/Apuntes_Linux/Apuntes_1_terminal.md"), at("01_Teoria/Apuntes_Linux/Apuntes_2_usuarios.md"),
      at("01_Teoria/Apuntes_Linux/Apuntes_10_extra.md")]],
  ]);
  const [ec2] = book.parts[1].topics;
  assert.deepEqual(ec2.sections.map(s => [s.kind, s.detail, s.paths.length]), [
    ["resumen", "", 1], ["autoevaluacion", "", 1], ["consultar", "vídeos", 1], ["consultar", "PDF", 1]]);
  // A note already placed stays where it first appeared.
  assert.deepEqual(ec2.sections[3].paths, [at("01_Teoria/Complementos/02 PDF EC2.md")]);
  assert.deepEqual(book.parts[2].topics[0].sections.map(s => [s.kind, s.paths]), [
    ["chuleta", [at("04_Resumenes/chuleta_final.md")]],
    ["simulacro", [at("02_Ejercicios/examenes/99_Simulacro/Simulacro.md")]]]);
  assert.ok(book.warnings.some(w => w.includes("Linux: terminal") && w.includes("Autoevaluación")));
  assert.ok(book.warnings.some(w => w.includes("Apuntes_1_terminal")));
  assert.deepEqual(book.left, [at("00_Pendiente/borrador.md"), at("01_Teoria/Apuntes_Linux/sub/Apuntes_1_anexo.md")]);
  assert.ok(!bookPaths(book).some(path => /(index|libro)\.md$/.test(path)));
  assert.equal(new Set(bookPaths(book)).size, bookPaths(book).length);
});

test("a recipe can leave out the final review or choose its notes", () => {
  const without = parseRecipe(JSON.stringify({ partes: [{ titulo: "P", temas: [{ titulo: "T", numero: 1 }] }], repaso_final: false }), yaml);
  assert.deepEqual(recipeBook(without, UNIT, VAULT).parts.map(p => p.title), ["P"]);
  const chosen = parseRecipe(JSON.stringify({ partes: [{ titulo: "P", temas: [{ titulo: "T", numero: 1 }] }],
    repaso_final: { glosario: { "gallego-castellano": ["04_Resumenes/chuleta_*"] } } }), yaml);
  assert.deepEqual(recipeBook(chosen, UNIT, VAULT).parts[1].topics[0].sections.map(s => [s.kind, s.detail]), [["glosario", "gallego-castellano"]]);
});

test("a mistaken recipe says what is wrong", () => {
  assert.throws(() => parseRecipe("[1, 2]", yaml), /partes/);
  assert.throws(() => parseRecipe(JSON.stringify({ partes: [] }), yaml), /al menos una parte/);
  assert.throws(() => parseRecipe(JSON.stringify({ partes: [{ titulo: "P", temas: [{ titulo: "T", resumenes: ["x"] }] }] }), yaml),
    /«resumenes».*resumen, autoevaluacion, entender, practicas, consultar/);
  assert.throws(() => parseRecipe(JSON.stringify({ partes: [{ titulo: "P", temas: [{ titulo: "T", consultar: [3] }] }] }), yaml), /patrón/);
  assert.throws(() => parseRecipe("{", text => { throw new Error("bad"); }), /YAML/);
  assert.throws(() => recipeBook(parseRecipe(JSON.stringify({ partes: [{ titulo: "P", temas: [{ titulo: "T", consultar: ["nada/*"] }] }], repaso_final: false }), yaml), UNIT, VAULT),
    /ninguna nota/);
});

test("without a recipe, notes group by tema_numero and their kind decides the section", () => {
  const vault = [...VAULT,
    note("01_Teoria/Tema2/EC2 a fondo.md", { tipo: "apunte", material: "teoria", tema_numero: 2 }),
    note("03_Practicas/EC2/Entrega.md", { tipo: "entrega", material: "entrega", tema_numero: 2 }),
    note("02_Ejercicios/examenes/UD02/02 Test.md", { tipo: "ejercicio", material: "cuestionario resuelto", tema_numero: 2 })];
  const book = autoBook(UNIT, vault, titleOf)!;
  assert.equal(book.mode, "auto");
  assert.deepEqual(book.parts.map(p => [p.title, p.topics.map(t => t.title)]),
    [["Temas", ["tema_01_linux", "tema_02_ec2", "Otros materiales"]], ["Repaso final", ["Repaso final"]]]);
  assert.deepEqual(book.parts[0].topics[1].sections.map(s => [s.kind, s.paths.map(titleOf)]), [
    ["resumen", ["tema_02_ec2"]], ["autoevaluacion", ["02 Test"]], ["practicas", ["Entrega"]], ["consultar", ["EC2 a fondo"]]]);
  assert.deepEqual(book.parts[0].topics[0].sections.map(s => s.kind), ["resumen", "entender"]);
  const others = book.parts[0].topics[2].sections;
  assert.deepEqual(others.map(s => s.kind), ["autoevaluacion", "practicas", "consultar"]);
  assert.ok(book.warnings.some(w => w.includes("tema_numero")));
  assert.deepEqual(book.parts[1].topics[0].sections.map(s => s.kind), ["chuleta", "simulacro"]);
  assert.equal(autoBook(UNIT, [note("a.md", { tipo: "apunte" })], titleOf), null);
});

test("a book keeps only the notes still selected, and each volume sends only its own topics", () => {
  const book = recipeBook(parseRecipe(recipeSource(RECIPE)!, yaml), UNIT, VAULT);
  const kept = keepOnly(book, new Set(bookPaths(book).filter(path => !path.includes("Preparacion") && !path.includes("Complementos/01"))));
  assert.deepEqual(kept.parts[0].topics[0].sections.map(s => s.kind), ["resumen", "entender", "consultar"]);
  assert.deepEqual(kept.parts[1].topics[0].sections.map(s => s.detail), ["", "", "PDF"]);
  const only = keepOnly(book, new Set([at("04_Resumenes/chuleta_final.md")]));
  assert.deepEqual(only.parts.map(p => p.title), ["Repaso final"]);
  const id = (path: string) => "id_" + titleOf(path).replace(/\W/g, "");
  const first = bookPaths(book).slice(0, 6);
  const request = bookRequest(book, new Set(first), id);
  assert.deepEqual(request.parts.map(p => [p.title, p.final_review, p.topics.map(t => t.title)]), [["Linux para la nube", false, ["Linux: terminal"]]]);
  assert.equal(request.parts[0].topics[0].sections[0].source_ids[0], "id_tema_01_linux");
  assert.deepEqual(request.parts[0].topics.flatMap(t => t.sections.flatMap(s => s.source_ids)), first.map(id));
  assert.deepEqual([request.code, request.motto, request.color, request.edition], ["MP5161", "Linux y EC2", "#d97706", "full"]);
  assert.equal(topicKeys(book).get(first[0]), topicKeys(book).get(first[5]));
  assert.notEqual(topicKeys(book).get(first[0]), topicKeys(book).get(bookPaths(book)[6]));
});

test("the review edition keeps each topic's summary and self-assessment, and the whole final review", () => {
  const book = recipeBook(parseRecipe(recipeSource(RECIPE)!, yaml), UNIT, VAULT);
  const review = reviewBook(book)!;
  assert.equal(review.title, "Recursos de computación en la nube · Repaso");
  assert.equal(review.edition, "review");
  assert.deepEqual(review.parts.map(p => [p.title, p.topics.map(t => [t.title, t.sections.map(s => s.kind)])]), [
    ["Linux para la nube", [["Linux: terminal", ["resumen"]]]],
    ["Cómputo en AWS", [["EC2", ["resumen", "autoevaluacion"]]]],
    ["Repaso final", [["Repaso final", ["chuleta", "simulacro"]]]]]);
  assert.equal(bookRequest(review, new Set(bookPaths(review)), path => path).edition, "review");
  const onlyNotes = keepOnly(book, new Set(book.parts[0].topics[0].sections.filter(s => s.kind === "consultar").flatMap(s => s.paths)));
  assert.equal(reviewBook(onlyNotes), null);
});
