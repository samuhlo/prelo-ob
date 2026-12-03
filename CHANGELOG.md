# Cambios

## Sin publicar

- **Cuaderno de estudio por temas.** Una receta `libro.md` en la carpeta de la asignatura describe el libro: partes, temas y secciones, con patrones de ruta o filtros de propiedades como `tema_numero`, `tipo`, `material` o `unidad_didactica` ([guía](docs/cuadernos.md)). Cada tema sigue el mismo orden: resumen para el examen, autoevaluación, para entender la práctica, prácticas y entregas, y para consultar. Al final va un repaso con chuleta, glosario y simulacro. Sin receta, Prelo agrupa por `tema_numero`; si ninguna nota lo tiene, la carpeta se publica en bloques por subcarpeta, como antes.
- Cada parte y cada tema se abren con su portada; la del tema lista sus secciones. Cada nota va en su propio archivo con «Tema N · tema · sección» encima del título, y el índice del lector anida partes, temas y notas.
- El cuaderno sale sin IA por defecto: los resúmenes, la chuleta y el glosario del vault ocupan su lugar. Con IA, la presentación y los puntos clave acompañan a cada tema y nunca reordenan un libro con receta.
- Un tomo sin IA admite hasta 400 notas y 3.000.000 de caracteres; lo limitan sobre todo los 32 MB de imágenes de cada petición. Con IA se mantiene el tope de 600.000 caracteres. Una asignatura de más de 100 notas ya no falla al registrar sus notas.
- El cuaderno por temas abre con portada interior, índice impreso por partes, temas y secciones, y «Cómo usar este libro». Con él se crea también una **edición de repaso** («· Repaso») con el resumen y la autoevaluación de cada tema y el repaso final; se puede desactivar.
- Las portadas de los cuadernos y de Revista de estudio viajan como JPEG de 1264×1680, como ya hacía Revista 90's, y la vista previa de la biblioteca es la misma imagen. La del cuaderno lleva el código, el lema y el color de la receta.
- Todas las ediciones llevan además `toc.ncx`, el índice que usa el lector del Kobo.
- **Nueva versión de este cuaderno**, en el menú de cada cuaderno de la biblioteca. Vuelve a leer la carpeta y su receta, y cada libro nuevo sustituye a la edición anterior con su mismo título. En la siguiente conexión USB, el conector importa los subrayados de la anterior, la retira del Kobo y copia la nueva. La edición anterior se conserva en la biblioteca para que sus citas sigan enlazadas. Solo se retira si la nueva viaja en esa misma conexión.
- Un EPUB enviado al Kobo desde cualquier equipo conserva su nombre (con «·», tildes y otros caracteres que el lector admite; solo se sustituyen `" * / : < > ? \ |`) y aparece en la cola con el título de su paquete (`dc:title`) en lugar del nombre de archivo.
- Revista de estudio y Revista 90's agrupan la redacción con IA, los apoyos para estudiar y las instrucciones extra en **Opciones avanzadas**, plegadas salvo que ya estén en uso. Siguen disponibles y funcionan igual; el camino principal publica las notas tal como están.
- **Formato Kobo (kepub), en pruebas.** Una opción del cuaderno lo publica como `margen-<id>.kepub.epub`, con cada frase e imagen en un `koboSpan`, para que el Kobo lo abra con su propio motor. La ficha guarda dónde empieza cada nota, y un subrayado en un kepub vuelve a su nota a través de su span. Solo viaja con el conector de esta versión; con uno anterior espera en la cola y Prelo pide actualizar el conector. Las copias de seguridad de la biblioteca restauran también las ediciones kepub. Desactivada por defecto hasta su prueba en un Kobo físico.
- Los cuadernos por temas necesitan el servicio 1.2.0; con uno anterior, Prelo pide actualizar el servidor.
- Las respuestas ya no se ven antes de tiempo. En cuestionarios y preguntas rápidas, cada callout plegado de pregunta o respuesta (`question`, `faq`, `help`, `answer`, `success`, `check`, `done`) deja «Ver solución N →» donde estaba y lleva la respuesta al final de su nota, con «← Volver a la pregunta». Las preguntas plegadas conservan el enunciado a la vista. Los demás callouts plegados siguen abiertos en su sitio. Se aplica a todas las ediciones nuevas; las ya creadas no cambian.

## 1.1.1 — Beta

