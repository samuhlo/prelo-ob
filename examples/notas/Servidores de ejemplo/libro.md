# Libro de Servidores de ejemplo

Receta de Prelo: clic derecho en la carpeta → **Crear cuaderno de estudio**. Las secciones de cada tema salen siempre en el mismo orden; sin `repaso_final`, Prelo busca la chuleta, el glosario y el simulacro de la carpeta.

```prelo-libro
titulo: Servidores de ejemplo
codigo: SRV01
lema: Servidores, discos y copias de seguridad
color: "#256c70"
partes:
  - titulo: Fundamentos
    temas:
      - titulo: Servidores
        subtitulo: UD01 · Qué es un servidor y cómo se comunica
        numero: 1
        autoevaluacion:
          - unidad_didactica: UD01
            material: cuestionario resuelto
        consultar: ["01_Teoria/UD01/*"]
      - titulo: Discos y copias
        subtitulo: UD02 · Tipos de copia y la regla 3-2-1
        numero: 2
        entender: ["04_Resumenes/explicado_facil/facil_02_*"]
        practicas: ["03_Practicas/Copias/*.md"]
        consultar:
          apuntes: ["01_Teoria/UD02/*"]
```
