# Estado del proyecto

Este documento separa lo que existe de lo que está planificado. La aplicación ya tiene un frontend React conectado a la API; el backend sigue siendo un prototipo en memoria sin autenticación.

## Implementado

### Frontend

- Aplicación React 19 + Vite 6 + TypeScript con rutas de cliente.
- Sistema visual propio: papel cálido, tinta, cobalto, bermellón y lima; Bricolage Grotesque, Archivo e IBM Plex Mono.
- Portada editorial, cartelera con búsqueda y filtros, ficha de evento y panel de reserva.
- Registro de clientes y empresas, sesión local por identificador y perfil editable.
- Reserva con modalidad, cantidad, descuento y confirmación; validación final en el servidor.
- Tiquete imprimible con código, titular, evento, modalidad y estado.
- Panel del cliente: próxima experiencia, reservas, cancelación, favoritos, recomendaciones y reseñas.
- Mesa de operación: resumen, eventos, publicación, reservas, asistencia, finanzas, gastos y perfil.
- Tablas, filtros, exportación CSV, diálogos de confirmación, notificaciones, estados de carga, vacío y error.
- Diseño responsive con navegación móvil y comprobación de desbordamiento horizontal.
- Cliente HTTP centralizado, tipos de contrato, manejo de errores de FastAPI y TanStack Query para evitar llamadas duplicadas.
- Carteles SVG locales para los datos de demostración.

### Backend

- API FastAPI con 23 rutas para salud, usuarios, eventos, reservas, clientes, empresas, perfiles, recomendaciones, reseñas y favoritos.
- CORS configurable para Vite en desarrollo y preview.
- Modelos Pydantic de entrada para usuarios, eventos, reservas, reseñas y gastos.
- Separación en routers, servicios y repositorios en memoria.
- Reglas de reservas: descuentos por modalidad, mínimos de participantes y control de cupo.
- Cancelación por el titular con liberación de cupo y movimiento contable.
- Confirmación de asistencia por la empresa organizadora.
- Reservas por cliente y por empresa con datos de evento y nombres; sin correo ni documento en el panel.
- Finanzas por empresa y por evento, con ventas, cancelaciones, gastos y resultado.
- Reseñas solo para clientes con asistencia confirmada, una por evento.
- Favoritos idempotentes por cliente y evento.
- Perfil público sin correo, documento ni dirección.
- Registro y vista de cuenta filtrados para no devolver documento ni dirección.
- Recomendaciones con empresa, calificación y cupos disponibles.
- Handler de AWS Lambda mediante Mangum.
- 27 pruebas con `pytest`, incluidas pruebas HTTP del contrato con `TestClient`.
- Script de datos de demostración que usa la API real.

### Infraestructura y automatización

- Plantilla AWS SAM con una HTTP API y una función Lambda.
- Workflow de validación con `uv`, `pytest`, `pnpm --dir frontend install --frozen-lockfile`, comprobación de tipos, build y E2E con Playwright y ambos servicios.
- Dependencias del backend bloqueadas con `uv.lock`; dependencias del frontend con `pnpm-lock.yaml`.
- `backend/requirements.txt` no se versiona: se genera temporalmente desde `uv.lock` solo al empaquetar con SAM.
- Ejecución conjunta desde la raíz con `pnpm dev` y un orquestador Node multiplataforma.

## No implementado

- Autenticación y autorización reales. No hay Cognito, JWT ni validación de permisos.
- Persistencia compartida. El backend usa memoria; al reiniciar se pierden los datos.
- Pagos, cobros, reembolsos y conciliación bancaria.
- DynamoDB, S3, SNS, SQS, SES, CloudWatch y despliegue real en AWS.
- Carga de imágenes desde el dispositivo. El formulario acepta una URL.
- Edición, despublicación o cancelación de eventos.
- Servicios de hospedaje y transporte, vinculaciones entre empresas y solicitudes de servicio.
- Lista de espera (Waitlist) para eventos agotados.
- Panel administrativo y administración de empresas, propietarios y bitácora.
- Comunidad, seguidores y directorio de perfiles.
- Catálogo geográfico remoto y conversión de monedas.
- Exportación a Excel; solo existe CSV de reservas.
- Contabilidad fiscal certificada.
- CI/CD con OIDC hacia AWS. El workflow actual valida, no despliega.

## Arquitectura objetivo

La arquitectura acordada es serverless en AWS. No está implementada todavía y no se sustituye por una base de datos relacional:

1. API Gateway y AWS Lambda.
2. DynamoDB como base de datos principal.
3. Cognito para identidad, sesiones y grupos.
4. Autorización real por rol y propietario para clientes, empresas y administradores.
5. Reservas atómicas con control de concurrencia e idempotencia.
6. Cancelaciones consistentes y liberación controlada de disponibilidad.
7. Lista de espera para eventos sin cupo.
8. Panel administrativo.
9. Notificaciones desacopladas con SNS/SQS y, cuando corresponda, SES.
10. Observabilidad con CloudWatch, métricas y alarmas.
11. Infraestructura como código con AWS SAM y CI/CD con GitHub Actions y OIDC.