- Un EPUB enviado desde Prelo ya no se queda en cola sin llegar nunca al Kobo. Si el último inventario del lector lo hizo un conector anterior a 1.0, el servicio aceptaba subidas y retiradas para su identidad antigua, que el conector actual ya no usa: la orden seguía pendiente y no avisaba. Ahora Prelo pide conectar el Kobo al Mac una vez antes de aceptar el cambio. Al actualizar el servidor, las órdenes atascadas de ese modo pasan a fallidas con un aviso para volver a enviarlas.
- El propietario dispensa expresamente para 1.1.1 las cuatro comprobaciones manuales; ninguna se presenta como superada.

## 1.1.0 — Beta

- El servicio deja de reescribir su base de datos con cada aviso del conector USB (cada 5 s, unos 0,8 GB de escrituras al día en el disco del Mac). Guarda el estado cuando cambia y el último aviso cada 10 minutos; los avisos intermedios se conservan en memoria y Obsidian y la actualización del servidor siguen viéndolos al momento. Esta corrección se preparó como 1.0.3 y se publica dentro de 1.1.0.
- El servicio prepara su base de datos una sola vez y lee cada ficha de edición solo cuando cambia; consultar la biblioteca ya no escribe en disco. Con 200 ediciones, cada consulta de Obsidian pasa de 56 a 7 ms.
- La limpieza de la biblioteca mide el espacio una vez en lugar de recorrer el volumen por cada edición, y la pestaña Kobo cuenta los subrayados sin leerlos todos.
- Prelo deja de consultar al Mac mientras su pestaña no está a la vista y se pone al día al volver a ella.
- Los callouts de Obsidian se leen en el Kobo como recuadros con su título; los plegados aparecen abiertos, con la respuesta y la explicación en su sitio. También se ven los `==resaltados==` y los saltos `<br>` de las tablas.
- Los esquemas Mermaid viajan como imagen, dibujados por Obsidian con el tema claro; si alguno no se puede dibujar, se incluye como código y Prelo lo avisa.
- Los enlaces a un apartado de otra nota, o de la misma, llevan a ese apartado. El índice de las ediciones de estudio muestra los apartados de cada nota.
- **Cuaderno de unidad.** Clic derecho en una carpeta → **Crear cuaderno de estudio** publica la unidad entera como un libro: un bloque por subcarpeta, en el orden de la ruta de su `index.md` (o de las carpetas si no lo tiene), con una página de apertura por bloque, índice de bloques, notas y apartados, e índice de figuras numeradas. Los `index.md` no se publican como artículos.
- Con IA (activada por defecto y desactivable), el cuaderno añade una presentación de la unidad, una entrada y los puntos clave de cada bloque y un glosario que remite a las notas, todo marcado como elaborado con IA. El cuerpo de las notas no se reescribe. Sin `index.md`, la IA ordena las notas dentro de cada bloque.
- Las imágenes del cuaderno se reducen al ancho del Kobo (1264 px) y cuentan así para el límite, de 200 megapíxeles por tomo. Una unidad que supera 600.000 caracteres, 100 notas, 200 imágenes o 32 MB de imágenes se divide en tomos («· I», «· II») por bloques completos.
- Los cuadernos necesitan el servicio 1.1.0: con uno anterior, Prelo pide actualizar el servidor antes de crearlos.
- El propietario dispensa expresamente para 1.1.0 las cuatro comprobaciones manuales, para probarla tras publicarla; ninguna se presenta como superada. Falta también leer un cuaderno de unidad en el Kobo físico.

## 1.0.2 — Beta

- «Actualizar servidor» en el aviso de Prelo y en Ajustes cuando el servicio del Mac es más antiguo que el plugin. El conector USB descarga el paquete para macOS de la release, comprueba su suma SHA-256 y repite la instalación en un trabajo de launchd aparte, con copia de seguridad y vuelta atrás. Tras actualizar el plugin, Prelo lo ofrece también en un aviso.
- El icono lateral se ve como los demás y se pone amarillo al pasar el puntero.
- El conector anterior a 1.0.2 no sabe actualizarse: esa primera vez se usa el paquete para macOS.
- Aceptación de 1.0.2: instalación en Mac limpio, actualización en Obsidian, ida y vuelta USB con Kobo físico y recuperación de biblioteca, confirmadas por el propietario.

## 1.0.1 — Beta

- Nuevo logotipo: PREL en palo grueso y la O dentro de una piedra amarilla, de la misma familia que Anaco. El icono lateral conserva la revista.
- README con capturas del recorrido y un ejemplo de portada y carátula de Revista 90's, generados con un vault de demostración.
- Portadas con «1 sección» en singular.
- Ajustes: «Actualizar ahora» solo se destaca cuando hay una versión nueva; el servicio se describe como «tu Mac».
- Biblioteca en MB por debajo de 1 GB, «Sin subrayados» en libros sin citas, avisos de selección sin la pista redundante cuando Prelo ya está abierto y separación entre la cabecera y el aviso de revista lista.
- Aceptación de 1.0.1: instalación en Mac limpio, actualización en Obsidian, ida y vuelta USB con Kobo físico y recuperación de biblioteca, confirmadas por el propietario.

