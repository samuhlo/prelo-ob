# Cuadernos de estudio como los de referencia

Estado: en espera · Rama: feat/opciones-avanzadas · Tests: `npm test`, `npm run build` (plugin); `uv run pytest`, `uv run pytest ../tests` (servicio)
Autorización: implementación del plan por fases aprobado el 2026-12-03 («Dale, y todo lo recomendado por ti a las 5»), una rama y un PR por fase. Sin instalar contra el servicio personal; sin escribir en el vault.
Objetivo: que el cuaderno de estudio produzca libros como los del generador de referencia (`data/referencia_cuadernos/`, privado): parte → tema → sección → nota, soluciones al final, kepub y receta en el vault, sin perder la cola USB, la biblioteca ni los subrayados enlazados.
Siguiente: revisar y fusionar las PR #19–#25 en orden; subir a 1.2.0 con `set_version.py`; aceptación física según `docs/desarrollo.md`; con ella, activar el kepub por defecto.

## Pedidos

1. «Agrupación por tema, no por carpeta» y «parte → tema → sección → nota», con el orden fijo de secciones (resumen para el examen, autoevaluación, para entender la práctica, prácticas y entregas, para consultar) y una parte final de repaso (chuleta, glosario, simulacro) → `plugin/src/notebook.ts`, `main.ts`, `studio.ts`, `models.py`, `editor.py`, `epub.py` → un cuaderno de `examples/notas` con receta sale con esas partes, temas y secciones, en ese orden.
2. Soluciones al final: «cada pregunta lleva “Ver solución →” y las soluciones van al final del capítulo, con “← Volver a la pregunta”», solo en callouts plegados de pregunta o solución → `epub.py` (`callouts`, `solutions`) → prueba de `test_study_render.py` y EPUB de ejemplo.
3. Kepub con `koboSpan`, encontrando la nota de origen («un mapa de span a bloque guardado en la ficha de la edición, o un respaldo por archivo y texto»); si no es fiable, detrás de una opción → `epub.py`, `highlights.py`, `library.py`, `native.py`, `main.ts` → subrayados sintéticos de kepub resuelven su nota en `test_library_usb.py`/`test_pipeline.py`.
4. Límites: «prefiere un tope por tamaño del EPUB final antes que por número de notas» → `models.py`, `notebook.ts`, `app.py` → MP5161 (unos 590.000 caracteres, 49 notas) cabe en un tomo.
5. Portada JPEG 1264×1680 en lugar de SVG → `epub.py`, `design.py` → `cover-image` es JPEG.
6. IA desactivada por defecto si el vault trae resúmenes, chuleta, glosario o simulacros → `main.ts`, `studio.ts`.
7. EPUB externos: título del OPF y nombre Unicode seguro (sin «importación a biblioteca», decisión 3) → `kobo.py` → `«MP5161 · Repaso»` conserva `·`.
8. «Nueva versión de este cuaderno»: importar antes los subrayados de la anterior, poner en cola la nueva y pedir la retirada de la anterior → `library.py`, `kobo.py`, `app.py`, `studio.ts`.
9. Receta de libro en el vault y modo automático por `tema_numero`/`tipo`/`material`; edición completa y de repaso → plugin y servicio.
10. Simplificar el camino de estudio: modos de IA de Revista de estudio a «Opciones avanzadas», sin borrar → `studio.ts`.
11. Con cada fase: pruebas del servicio y del plugin, EPUB de ejemplo de `examples/notas` validado con `scripts/validate_epub.py`; README, `docs/producto.md` y CHANGELOG al día; lista de comprobaciones físicas para el Kobo.

Criterio de éxito: crear el cuaderno de MP5161 desde Obsidian con una receta y obtener la estructura de la referencia (3 partes, 7 temas, 49 notas) en un solo tomo, con los subrayados volviendo a su nota.

## Decisiones

- Receta: bloque ` ```prelo-libro ` en YAML dentro de un `libro.md`; secciones con claves fijas y el orden lo pone Prelo. La receta de MP5161 se deja en `data/` y la copia el usuario al vault.
- Modos de IA de Revista de estudio: a «Opciones avanzadas»; retirarlos se decidirá aparte.
- EPUB externos: solo título del OPF y nombre Unicode seguro; sin importación a biblioteca.
- Kepub: no hay subrayados kepub en el servicio personal (consulta de solo lectura del 2026-12-03), así que el formato de ubicación en kepub se confirma en la primera prueba física; hasta entonces el kepub va detrás de una opción.
- Soluciones al final en todos los estilos, solo para ediciones nuevas.
- En el hardware real, la ubicación de un subrayado en EPUB es `EPUB/text/n_<id>.xhtml#point(/1/4/…)`, sin los ids `b_`: la resolución real va por archivo y texto.

## Tareas

