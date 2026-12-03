import test from "node:test";
import assert from "node:assert/strict";
import { deliveryState, isEditionFile } from "../src/delivery";

test("a copied edition is not reported as on the reader until the Kobo imports it", () => {
  assert.match(deliveryState({ delivery: "sent" }).text, /aparecerá al desconectar/);
  assert.match(deliveryState({ delivery: "sent", on_kobo: "copied" }).text, /aparecerá al desconectar/);
  assert.equal(deliveryState({ delivery: "sent", on_kobo: "imported", percent_read: 35 }).text, "En tu Kobo · 35 % leído");
  assert.equal(deliveryState({ delivery: "sent", on_kobo: "not_imported" }).tone, "is-warning");
  assert.ok(deliveryState({ delivery: "sent", on_kobo: "missing" }).resend);
  assert.equal(deliveryState({ delivery: "queued" }).text, "En cola para el Kobo");
  assert.match(deliveryState({ available: false, delivery: "sent" }).text, /retirado/);
});

test("an edition file is a Prelo EPUB or kepub, and nothing else", () => {
  const id = "0f8fad5b-d9cb-469f-a165-70867728950e";
  assert.ok(isEditionFile(`margen-${id}.epub`));
  assert.ok(isEditionFile(`margen-${id}.kepub.epub`));
  for (const name of [`margen-${id}.kepub`, `../margen-${id}.epub`, `margen-${id}.epub.exe`, "libro.epub", `margen-${id}.KEPUB.epub`])
    assert.ok(!isEditionFile(name), name);
});

test("a kepub waiting for a connector that cannot carry it says what to do", () => {
  const kepub = { delivery: "queued", filename: "margen-0f8fad5b-d9cb-469f-a165-70867728950e.kepub.epub" };
  const waiting = deliveryState(kepub);
  assert.match(waiting.text, /actualiza el conector/i);
  assert.equal(waiting.tone, "is-warning");
  assert.equal(deliveryState(kepub, { kepubConnector: true }).text, "En cola para el Kobo");
  assert.equal(deliveryState({ delivery: "queued", filename: "margen-x.epub" }).text, "En cola para el Kobo");
});
