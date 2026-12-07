# PRODUCT

EasyReserves es una plataforma para descubrir, organizar y reservar eventos y experiencias. Reúne dos experiencias en un mismo producto: una cartelera pública para clientes y una mesa de operación para empresas que organizan eventos.

## Propósito

Una persona que quiere salir necesita encontrar un plan, entender si quedan cupos, reservar y conservar un comprobante. Una empresa necesita publicar la fecha, controlar la ocupación, confirmar asistentes y revisar sus movimientos. EasyReserves conecta esas dos necesidades sin obligar a ninguna de las partes a usar una herramienta distinta para cada paso.

El producto debe transmitir confianza, cercanía, energía y facilidad de uso. La cartelera debe sentirse editorial y visual; la operación empresarial debe sentirse precisa y ordenada, sin perder la misma identidad.

## Usuarios

### Cliente

- Descubre eventos por ciudad, categoría, fecha y precio.
- Consulta la ficha completa de una experiencia.
- Reserva cupos con una modalidad y un descuento.
- Consulta y cancela sus reservas.
- Guarda tiquetes y eventos favoritos.
- Recibe recomendaciones a partir de su historial y su ciudad.
- Publica reseñas después de que la empresa confirme su asistencia.
- Mantiene un perfil público con la actividad que decide compartir.

### Empresa

- Registra la cuenta de la empresa y su perfil público.
- Publica eventos con fecha, lugar, precio, cupo, descripción e imagen.
- Consulta la ocupación y las reservas de cada evento.
- Confirma la asistencia de los titulares.
- Registra gastos y revisa ventas, cancelaciones y resultado operativo.
- Exporta las reservas de un evento a CSV.
- Consulta el perfil público de la empresa.

## Experiencias principales

1. **Descubrimiento.** La portada presenta la cartelera como un objeto editorial: un evento destacado, una lista de próximas fechas, ciudades con actividad y una invitación a publicar.
2. **Exploración.** La cartelera permite buscar, filtrar por ciudad, categoría y rango de fechas, y ordenar por fecha o precio.
3. **Detalle y reserva.** La ficha del evento combina el cartel, la información práctica, la empresa organizadora, las reseñas y un panel de reserva con el desglose del precio.
4. **Tiquete.** Después de reservar, el cliente recibe un tiquete con código, titular, evento, modalidad y estado. Se puede imprimir.
5. **Panel del cliente.** Reúne la próxima experiencia, las reservas, los favoritos, las recomendaciones y el perfil.
6. **Mesa de operación.** El panel de empresa prioriza el próximo evento, la ocupación, las reservas recientes y el resultado financiero. Las tablas y los filtros están pensados para trabajar, no para decorar.

## Principios de producto

- **La información correcta antes que el efecto.** Los estados de cupo, reserva y pago se muestran con su significado real.
- **Una acción, una respuesta.** Cada botón que parece operar ejecuta una llamada a la API o explica por qué no está disponible.
- **La empresa y el cliente comparten el mismo lenguaje.** Cambia la densidad y la jerarquía, no la identidad.
- **Los vacíos también están diseñados.** Una cartelera sin eventos, un panel sin reservas y un evento sin reseñas explican qué hacer a continuación.
- **Nada de éxito simulado.** Si una operación no llegó al servidor, la interfaz no la presenta como guardada.

## Alcance real de esta versión

La aplicación es un prototipo local. El backend persiste en SQLite durante el desarrollo y tiene un adaptador DynamoDB preparado para staging/producción. En desarrollo se elige una identidad local (`CLIENT`, `COMPANY` o `ADMIN`) y el backend emite un JWT firmado; en staging/producción se usa Cognito y se exige un grupo reconocido. El User Pool y la tabla DynamoDB reales todavía deben configurarse. Los pagos, las notificaciones y el despliegue en AWS no están implementados.

Las funcionalidades de hospedaje, transporte, vinculaciones entre empresas, seguimiento entre perfiles, catálogo geográfico remoto, conversión de monedas y edición de eventos no están disponibles en la API actual. No se muestran como si funcionaran. El detalle está en [docs/STATUS.md](docs/STATUS.md).

## Criterio de éxito

Una persona puede registrarse, encontrar un evento, reservar, ver su tiquete y cancelar sin salir de la aplicación. Una empresa puede registrarse, publicar un evento, ver la reserva, confirmar asistencia, registrar un gasto y revisar el resultado. Las dos experiencias se sienten parte del mismo producto y funcionan en escritorio y móvil.
