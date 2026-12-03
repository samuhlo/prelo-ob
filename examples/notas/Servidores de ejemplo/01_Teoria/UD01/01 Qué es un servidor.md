---
tipo: apunte
material: teoria
unidad_didactica: UD01
---
# Qué es un servidor

Un servidor es un equipo que ofrece un servicio a otros equipos de la red. Puede ser una máquina física o una máquina virtual.

## Componentes

Todo servidor tiene procesador, memoria, almacenamiento y red. La capacidad de cada uno limita lo que puede atender a la vez.

![[esquema-servidor.png]]

## Cómo se comunica

```mermaid
flowchart LR
  Cliente --> Servidor
  Servidor --> Disco
```

El cliente envía una petición y el servidor responde. Si el servidor se queda sin memoria, las respuestas se retrasan.

> [!tip] Recuerda
> Un servidor sin red no sirve a nadie.
