import test from "node:test";
import assert from "node:assert/strict";
import { blockOf, blockTitle, imageSize, notebookLimits, previousVersions, readingPixels, studyOrder, studyRoute, volumes, volumeTitle, VolumeNote } from "../src/notebook";

const UNIT = "Máster/MP5161";
const at = (path: string) => `${UNIT}/${path}`;

test("blocks are the unit's first folders, named without their numbering", () => {
  assert.equal(blockTitle("01_Teoria"), "Teoria");
  assert.equal(blockTitle("04_Resumenes"), "Resumenes");
  assert.equal(blockTitle("1.2 - Redes y VLAN"), "Redes y VLAN");
  assert.equal(blockTitle("2026"), "2026");
  assert.equal(blockOf(at("01_Teoria/01_FP/Apuntes_Linux/Apuntes_1.md"), UNIT), "Teoria");
  assert.equal(blockOf(at("Presentación.md"), UNIT), "");
});

test("the study route reads linked indexes where they are linked and stays inside the unit", () => {
  const links: Record<string, string[]> = {
    [at("index.md")]: ["Máster/index.md", at("04_Resumenes/tema_01.md"), at("01_Teoria/index.md"), at("04_Resumenes/tema_01.md"), at("02_Ejercicios/A1.md")],
    [at("01_Teoria/index.md")]: [at("01_Teoria/Bash.md"), at("index.md"), at("01_Teoria/Apuntes_1.md")],
  };
  const route = studyRoute(at("index.md"), path => links[path] ?? [], path => path.startsWith(UNIT + "/"));
  assert.deepEqual(route, [at("04_Resumenes/tema_01.md"), at("01_Teoria/Bash.md"), at("01_Teoria/Apuntes_1.md"), at("02_Ejercicios/A1.md")]);
});

test("with a route, blocks and notes follow it; notes off the route close their block", () => {
  const paths = [at("index.md"), at("01_Teoria/index.md"), at("01_Teoria/Apuntes_2.md"), at("01_Teoria/Apuntes_1.md"),
    at("01_Teoria/Bash.md"), at("04_Resumenes/tema_02.md"), at("04_Resumenes/tema_01.md"), at("03_Practicas/KVM.md")];
  const route = [at("04_Resumenes/tema_01.md"), at("01_Teoria/Bash.md"), at("01_Teoria/Apuntes_1.md")];
  assert.deepEqual(studyOrder(paths, UNIT, route), [
    at("04_Resumenes/tema_01.md"), at("04_Resumenes/tema_02.md"),
    at("01_Teoria/Bash.md"), at("01_Teoria/Apuntes_1.md"), at("01_Teoria/Apuntes_2.md"),
    at("03_Practicas/KVM.md")]);
});

test("without a route, numbered folders and names sort naturally, a folder's notes before its subfolders", () => {
  const paths = [at("10_Extra/a.md"), at("02_Ejercicios/sub/z.md"), at("02_Ejercicios/b.md"), at("01_Teoria/Apuntes_10.md"),
    at("01_Teoria/Apuntes_9.md"), at("Introducción.md"), at("index.md")];
  assert.deepEqual(studyOrder(paths, UNIT), [at("Introducción.md"),
    at("01_Teoria/Apuntes_9.md"), at("01_Teoria/Apuntes_10.md"), at("02_Ejercicios/b.md"), at("02_Ejercicios/sub/z.md"),
    at("10_Extra/a.md")]);
});

const note = (path: string, block: string, chars: number, assets: VolumeNote["assets"] = []): VolumeNote => ({ path, block, chars, assets });

// With AI the notebook keeps the editorial limit of 600.000 characters per volume.
const withAI = notebookLimits(true);

test("a unit within the limits is one volume", () => {
  const notes = [note("a", "A", 300_000), note("b", "B", 290_000)];
  assert.deepEqual(volumes(notes, withAI).map(v => v.map(n => n.path)), [["a", "b"]]);
  // Without AI, only what a request carries bounds it: a whole subject fits in one volume.
  assert.equal(volumes([note("a", "A", 1_500_000), note("b", "B", 1_400_000)]).length, 1);
});

test("volumes hold whole blocks, and a block too large for one continues in the next", () => {
  const notes = [note("a1", "A", 250_000), note("a2", "A", 250_000), note("b1", "B", 200_000),
    note("c1", "C", 400_000), note("c2", "C", 400_000), note("d1", "D", 100_000)];
  assert.deepEqual(volumes(notes, withAI).map(v => v.map(n => n.path)), [["a1", "a2"], ["b1"], ["c1"], ["c2", "d1"]]);
  assert.throws(() => volumes([note("x", "X", 700_000)], withAI), /no cabe en un tomo/);
});

test("pictures count once per volume, by weight and by pixels at the reader's width", () => {
  const shared = { id: "s", data: 20_000_000, pixels: 1_000_000 };
  const heavy = { id: "h", data: 20_000_000, pixels: 1_000_000 };
  assert.equal(volumes([note("a", "A", 10, [shared]), note("b", "B", 10, [shared])]).length, 1);
  assert.equal(volumes([note("a", "A", 10, [shared]), note("b", "B", 10, [heavy])]).length, 2);
  const tall = (id: string) => ({ id, data: 1, pixels: 220_000_000 });
  assert.equal(volumes([note("a", "A", 10, [tall("x")]), note("b", "A", 10, [tall("y")])]).length, 2);
  // A subject with more than a hundred notes stays whole: the reference notebooks reach 111.
  assert.equal(volumes(Array.from({ length: 150 }, (_, i) => note(`n${i}`, "A", 10))).length, 1);
  assert.equal(volumes(Array.from({ length: 450 }, (_, i) => note(`n${i}`, "A", 10))).length, 2);
  assert.deepEqual([withAI.chars, notebookLimits(false).chars], [600_000, 3_000_000]);
});

