# Prelo: dirección de producto

## Idea

Seleccionar material del propio archivo de conocimiento y convertirlo en una publicación que invite a leer: un cuaderno de estudio, una recopilación temática o una revista personal. Leer fuera del ordenador y devolver al archivo lo que llamó la atención.

La inspiración editorial viene de las revistas de videojuegos, cine y arte de los noventa: secciones reconocibles, una portada con personalidad y variedad de ritmos. En una pantalla pequeña, esto se traduce primero en jerarquía tipográfica, aperturas de sección y artículos de distinta extensión.

## Producto independiente

Obsidian es el primer cliente, pero el contrato de entrada son fuentes Markdown, identificadores y adjuntos. El servicio no depende de LiveSync ni de la organización de un vault concreto. Más adelante podrían existir importadores de artículos, carpetas de archivos y otras aplicaciones.

La autenticación personal de Codex es un adaptador para el prototipo del usuario. Una distribución para terceros deberá incorporar una conexión propia por usuario, con su proveedor o un flujo admitido de inicio de sesión; no compartir una cuenta entre personas.

## Etapas

### 1. Recorrido fiable

Plugin → notas seleccionadas → orden editorial con IA → EPUB → Kobo por USB → subrayados enlazados. La redacción original conserva cada texto; las adaptaciones mantienen la procedencia y se identifican como contenido elaborado con IA. Ediciones independientes para evitar sustituir a ciegas un libro ya subrayado.

### 2. Edición de verdad

Vista previa del índice y la portada. Cambiar títulos, reordenar, quitar un artículo, volver a generar una sección. Separar la edición del diseño visual. Cola de trabajos con progreso y reintentos.

### 3. Revista personal

- Números guardados y colecciones: «Lecturas de octubre», «Cuaderno de redes».
- Apertura de número, secciones, artículos breves, reportajes y fichas.
- Plantillas visuales con imagen, destacados, pies de foto y portada.
- Una edición adaptable para Kobo; estudiar por separado si un PDF de diseño fijo aporta valor.
- Ajustar contraste, tamaño de letra y uso del color a la pantalla real del Libra Colour.

### 4. Guía de estudio con IA

Disponible: redacción original, narrativa, sencilla, paso a paso y repaso rápido, independiente del tipo de revista, en «Opciones avanzadas» fuera del camino principal; el camino de estudio es el cuaderno, que no reescribe las notas. Los apoyos opcionales añaden esquemas, tablas y preguntas con respuestas. Cada artículo mantiene una única nota de origen y las transiciones pueden enlazar otros artículos. Disponible también el cuaderno de estudio: una asignatura entera en partes, temas y secciones con un orden fijo de estudio (resumen para el examen, autoevaluación, para entender la práctica, prácticas y entregas, para consultar) y un repaso final. La estructura la describe una receta en el vault (`libro.md`) o sale del `tema_numero` de las notas; sin ninguna de las dos, la carpeta se lee en bloques por subcarpeta. «Nueva versión de este cuaderno» sustituye en el Kobo la edición anterior tras importar sus subrayados, sin borrarla de la biblioteca. Cada cuaderno se acompaña de una edición de repaso con los resúmenes, la autoevaluación y el repaso final. Sin IA por defecto, porque el vault ya trae sus resúmenes; con IA, presentación, puntos clave y glosario alrededor de las notas originales. En cuestionarios y preguntas rápidas, los callouts plegados de pregunta o respuesta dejan «Ver solución →» en su sitio y llevan la respuesta al final de la nota, con un enlace de vuelta; los demás plegados se leen abiertos. Pendiente: combinar varias notas en un mismo bloque. Cada bloque generado conserva sus fuentes, que pueden ser varias. Distinguir texto original, síntesis y contenido adicional. Los subrayados enlazan la edición leída y las notas de origen sin presentar una síntesis como cita literal.

### 5. Publicación e instalación

Un Mac mantiene la biblioteca y recibe el Kobo por USB; el plugin puede usarse desde Obsidian en Mac, Windows y Linux. La instalación pública debe pedir un vault explícito, generar credenciales propias y permitir empezar sin IA.

### El cable forma parte del producto

Decisión del 21 de octubre de 2026: mantener USB como flujo principal. Preparar una selección, acercarse al Mac y conectar el lector da a la lectura un momento deliberado y físico. Wifi queda fuera de los planes activos; cualquier cambio de esa decisión requiere una petición nueva.

## Criterio de éxito de la primera versión

Elegir dos o tres notas, leer una publicación en el Kobo, subrayar pasajes de artículos distintos y encontrar cada fragmento en Obsidian con un enlace correcto. Una segunda importación no duplica las citas y una nueva edición no borra las anteriores.
