Prelo 1.1.1 corrige los EPUB que se quedaban en cola sin llegar nunca al Kobo.

- **Envíos al Kobo.** Si el último inventario del lector lo hizo un conector anterior a 1.0, el servicio aceptaba subidas y retiradas para su identidad antigua, que el conector actual ya no usa: la orden seguía pendiente sin avisar. Ahora Prelo pide conectar el Kobo al Mac una vez antes de aceptar el cambio. Al actualizar el servidor, las órdenes atascadas de ese modo pasan a fallidas con un aviso; descártalas en «Próxima conexión» y vuelve a enviar esos EPUB.

Actualiza el plugin y después el servidor desde el aviso de Prelo o desde Ajustes («Actualizar servidor»): la corrección está en el servicio. No cambian datos persistidos, identificadores de notas, ediciones ni citas, ni el formato de la biblioteca.

**Límite aceptado para esta beta personal:** el propietario ha dispensado expresamente para 1.1.1 las cuatro comprobaciones manuales (instalación en otro Mac limpio, actualización en Obsidian real, ida y vuelta USB con Kobo físico y recuperación de biblioteca). Ninguna se presenta como superada; la última aceptación física es la de 1.0.2. Pasan las pruebas automáticas en macOS, Windows y Linux. Consulta docs/validacion-publica.md.
