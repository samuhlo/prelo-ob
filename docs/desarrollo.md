# Desarrollo y publicación

El plugin se compila con Node 22 o posterior; el servicio usa Python 3.11 o posterior. Los comandos siguientes se ejecutan desde el checkout, con las dependencias de desarrollo instaladas.

```sh
cd plugin
npm ci
npm test
npm run build
cd ../server
uv sync --group dev --locked
uv run pytest -q
uv run pytest ../tests -q
cd ..
python3 scripts/audit_public.py
python3 scripts/build_release.py
```

El empaquetador deja los archivos en `dist/releases/<versión>/`. Produce los tres assets de Obsidian, un ZIP del plugin, un ZIP completo para Mac y `SHA256SUMS`. El archivo SQLite WASM está incorporado en `main.js`; las pruebas de distribución abren una base sintética sin archivos externos.

`manifest.json` en la raíz y `plugin/manifest.json` deben coincidir. La versión del tag coincide exactamente con la del manifiesto, sin prefijo `v`. Los empaquetadores usan una lista explícita de archivos públicos; `data/`, configuraciones privadas, informes locales y el historial anterior a la publicación no forman parte de los paquetes.

## Publicar una versión

1. Ejecuta `python3 scripts/set_version.py 0.8.0` (o la siguiente versión). Sincroniza manifiestos, paquetes, lockfiles, versión del servicio y `versions.json`. Actualiza CHANGELOG y, al publicar, los enlaces de descarga.
2. Ejecuta las pruebas y revisa el resultado del empaquetado.
3. Guarda los cambios y sube un tag como `0.7.0`.
4. El workflow de release ejecuta las comprobaciones y adjunta los artefactos a una prerelease de GitHub.
5. Comprueba las descargas y las sumas SHA-256 antes de anunciar la versión.