**PostgreSQL no forma parte de esta hoja de ruta.** Cambiar de DynamoDB exigiría una decisión arquitectónica explícita y una revisión de los requisitos originales.

## Problemas conocidos y prioridad

| Prioridad | Área | Problema | Impacto | Rama propuesta |
|---|---|---|---|---|
| P0 | Autorización | Los identificadores de cliente y empresa llegan en la petición y no se contrastan con un token. Cualquiera puede actuar como otro usuario. | Crítico | `fix/auth-idor` |
| P0 | Cupos | La disponibilidad se comprueba y después se actualiza. El bloqueo solo protege un proceso; varias instancias pueden sobrevender. | Crítico | `fix/booking-capacity-atomic` |
| P1 | Sesión | La sesión se guarda en `localStorage` y se recupera con el ID. No es autenticación. | Alto | `feat/authentication` |
| P1 | Tiquetes | `GET /bookings/{id}/ticket` es público y la cancelación acepta `customer_id` por query. | Alto | `fix/ticket-access` |
| P1 | Dinero | Precios y totales usan `float`; la moneda es texto libre y no hay validación ISO 4217. | Alto | `fix/money-precision` |
| P1 | Contabilidad | `recorded_sales` del dashboard suma ventas pendientes y no descuenta cancelaciones; el resumen financiero usa movimientos registrados, no cobros. | Alto | `fix/dashboard-sales-net` |
| P1 | Fechas | Una fecha sin zona se interpreta como UTC. No se validan fechas al reservar, cancelar o marcar asistencia. | Alto | `fix/datetime-aware` |
| P1 | Persistencia | Todos los datos se pierden al reiniciar el backend. | Alto | `feat/database` |
| P2 | Privacidad | El perfil público y el tiquete están filtrados, pero el ID de cuenta sigue siendo la única credencial. | Medio | `fix/account-privacy` |
| P2 | Recomendaciones | Las reservas canceladas cuentan como historial y bloquean eventos ya cancelados. | Medio | `fix/recommendations-status` |
| P2 | Asistentes | Al marcar una reserva como `COMPLETED` baja el contador de asistentes activos del panel. | Medio | `fix/attendance-metrics` |
| P2 | Contrato HTTP | No hay modelos de respuesta, paginación ni errores estables. | Medio | `refactor/api-contract` |
| P2 | Observabilidad | No hay logs estructurados, request id ni auditoría persistente. | Medio | `feat/observability` |
| P2 | Servicios | Hospedaje, transporte y vinculaciones no tienen modelo ni endpoints. | Medio | `feat/event-services` |
| P2 | Edición | No se puede editar ni despublicar un evento. | Medio | `feat/event-management` |
| P2 | SAM | `CodeUri: ../backend/` puede empaquetar `tests/`, `pyproject.toml` y `.venv`; falta un `.samignore` o un directorio de build. | Medio | `fix/sam-packaging` |
| P2 | Infraestructura | `iac/main.tf` y `app-deploy.yml` están vacíos. Se conservan y se completarán en una tarea aparte. | Medio | `feat/terraform-infrastructure` |
| P3 | Documentación | Mantener README, PRODUCT.md y DESIGN.md al día cuando cambie el producto. | Bajo | `docs/project-documentation` |

## Comprobaciones realizadas

- `uv run pytest`: 27 pruebas correctas.
- `uv run python -m compileall -q app`: sin errores.
- `pnpm --dir frontend typecheck`: sin errores.
- `pnpm --dir frontend build`: build de Vite correcto.
- E2E con Playwright y API real: 10 flujos correctos (registro de empresa, publicación de evento, registro de cliente, reserva, tiquete, cancelación, favoritos, perfil, asistencia, reseña, gasto, finanzas y responsive).
- Comprobación de desbordamiento horizontal en portada y cartelera a 390 px.
- Revisión visual de portada, cartelera, detalle, panel de cliente, panel de empresa y finanzas en escritorio y móvil.

## Diferencias con la versión anterior

- El frontend ya no guarda usuarios, eventos, reservas, reseñas ni movimientos en `localStorage`.
- Las reglas de negocio de reserva viven en el backend; el frontend solo muestra una previsualización y maneja los errores del servidor.
- La autenticación por correo y contraseña de demostración se retiró. Era ficticia y no protegía nada. La sesión ahora se identifica por el ID de la cuenta.
- Las funcionalidades que solo existían en el navegador (hospedaje, transporte, monedas, comunidad, duración, edición de eventos) no se presentan como operativas. Quedan documentadas como pendientes.
- `app.js`, `styles.css`, `script.js` y los módulos clásicos se retiraron al ser sustituidos por la aplicación React.
