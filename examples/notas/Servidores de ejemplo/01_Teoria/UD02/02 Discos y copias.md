---
tipo: apunte
material: teoria
unidad_didactica: UD02
---
# Discos y copias

Los datos de un servidor viven en discos. Un disco puede fallar en cualquier momento, por eso se hacen copias de seguridad.

## Tipos de copia

- **Completa**: copia todos los datos cada vez.
- **Incremental**: copia solo lo que cambió desde la última copia.
- **Diferencial**: copia lo que cambió desde la última completa.

## La regla 3-2-1

Tres copias, en dos soportes distintos, una de ellas fuera del edificio.

> [!warning]- Error frecuente
> Guardar la copia en el mismo disco que los datos no protege de nada.