## 1.0.0 — Beta candidata, pendiente de aceptación

- Drenaje de borradores y revisiones guardados durante un envío.
- Identidad Kobo estable ante firmware; órdenes antiguas visibles para repetirlas sin reasignar retiradas.
- Estados por lector, entregas recientes y libros sin ruta local sin falsos avisos de ausencia.
- Recuperación de trabajos inexistentes sin confundirlos con errores de red; liberación de cupos y cancelación al obtener turno.
- Subidas sin doble reserva de disco, manteniendo cuota y margen libre.
- Aislamiento de YAML inválido, cabeceras largas y anclas nulas; citas sin duplicados al recuperar una ficha, tanto en el conector como en la importación manual.
- Literales conservados sin falsos rechazos, signos numéricos e imágenes comprobadas con el contrato del renderizador. Los dos últimos eran limitaciones previas.
- Registro de recuperación hasta confirmar activación; reversión con el archivo de entrada al final y coordinación con instalación manual.
- Consultas API independientes de la carpeta de exportación; reintento seguro de primera instalación, ajustes con BOM y bloqueo real de copia USB.
- Paquetes preparados localmente. Publicación bloqueada hasta repetir aceptación de instalación limpia, Obsidian, Kobo físico y recuperación para esta huella.

## 0.11.0 — Candidata de estabilización

- Conservación de varias revistas sin conexión y sincronización de borradores confirmada.
- Órdenes USB vinculadas al dispositivo y al archivo, reclamación antes de ejecutar y cancelación veraz.
- Cancelación recuperable, límites de trabajos y bloqueo de opciones de IA incompatibles.
- Subidas por streaming, backup/restauración de pendientes y retención planificada antes de borrar.
- Importación tolerante a notas defectuosas, identidades delimitadas y anclas para recuperar procedencia.
- Rechazo de adaptaciones incompletas, planes editoriales comprobados y caché por proveedor.
- Pillow 13, validación de imágenes y lista explícita de archivos públicos.
- Recuperación de actualizaciones del plugin y del instalador; publicación condicionada al CI y aceptación de la candidata.
- Las comprobaciones manuales pendientes se registran en docs/beta-acceptance.json; este cambio no publica por sí solo la versión.

## 0.10.1 — Revista 90's más ligera en el Kobo

- Revista 90's lleva la portada y las carátulas como imágenes JPEG compuestas en el servicio, en lugar de SVG, y ajusta las imágenes de las notas a la pantalla del Kobo. La revista se ve mejor en el lector y pesa alrededor de un 40 % menos.
- El servicio instala la fuente Liberation Sans para componer esos títulos.

## 0.10.0 — Tu Kobo desde cualquier equipo

- Pestaña Kobo renovada: libros del lector con progreso y fecha de lectura, revistas de Prelo y otros EPUB, búsqueda y filtros.
- Desde cualquier equipo: quitar libros del Kobo, enviar cualquier EPUB y cancelar cambios pendientes; el Mac los aplica en la próxima conexión.
- Subrayados de cada libro, incluidos los EPUB que no son de Prelo, con acceso a su nota en el vault.
- Al eliminar una revista de la biblioteca se puede quitar también del Kobo.
- Las ilustraciones de Revista 90's se generan de tres en tres (`AI_IMAGE_CONCURRENCY`).
- Repaso visual: botones alineados, selección más compacta, vistas estrechas legibles y títulos de nota sin encabezados corruptos.
- Una revista en preparación se mantiene al actualizar o recargar el plugin.
- El instalador recompila el servicio aunque un archivo cambie sin variar de tamaño.

## 0.9.2 — Estado real del Kobo y revistas a medias

- El estado de cada revista enviada refleja lo que hay en el Kobo: «Copiada · aparecerá al desconectar el Kobo», «En tu Kobo» con el porcentaje leído, «el Kobo no la importó» o «Ya no está en el Kobo», con la opción de volver a enviarla. El conector del Mac lee la base del lector en cada conexión.
- Preparar revista empieza con «Empezar una revista» y la lista «Para retomar». Al cerrar Prelo, la revista a medias se guarda como borrador compartido y desaparecen los marcadores de selección; si el Mac no responde, se guarda en el equipo hasta poder compartirla.
- «Guardar y salir» y «Descartar» durante la preparación; al crear la revista se retira su borrador.
- Una edición en marcha se puede cancelar desde Prelo; se detiene al terminar la parte en curso.