BRAT instala directamente desde las releases. La publicación en el catálogo oficial es un trámite separado y no se realiza automáticamente por subir el repositorio. [Requisitos de Obsidian](https://docs.obsidian.md/Plugins/Releasing/Submit%20your%20plugin).

## Probar sin afectar una instalación personal

Las pruebas usan directorios temporales, credenciales sintéticas y bases SQLite creadas para cada caso. No ejecutes `scripts/install.py` contra tu vault y servicio de uso diario como sustituto de esas pruebas. `--check` comprueba requisitos y detecta conflictos sin instalar.

Para EPUBCheck usa `scripts/validate_epub.py --checker /ruta/a/epubcheck publicación.epub`. `examples/notas` contiene una asignatura ficticia con la forma de un vault de estudio (temas, resúmenes, cuestionarios, prácticas, chuleta y glosario); `cd server && uv run python ../scripts/build_example.py --output ../data/example` genera con ella un cuaderno de muestra y su edición de repaso para validarlos (`--kepub` los genera como kepub); resuelve su receta (`libro.md`) con el código del plugin a través de `scripts/example_book.ts`, así que necesita las dependencias del plugin instaladas. Nunca uses notas reales en CI. El validador crea un contenedor aislado y copia archivos con `docker cp`; no utiliza montajes del equipo. Las pruebas de USB físico y de arranque de los agentes deben registrarse por separado.

El formato de datos y el identificador de plugin mantienen `margen` por compatibilidad. Un cambio visual o de nombre no debe convertirse en una migración de datos ni de identificadores.

## Avisos de actualización

Cada instalación del plugin consulta las releases públicas de GitHub al arrancar y cada seis horas. Incluye las prereleases porque Prelo se distribuye como beta; descarta borradores, tags no numéricos y versiones sin los tres assets del plugin. Compara major/minor/patch numéricamente. No basta con subir código o un tag: tiene que publicarse la release con sus archivos.

El aviso aparece en Prelo y en Ajustes, con «Actualizar ahora» y un enlace a las novedades. Hay un comando «Comprobar actualizaciones» y un ajuste para desactivar las consultas automáticas. La consulta no usa la credencial del servidor ni transmite contenido del vault. Los errores de conexión no bloquean el plugin.

«Actualizar ahora» descarga los tres assets del plugin y `SHA256SUMS` desde las URL de descarga de este repositorio. Solo escribe si las sumas coinciden, el manifiesto es de `margen` con la versión anunciada y Obsidian cumple `minAppVersion`; el manifiesto se escribe el último. Después recarga los manifiestos y reinicia el plugin con el registro interno de Obsidian, y si no está disponible pide reiniciar Obsidian. No se actualiza mientras otra operación de Prelo está en curso. Una release sin `SHA256SUMS` abre la página de la release. El paquete macOS actualiza el servicio y sus conectores en el Mac. El plugin compara su versión con la que anuncia el servidor y avisa si difieren; no instala ni reinicia servicios. Las instalaciones anteriores a 0.8.0 necesitan una primera actualización por el mecanismo anterior para recibir estos avisos.


## Órdenes USB identificadas

El protocolo de gestión del lector requiere un inventario reciente con identificador del dispositivo y SHA-256 del archivo. Cada orden se asocia al lector en la tabla adicional `kobo_command_targets`, conservando los identificadores y filas anteriores. Al adoptar un catálogo anterior, las órdenes pendientes sin destino pasan a fallidas con un aviso; deben solicitarse de nuevo tras conectar el lector. No se ejecutan automáticamente.

El conector reclama una orden antes de modificar archivos. Una cancelación solo se confirma antes de la reclamación; una orden en ejecución se recupera para el mismo lector con el mismo identificador de reclamación. Los resultados se pueden confirmar de nuevo. Un archivo que cambió se conserva. Los conectores antiguos que consultan órdenes sin identificar el dispositivo no reciben órdenes. Actualiza servicio, conector y plugin conjuntamente; no rebajes solo el servidor después de activar este protocolo.

## Ediciones kepub

Una edición creada con «Formato Kobo (kepub)» se llama `margen-<uuid>.kepub.epub`: el Kobo solo usa su propio motor con esa extensión. El identificador de la edición no cambia y las fichas anteriores siguen con `margen-<uuid>.epub`; no hay migración. Ficha, conector, resolvedor y plugin aceptan los dos nombres, y ninguno más.

Cada párrafo y cada imagen de las páginas (salvo portada y navegación) va en un `koboSpan` numerado en orden de lectura, sin huecos. La ficha guarda en `kobo_spans`, por archivo, el primer párrafo de cada nota; el Kobo apunta un subrayado de un kepub a un span (`span#kobo\.P.S`), y el resolvedor busca la nota cuyo primer párrafo es el mayor que no pasa de `P`. Si no hay span, vale lo de siempre: archivo del capítulo y texto.

Un conector anterior rechaza ese nombre y detiene toda la sincronización USB. Por eso el conector anuncia `kepub: true` en su aviso y el servicio solo le entrega kepubs a un conector que lo anuncie; los demás esperan en cola. El formato real de la ubicación de un subrayado en un kepub no se ha visto todavía en el lector: el resolvedor acepta `…kepub.epub!!EPUB/text/n_x.xhtml` y `…kepub.epub!EPUB!text/n_x.xhtml`, y la aceptación física lo confirma.

## Comprobación editorial de la beta

Los prompts llevan una versión explícita y la caché distingue proveedor y destino. Antes de redactar se comprueba que el plan incluya una ficha por nota y conexiones conocidas. Los modos de adaptación fiel requieren conservar los literales detectados (cifras, comandos e imágenes); si siguen faltando tras un reintento se rechaza la edición antes de publicarla o ponerla en cola. Repaso rápido permite condensar datos, pero conserva las referencias a imágenes. El modo original mantiene su cuerpo.

Estas comprobaciones no demuestran equivalencia semántica: negaciones, condiciones, relaciones y explicaciones añadidas necesitan revisión. El corpus sintético de pruebas cubre números de un dígito, cifras incrustadas en otras, valores negativos, comandos, imágenes con identificadores largos, planificación incompleta y caché por proveedor. Antes de una candidata, ejecutar también una muestra real con notas ficticias en castellano y gallego y revisar datos, negaciones, idioma y contenido añadido. Nunca usar notas privadas en CI.

La maquetación se verifica con EPUBCheck y con `check_caption_layout.py` a varios tamaños. Un render en MuPDF no equivale a un Kobo físico; la comprobación del lector sigue siendo independiente.

## Recuperación del instalador público

El instalador registra una transacción privada antes de cambiar archivos. La copia incluye el entorno Python nativo y los agentes, además de aplicación/plugin/configuración; si hay servicio disponible, exporta una biblioteca comprobada antes de empezar. Un fallo restaura esos archivos y arranca la imagen Docker anterior por su identificador, sin reconstruirla ni borrar volúmenes. Un proceso interrumpido requiere `--recover` explícito. Se exige cerrar Obsidian en todos los equipos y no tener trabajos ni USB en curso; no se promete una actualización concurrente con ediciones o cambios de configuración de otros clientes.

Las pruebas de instalación usan vaults/directorios temporales y sustitutos de Docker/launchd: inyectan fallos en entorno nativo, arranque de contenedor, paquete, USB y plugin, además de cubrir éxito, interrupción y rechazo de bind mounts antiguos. No equivalen a una instalación limpia real en otro Mac, que sigue siendo parte de la aceptación manual.


## Preparar la aceptación de una versión

`python scripts/smoke_service.py --build --image prelo-ci --output data/validation` comprueba el servicio en volúmenes temporales y deja EPUB sintéticos. `python scripts/check_beta.py --digest` muestra la huella de las fuentes de producto. Tras completar las comprobaciones requeridas, registra su fecha y un resumen sanitizado en `docs/beta-acceptance.json`, junto a esa huella. `python scripts/check_beta.py` debe pasar antes de crear el tag. Los estados pendientes son deliberados: no cambiarlos para saltarse una prueba manual. El CI normal puede pasar aunque todavía no se haya autorizado publicar la candidata.

## Aceptación física de los cuadernos de estudio

Las pruebas usan un Kobo sintético; esto lo comprueba el propietario con el Kobo Libra Colour y una instalación de la versión candidata, antes de quitar «en pruebas» del kepub. Prepara el cuaderno desde Obsidian con la receta de la asignatura (`libro.md` en su carpeta) y envíalo por USB, una vez como EPUB y otra con «Formato Kobo (kepub)».

1. **Portada en la biblioteca.** El cuaderno y su repaso muestran en la biblioteca del Kobo la portada JPEG (código, título, color); no la portada genérica. Igual en la miniatura y al abrir el libro.
2. **Estructura.** Para MP5161: un solo tomo con 3 partes, 7 temas (6 más el repaso final) y 49 notas; índice impreso y «Cómo usar este libro» al principio; el índice del lector anida partes, temas y notas.
3. **Soluciones.** En un cuestionario, «Ver solución N →» lleva a la solución al final de la nota y «← Volver a la pregunta» regresa a la pregunta. Las preguntas rápidas de un resumen hacen lo mismo. Un callout plegado que no es pregunta ni respuesta se lee abierto en su sitio.
4. **Subrayados.** Subraya un pasaje de un resumen y otro dentro de una solución de un cuestionario, en el EPUB y en el kepub. Tras conectar el Kobo, cada cita aparece en Obsidian con «Origen» enlazando a su nota. En el kepub, anota el `ContentID` y el `StartContainerPath` del subrayado (sin su texto) para confirmar el formato que acepta el resolvedor.
5. **Nueva versión.** Cambia una nota, usa «Nueva versión de este cuaderno» y conecta el Kobo: en esa misma conexión se importan los subrayados de la versión anterior, desaparece del lector y aparece la nueva. La anterior sigue en la biblioteca de Prelo y sus citas siguen enlazadas.
6. **EPUB externo.** Un EPUB enviado desde la pestaña Kobo con «·» en el nombre llega con ese nombre y aparece en la cola con su título.

Registra el resultado de forma sanitizada en `docs/beta-acceptance.json`, como el resto de comprobaciones manuales.

