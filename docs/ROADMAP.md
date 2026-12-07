# Trabajo pendiente

El proyecto funciona en local con SQLite y autenticación de desarrollo. La infraestructura AWS está preparada en código, pero necesita configuración y validación antes de operar en staging o producción. Este documento resume el trabajo pendiente por área, sin sustituir las decisiones de producto.

## Prioridad alta

### Identidad y sesiones

- Crear el User Pool, App Client, dominio, grupos y URLs de callback/logout reales.
- Configurar Google Cloud y desplegar el IdP de Google en Cognito con `GoogleClientId`/`GoogleClientSecret`.
- Definir el proceso operativo para asignar `CLIENT` a usuarios nuevos, incluidos los federados de Google.
- Resolver la recuperación y vinculación explícita de cuentas heredadas; no fusionar cuentas por correo.
- Validar access token, ID token, `nonce`, refresh, logout y CORS contra Cognito real.
- Evaluar un BFF con cookies `HttpOnly`, `Secure` y `SameSite` para retirar el refresh token de `sessionStorage`.
- Definir propagación de logout entre pestañas y un timeout de inactividad si el producto lo requiere.

### Persistencia y transacciones

- Validar DynamoDB real: `TransactWriteItems`, condiciones de versión, bloqueos de identidad y manejo de conflictos.
- Ejecutar la migración de bloqueos históricos con un export real y resolver correos o subjects duplicados.
- Validar la lectura compatible de eventos antiguos y la migración SQLite en un entorno controlado.
- Definir respaldo, recuperación y retención de datos para producción.

### Dinero y ciclo de vida

- Definir si la reserva se confirma antes o después del pago.
- Definir política de cancelación, reembolso y responsabilidad de la empresa.
- Usar `Decimal` o unidades menores y validar moneda ISO 4217.
- Separar ventas confirmadas, pendientes y canceladas en finanzas y dashboard.

## Prioridad media

### Producto

- Edición y despublicación de eventos.
- Servicios de hospedaje y transporte.
- Lista de espera para eventos agotados.
- Panel administrativo y administración de empresas.
- Comunidad, seguidores y directorio de perfiles.
- Catálogo geográfico remoto y conversión de monedas.
- Carga de imágenes con S3 y URLs prefirmadas.
- Exportación a Excel además de CSV.

### Infraestructura y operación

- Inicializar el backend remoto de Terraform y aplicar políticas mínimas a los roles OIDC.
- Configurar GitHub Environments, branch protection y aprobación de producción.
- Validar SAM, Cognito, API Gateway, Lambda, DynamoDB y CloudWatch en una cuenta de staging.
- Configurar SNS/SQS/SES, DLQ, alarmas y retención de logs cuando exista un entorno real.
- Revisar costos y límites de los recursos antes de habilitar producción.

### Pruebas

- Añadir pruebas E2E para los flujos generales del contrato actual.
- Añadir pruebas de integración reales para Cognito, Google y DynamoDB.
- Añadir regresión visual y pruebas de accesibilidad para las páginas principales.
- Verificar la migración y los cambios de zona horaria/DST en ejecución.

## Preguntas abiertas

1. ¿La reserva queda confirmada antes o después del pago?
2. ¿Qué ventana de cancelación aplica y con qué reembolso?
3. ¿La empresa puede cancelar un evento? ¿Qué ocurre con las reservas activas?
4. ¿Los descuentos son acumulables con otras promociones?
5. ¿Cuál es el máximo de participantes por modalidad además del mínimo?
6. ¿El descuento se aplica por persona o al total?
7. ¿La duración del evento cambia el precio del evento o solo el de hospedaje y transporte?
8. ¿Los servicios de hospedaje y transporte requieren aceptación de la empresa?
9. ¿Qué moneda se usa para liquidar y cómo se registra la tasa de cambio?
10. ¿Qué datos personales se conservan y durante cuánto tiempo?