## 0.9.1 — Actualizar desde Obsidian

- «Actualizar ahora» instala la nueva versión del plugin en el propio Obsidian: descarga la release, comprueba sus sumas SHA-256 y reinicia Prelo. «Novedades» abre la release en GitHub.

## 0.9.0 — Ediciones grandes, idioma y maquetación

- Revista 90’s enmarca cada imagen de las notas en un bisel de consola de 16 bits, con su número de figura en el mismo bloque. La imagen original no cambia; las pequeñas se amplían con píxeles nítidos.
- Las imágenes WebP se incluyen como PNG sin pérdida, porque los lectores no siempre las muestran.
- Las notas cortas consecutivas comparten página; cada una conserva su ancla, su procedencia y la recuperación de subrayados.
- Se retira el pie «Fuente: …» al final de cada artículo, que podía quedar solo en una página.
- Revista 90’s abre cada artículo con una página compuesta de ilustración, sección y título; la leyenda encabeza el texto.
- Las imágenes de las notas se centran como figura sin partirse entre páginas.
- Idioma de la revista: si la selección está en gallego, se puede elegir castellano o galego para la IA, la portada y el índice.
- Los artículos redactados de nuevo muestran su título en el idioma de la revista; la procedencia conserva el título de la nota.
- Un primer encabezado de más de 200 caracteres ya no impide crear la edición; se usa el nombre del archivo.
- Edición con IA por etapas: un plan editorial con un resumen de cada nota y la redacción por partes, cuatro a la vez por defecto. Las selecciones grandes ya no dependen de una única respuesta.
- Prompts nuevos por etapa, modo de redacción y apoyos, con reglas de lectura para el Kobo.
- Cada parte se comprueba contra su fuente: si faltan cifras, comandos o imágenes, se vuelve a pedir una vez.
- Las partes terminadas se reutilizan al reintentar una edición fallida durante 30 días.
- Modelo y esfuerzo de razonamiento configurables por etapa (`AI_MODEL_PLAN`, `AI_EFFORT_WRITE`…), además de concurrencia, tamaño de parte y tiempo máximo.
- El puente de Codex expone `/v1/complete` en lugar de `/v1/plan`: actualiza servidor y puente juntos.
- La lectura USB solo pide al Kobo las columnas necesarias, para que los datos binarios del firmware no impidan importar subrayados.

## 0.8.1 — Errores de generación claros

- Explica los rechazos de validación en lugar de mostrar únicamente el código 422.
- Comprueba el tamaño de la selección antes de enviarla; conserva los límites de 600.000 caracteres por edición y 200.000 por nota.
- Las respuestas de validación no incluyen el contenido de las notas.

## 0.8.0 — Redacción, estudio y actualizaciones

- Modos de redacción, apoyos de estudio e instrucciones extra con bloqueo del orden.
- Carátula de juego retro por nota en Revista 90’s.
- Eliminación manual del EPUB conservando subrayados y procedencia.
- Avisos de versiones publicadas, comprobación manual y detección de diferencias entre plugin y servidor.
- Preparación de versiones coherentes con `scripts/set_version.py`.


## 0.7.0 — Primera beta pública

- Distribución pública en `samuhlo/prelo-ob`, con licencia MIT, manifiesto de Obsidian y paquetes compilados.
- Instalador guiado para un Mac con Docker y uv: servicio privado, credencial propia, vault explícito y conector USB.
- Plugin instalable con BRAT o ZIP en Obsidian de escritorio para macOS, Windows y Linux.
- SQLite incorporado a `main.js`; el plugin funciona con los tres archivos que instala Obsidian.
- Instalación y actualización conservan configuración, selección y otros complementos, con copia previa.
- USB como flujo principal; acceso al Kobo por wifi fuera de esta versión.
- Logo PrelO en la cabecera y revista en el lateral.
- Pruebas automatizadas, empaquetado reproducible, comprobación de archivos públicos y sumas SHA-256.

La automatización USB mantiene pendiente su validación física específica. Consulta [el estado de la beta](docs/validacion-publica.md).

## Antes de la publicación pública

El prototipo incorporó generación de EPUB, procedencia, importación idempotente de anotaciones, biblioteca compartida, cola persistente, estilos de estudio y revista, e interfaz de selección en Obsidian. El circuito manual de lectura e importación se probó con un Kobo Libra Colour. Los informes de las instalaciones personales se conservan fuera de este repositorio.