test("volume titles number with roman numerals only when there are several", () => {
  assert.equal(volumeTitle("MP5161", 1, 1), "MP5161");
  assert.equal(volumeTitle("MP5161", 2, 3), "MP5161 · II");
  assert.equal(volumeTitle("MP5161", 4, 4), "MP5161 · IV");
});

const bytes = (base64: string) => new Uint8Array(Buffer.from(base64, "base64"));

test("image sizes are read from their headers", () => {
  assert.deepEqual(imageSize(bytes("iVBORw0KGgoAAAANSUhEUgAAC7gAAAAUCAIAAACSrudBAAABAUlEQVR4nO3aMRHAIADAQMrI3Ln+ZeIC7pp/BRGQZ73fAAAAAAAAAACAv5u3AwAAAAAAAAAA4ASjDAAAAAAAAAAACUYZAAAAAAAAAAASjDIAAAAAAAAAACQYZQAAAAAAAAAASDDKAAAAAAAAAACQYJQBAAAAAAAAACDBKAMAAAAAAAAAQIJRBgAAAAAAAACABKMMAAAAAAAAAAAJRhkAAAAAAAAAABKMMgAAAAAAAAAAJBhlAAAAAAAAAABIMMoAAAAAAAAAAJBglAEAAAAAAAAAIMEoAwAAAAAAAABAglEGAAAAAAAAAIAEowwAAAAAAAAAAAlGGQAAAAAAAAAARsEGi+oAZD9pXaMAAAAASUVORK5CYII=")), { width: 3000, height: 20 });
  assert.deepEqual(imageSize(bytes("R0lGODdhEQAJAIEAAAoUHgAAAAAAAAAAACwAAAAAEQAJAAAIFgABCBxIsKDBgwgTKlzIsKHDhxAjBgQAOw==")), { width: 17, height: 9 });
  assert.deepEqual(imageSize(bytes("UklGRmQAAABXRUJQVlA4IFgAAABQBwCdASqAAh4APm02mUmkIyKhIGgAgA2JaW7hdUAAO6HVUmyYh1VJsmIdVSbJiHVVxlBDVUmyYh1VJsmIdVSbJiDAAP7/kL77ZO9L/cn4gAgBNaYAAAAA")), { width: 640, height: 30 });
  assert.deepEqual(imageSize(bytes("UklGRiQAAABXRUJQVlA4TBcAAAAvFIUBAAdQiirUo/9hABLC//1SRP/TOQA=")), { width: 1301, height: 7 });
  assert.deepEqual(imageSize(bytes("UklGRoQAAABXRUJQVlA4WAoAAAAQAAAAgwMACwAAQUxQSBEAAAABB1DAiAgDkBD+75ci+p8qBQBWUDggTAAAABAGAJ0BKoQDDAA+bTaZSaQjIqEgiACADYlpbuF0kABPbYi8QVHPbEXiCo57Yi8QVHPbEXiCo57WgAD+/3I6u2TvS/3J+IAIAAAAAAA=")), { width: 900, height: 12 });
  // JPEG: an APP0 segment, then the frame header with height 40 and width 2000.
  const jpeg = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0x00, 0x04, 0x00, 0x00, 0xff, 0xc0, 0x00, 0x0b, 0x08, 0x00, 0x28, 0x07, 0xd0, 0x03, 0x01, 0x22, 0x00]);
  assert.deepEqual(imageSize(jpeg), { width: 2000, height: 40 });
  assert.equal(imageSize(new Uint8Array([1, 2, 3])), null);
});

test("pictures count at the reader's width", () => {
  assert.equal(readingPixels({ width: 2528, height: 1000 }), 1264 * 500);
  assert.equal(readingPixels({ width: 800, height: 400 }), 320_000);
  assert.equal(readingPixels(null), 1264 * 2000);
});

test("a new version replaces, by title, the newest edition of the folder that nothing replaced yet", () => {
  const pubs = [
    { id: "n2", title: "Redes", folder: "Máster/Redes", created_at: "2026-12-03T10:00:00Z", replaces: "n1" },
    { id: "n1", title: "Redes", folder: "Máster/Redes", created_at: "2026-11-01T10:00:00Z" },
    { id: "r1", title: "Redes · Repaso", folder: "Máster/Redes", created_at: "2026-11-01T10:00:00Z" },
    { id: "o1", title: "Redes", folder: "Otra", created_at: "2026-12-04T10:00:00Z" },
    { id: "m1", title: "Revista", created_at: "2026-12-04T10:00:00Z" },
  ];
  assert.deepEqual(previousVersions(pubs, "Máster/Redes"), { "Redes": "n2", "Redes · Repaso": "r1" });
  assert.deepEqual(previousVersions(pubs, "Nada"), {});
});
