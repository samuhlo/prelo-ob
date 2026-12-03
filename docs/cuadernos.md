# Cuadernos de estudio

Clic derecho en la carpeta de una asignatura → **Crear cuaderno de estudio**. Prelo la publica como un libro para el Kobo, en partes, temas y secciones, sin reescribir tus notas.

## Cómo decide Prelo la estructura

1. **Con receta.** Si la carpeta tiene una nota `libro.md` con un bloque `prelo-libro`, el libro sigue la receta.
2. **Por temas.** Sin receta, si alguna nota tiene `tema_numero` en sus propiedades, cada número es un tema y las secciones salen de `tipo` y `material`. Las notas sin `tema_numero` van a un tema final, «Otros materiales», y Prelo lo avisa.
3. **Por bloques.** Si ninguna nota tiene `tema_numero`, el cuaderno se organiza como antes: un bloque por subcarpeta, en el orden de la ruta de `index.md`.

## La receta

```prelo-libro
titulo: Recursos de computación en la nube
codigo: MP5161
lema: Linux, servidores EC2, balanceo, escalado automático y contenedores
color: "#d97706"
partes:
  - titulo: Linux para la nube
    temas:
      - titulo: "Linux: terminal, archivos, permisos y servicios"
        subtitulo: Apuntes 1 y 2 · Orientarse, usuarios, permisos, procesos y systemd
        numero: 1
        entender: ["04_Resumenes/explicado_facil/facil_01_*"]
        practicas: ["03_Practicas/Laboratorio_KVM/Preparacion*"]
        consultar: ["01_Teoria/01_FP/Apuntes_Linux/Apuntes_[12]_*"]
  - titulo: Cómputo en AWS
    temas:
      - titulo: EC2, EBS y AMI
        numero: 4
        autoevaluacion:
          - unidad_didactica: UD02
            material: cuestionario resuelto
        consultar:
          vídeos: ["01_Teoria/Videos/0[1-3] *"]
          resumen del PDF: ["01_Teoria/PDF/*"]
repaso_final:
  chuleta: ["04_Resumenes/chuleta_final*"]
  simulacro: ["02_Ejercicios/examenes/99_Simulacro/*"]
```

- **Secciones de un tema**, siempre en este orden, las escribas como las escribas: `resumen` (Resumen para el examen), `autoevaluacion`, `entender` (Para entender la práctica), `practicas` (Prácticas y entregas) y `consultar` (Para consultar).
- **`numero`** busca el resumen del tema: la nota con `tipo: resumen` y ese `tema_numero` que no sea una explicación sencilla, una chuleta ni un glosario. Una clave `resumen` lo sustituye.
- **Cada sección** es una lista de patrones de ruta relativos a la carpeta de la asignatura (`*` no cruza carpetas, `**` sí; `?` y `[12]` como en un terminal) o de filtros de propiedades (`unidad_didactica: UD02`); también admite las dos cosas mezcladas. Mayúsculas, tildes y guiones bajos no distinguen valores. Dentro de una sección, las notas siguen el orden de cada patrón y, dentro de un patrón, el orden natural de nombres.
- **Varias secciones del mismo tipo**: escribe un diccionario cuyas claves sean el detalle (`vídeos`, `resumen del PDF`). Se leen «Para consultar · vídeos». Un filtro suelto, sin lista, se tomaría como detalle; escríbelo siempre en una lista.
- **`repaso_final`** con `chuleta`, `glosario` y `simulacro` forma la última parte. Sin la clave, Prelo busca esas notas en la carpeta por `material` o por nombre. `repaso_final: false` la quita.
- Una nota que encajaría en dos secciones se queda en la primera, y Prelo lo avisa. Los `index.md` y la propia receta nunca entran. Prelo muestra las secciones vacías y cuántas notas de la carpeta se quedan fuera.

## En el Kobo

El libro empieza con una portada en JPEG de 1264×1680 (código, título, lema y color de la receta), una portada interior, el índice impreso por partes, temas y secciones y «Cómo usar este libro», que explica el orden de las secciones que trae ese libro y cómo funcionan las soluciones. Cada tema se abre con una portada que lista sus secciones; cada parte, con la lista de sus temas. Cada nota va en su propio archivo, con una línea «Tema N · tema · sección» encima del título. El índice del lector (también como `toc.ncx`, el que usa el Kobo) anida partes, temas y notas.

## Edición de repaso

Con **Crear también la edición de repaso** (activada por defecto), Prelo publica un segundo libro, «· Repaso», con el resumen y la autoevaluación de cada tema y la parte de repaso final. Su portada y su «Cómo usar este libro» lo indican. Si ningún tema tiene resumen ni autoevaluación, no se crea.

En cuestionarios y preguntas rápidas, los callouts plegados de pregunta o respuesta dejan «Ver solución N →» en su sitio, y la respuesta va al final de la nota con «← Volver a la pregunta».

## Nueva versión de un cuaderno

Cada edición es un libro distinto en el Kobo, para no sustituir a ciegas un libro subrayado. Cuando cambien tus notas, abre el menú de la edición en la biblioteca → **Nueva versión de este cuaderno**. Prelo vuelve a leer la carpeta y su receta, y cada libro nuevo sustituye a la edición anterior con el mismo título (el completo al completo, el repaso al repaso, cada tomo al suyo).

En la siguiente conexión del Kobo al Mac, el conector importa primero los subrayados de la versión anterior, la retira del lector y copia la nueva. La anterior se queda en la biblioteca, así que sus citas siguen enlazadas a sus notas. Se pierde la posición de lectura de la versión anterior.

Prelo solo pide retirar la anterior si estaba en el Kobo y la nueva viaja en esa misma conexión. Si la nueva no está en cola, o es un kepub que el conector todavía no copia, la anterior se queda y Prelo lo avisa. Si quitas la nueva de la cola o la eliminas antes de conectar el Kobo, la retirada de la anterior también se cancela. Las ediciones creadas antes de esta versión no guardan su carpeta: para ellas, crea el cuaderno desde la carpeta y retira la anterior en la pestaña Kobo.

## Formato Kobo (kepub)

La opción **Formato Kobo (kepub) · en pruebas** publica el cuaderno como `.kepub.epub`, que el Kobo abre con su propio motor: mejor maquetación y estadísticas por capítulo. Los subrayados vuelven a su nota igual que en un EPUB. Necesita el conector del Mac de esta versión; con uno anterior, el libro espera en la cola y Prelo indica que hay que actualizar el conector. Está desactivada por defecto hasta comprobarla en un Kobo físico.

## IA

El cuaderno sale sin IA por defecto: los resúmenes, la chuleta y el glosario de tu vault ocupan su lugar. Si la activas, añade una presentación, la entrada y los puntos clave de cada tema y un glosario, marcados como elaborados con IA. Nunca reordena un libro con receta.

## Límites

Sin IA, un tomo admite hasta 400 notas, 3.000.000 de caracteres, 600 imágenes y 400 megapíxeles con las imágenes reducidas a 1264 px de ancho. En la práctica, lo que lo limita son los 32 MB de imágenes que caben en una petición. Con IA, el tope de texto baja a 600.000 caracteres. Si no cabe, Prelo lo divide en tomos («· I», «· II») por temas completos.

Los cuadernos por temas necesitan el servicio 1.2.0.