- [x] T1 · Soluciones al final y vault de ejemplo — `test_study_render.py` (3 pruebas nuevas, en rojo antes del cambio), suite del servicio 185+38 en verde, EPUB de ejemplo sin errores en EPUBCheck 5.4.0.
- [x] T2 · Receta y estructura parte → tema → sección, modo automático, IA desactivada por defecto, límites por tamaño — `recipe.test.ts` (6) y `test_book.py` (8) en rojo antes del cambio; la receta de MP5161 sobre el vault real da las mismas 27 secciones y 49 notas, en el mismo orden, que `books.py`; EPUB de ejemplo desde `libro.md` sin errores en EPUBCheck.
- [x] T3 · Maquetación: índice impreso, «Cómo usar este libro», NCX, portada JPEG, edición de repaso — `test_book.py` (4 nuevas) y `recipe.test.ts` (repaso) en rojo antes del cambio; servicio 197+38, plugin 79+1; ediciones completa y de repaso de ejemplo sin errores en EPUBCheck.
- [x] T4 · Kepub detrás de una opción, mapa de spans y compatibilidad del conector — `test_kepub.py` (8, incluido el viaje USB con conector sintético); resolución por span y filtro de entregas comprobados quitándolos a mano (3 fallan); `delivery.test.ts` en rojo antes del cambio; servicio 205+38, plugin 80+1; ejemplos kepub sin errores en EPUBCheck.
- [x] T5 · Nueva versión de un cuaderno — `test_versions.py` (4, en rojo antes del cambio): en una sola sincronización USB sintética se importa el subrayado de la anterior, se retira y se copia la nueva; sin retirada si la anterior no llegó al Kobo, si la nueva no viaja o es un kepub retenido; `notebook.test.ts` (versiones por título) en rojo antes; servicio 210+38, plugin 82+1.
- [x] T6 · EPUB externos: título del OPF y nombre Unicode — `test_external_epub.py` (14, en rojo antes del cambio, incluida la subida por API y una entidad externa que no se lee); servicio 226+38.
- [x] T7 · Opciones avanzadas en Revista de estudio — cambio de vista sin lógica nueva: `tsc`, `npm test` 82+1 y `npm run build`; cada campo aparece una vez y la sección se abre si redacción, apoyos o instrucciones están en uso.
- [x] T8 · Receta de MP5161 en `data/` y lista de aceptación física en `docs/` — `data/recetas/MP5161 libro.md` reproduce la estructura de referencia sobre el vault real (27 secciones, 49 notas); lista en `docs/desarrollo.md` («Aceptación física de los cuadernos de estudio»).
- [ ] T9 · Aceptación física con el Kobo y publicación como 1.2.0 — espera: el propietario.

## Registro

- 2026-12-03 · Petición original: copia literal en `data/referencia_cuadernos/prompt_prelo_cuadernos.md` (privado). Plan aprobado con las cinco recomendaciones.
- 2026-12-03 · `examples/notas` estaba vacío y fuera de Git: se crea una asignatura ficticia.
- 2026-12-03 · F1 entró en Git sin pasar por el manifiesto público: corregido en la misma rama (`d905a8d`).
- 2026-12-03 · Las portadas de parte y de tema pasan de T3 a T2: sin ellas la estructura no se ve en el libro.
- 2026-12-03 · `prepare` registraba todas las notas en una llamada con tope de 100: un cuaderno de más de 100 notas fallaba. Se registra por lotes y el tope sube a 400.
- 2026-12-03 · Los cuadernos por temas exigen servicio 1.2.0 (el plugin lo consulta antes de enviar); hay que subir la versión con `set_version.py` al publicar.
- 2026-12-03 · El modo automático sobre MP5161 deja 45 de 51 notas sin tema (solo los resúmenes tienen `tema_numero`): la receta es el camino para estos vaults.
- 2026-12-03 · F3: la portada JPEG se aplica también a Revista de estudio; la vista previa de la biblioteca es un SVG que envuelve ese JPEG, para que el plugin anterior la siga mostrando. Los temas de «Cómo usar» no cuentan el repaso final, como la referencia.
- 2026-12-03 · F4: el conector anuncia `kepub: true` en lugar de comparar versiones, porque el código sigue en 1.1.1 hasta publicar. Párrafos numerados sin huecos, como kepubify; la referencia deja huecos.
- 2026-12-03 · Revisión de F4: `restore_backup.py` rechazaba una copia con un kepub en cola (corregido, con prueba); un kepub retenido por un conector anterior ya dice que hay que actualizar el conector.
- 2026-12-03 · F5: la retirada se pide tras guardar y poner en cola la nueva, y solo si viaja en la misma conexión. Cada libro nuevo sustituye al anterior con el mismo título; las ediciones anteriores a F5 no guardan carpeta.
- 2026-12-03 · Revisión de F5: quitar de la cola o eliminar la nueva edición dejaba pendiente la retirada de la anterior; ahora se cancela con ella (prueba en `test_versions.py`).
