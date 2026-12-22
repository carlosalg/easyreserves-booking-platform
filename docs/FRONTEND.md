# Frontend

Aplicación React con Vite y TypeScript. Sustituyó el frontend clásico de `app.js` y las capas que reasignaban funciones globales. La nueva estructura separa páginas, componentes, hooks, API y estilos para que varias personas puedan trabajar sin compartir un archivo central.

## Decisión de arquitectura

Se eligió React + Vite + TypeScript por estas razones:

- El producto tiene dos experiencias con estado y rutas propias (cliente y empresa) que se benefician de componentes y rutas declarativas.
- La comunicación con FastAPI necesita estados de carga, error, caché e invalidación; TanStack Query resuelve eso sin duplicar lógica.
- TypeScript permite reflejar los contratos reales del backend y detectar campos inventados o mal escritos.
- Vite ofrece desarrollo rápido y un build estático que puede servirse desde S3/CloudFront.
- No se introdujo Next.js ni SSR: no hay necesidad de renderizado en servidor para este prototipo.

## Estructura

```text
frontend/src/
├── components/
│   ├── booking/       BookingPanel, TicketCard
│   ├── company/       tablas, resumen financiero, gastos, cabecera
│   ├── events/        cartel, ficha, filtros, reseñas
│   ├── layout/        cabecera pública, pie, layout de empresa, logo
│   └── ui/            botones, campos, diálogo, badges, estados
├── hooks/             consultas y mutaciones por dominio
├── lib/               api, tipos, formato, validación, filtros, CSV
├── pages/             rutas públicas y de empresa
├── state/             sesión y notificaciones
├── styles/            tokens, base, layout, controles, contenido y páginas
├── App.tsx            rutas y providers
└── main.tsx           entrada
```

### API

- `lib/api.ts`: base URL, `fetch`, JSON, errores, access token en `Authorization`, ID token en `X-Cognito-Id-Token` solo en `POST /auth/profile` e `Idempotency-Key` en operaciones críticas.
- `lib/idempotency.ts`: generación de claves por acción, con `crypto.randomUUID` y fallback.
- `lib/types.ts`: contratos de cuenta, evento, reserva, tiquete, empresa, finanzas, reseña y perfil.
- `lib/auth-config.ts`: selección `local`/`cognito` y validación del ambiente del frontend.
- `lib/local-auth.ts`: token local en `sessionStorage` (solo desarrollo).
- `lib/cognito.ts`: OAuth PKCE, callback, refresh, logout y selección del proveedor Google contra Cognito.
- `lib/errors.ts`: interpretación de `detail` de FastAPI, errores por campo y mensajes de red.
- `lib/queryKeys.ts`: claves de caché.
- `hooks/events.ts`, `hooks/bookings.ts`, `hooks/company.ts`, `hooks/community.ts`: consultas y mutaciones.

Ningún componente llama a `fetch`. Las mutaciones invalidan las claves afectadas: eventos, detalle, reservas del cliente, recomendaciones, dashboard, finanzas y tiquete.

### Estado

- **Servidor:** TanStack Query. Se comparte entre rutas y se invalida después de cada mutación.
- **Sesión:** contexto de React con proveedor `local` o `cognito`. En local se elige una identidad fija y el token se guarda en `sessionStorage`. En Cognito se usa OAuth PKCE con `state` y `nonce`; el access token y el ID token viven en memoria, el refresh token en `sessionStorage` y el `nonce` se elimina al completar el intercambio. El perfil se consulta en `/auth/me` y nunca se usa `localStorage` para identidad ni permisos. «Continuar con Google» se muestra solo con `VITE_COGNITO_GOOGLE_ENABLED=true` y usa `identity_provider=Google` en el authorize de Cognito.
- **Notificaciones:** contexto con cola máxima de tres avisos y `aria-live`.
- **Formularios:** estado local con validación explícita antes de enviar. Los errores del servidor se muestran junto al campo cuando FastAPI devuelve `loc`.
- **Idempotencia:** `hooks/useIdempotencyKey.ts` conserva un UUID por alcance lógico. Un reintento de la misma acción reutiliza la clave; una acción distinta genera otra. La clave se descarta al confirmar el éxito y no se guarda en `localStorage`.
- **Ciclo de vida:** el backend envía `is_started`, `is_finished`, `ends_at`, `timezone`, `can_cancel`, `can_attend` y sus motivos. El panel del cliente oculta la cancelación fuera de plazo; la mesa de empresa oculta la asistencia fuera de ventana. El diálogo de cancelación acepta un motivo opcional. El frontend no replica las reglas.
- **Zonas horarias:** el formulario de evento pide inicio, finalización y zona IANA. Las horas se envían como hora local de pared y el backend las interpreta; las fechas se muestran con el `timeZone` del evento. Los eventos antiguos sin zona se muestran en UTC con la indicación de que no está definida.

### Rutas

| Ruta | Componente |
|---|---|
| `/` | `HomePage` |
| `/eventos` | `EventsPage` |
| `/eventos/:eventId` | `EventDetailPage` |
| `/ingresar` | `AuthPage` |
| `/auth/callback` | `AuthCallbackPage` |
| `/completar-perfil` | `ProfileCompletionPage` |
| `/panel` | `ClientPage` |
| `/perfil` | `AccountProfilePage` |
| `/perfiles/:userId` | `PublicProfilePage` |
| `/tiquete/:bookingId` | `TicketPage` |
| `/empresa` | `CompanyDashboardPage` |
| `/empresa/eventos` | `CompanyEventsPage` |
| `/empresa/eventos/nuevo` | `CreateEventPage` |
| `/empresa/eventos/:eventId` | `CompanyEventPage` |
| `/empresa/reservas` | `CompanyBookingsPage` |
| `/empresa/finanzas` | `CompanyFinancePage` |
| `/empresa/perfil` | `AccountProfilePage` |

La mesa de empresa usa `CompanyLayout`, que exige una cuenta `COMPANY`; el panel de cliente exige `CLIENT`. Si el rol no coincide, se muestra una explicación y un enlace al panel correcto.

## Sistema de diseño

La dirección completa está en [DESIGN.md](../DESIGN.md). En código:

- `styles/tokens.css`: colores, tipografía, escala, espacio, radios, sombras y foco.
- `styles/base.css`: reset, selección, scrollbar, foco, movimiento reducido.
- `styles/layout.css`: cabecera, pie, mesa de empresa y estructura de página.
- `styles/components.css`: botones, campos, badges y encabezados.
- `styles/content.css`: carteles, fichas, filtros, diálogo, tablas y tiquete.
- `styles/components-company.css`: reserva, reseñas, finanzas y bloques de empresa.
- `styles/pages.css`: portada, detalle, autenticación, paneles, perfil y responsive.

Las fuentes se empaquetan con `@fontsource` para que el build no dependa de Google Fonts.

## Decisiones de interfaz

- **Cartelera, no plantilla de administración.** La portada y la exploración usan imágenes grandes, tipografía editorial y listas de fechas. No hay una cuadrícula de tarjetas idénticas como estructura principal.
- **Mesa de operación, no dashboard genérico.** El panel de empresa usa una barra lateral oscura, cifras alineadas, tablas y bloques de color puntuales. Los indicadores provienen de la API.
- **Sin éxito simulado.** Cada acción envía una petición. Si el backend falla, se muestra el error y no se cambia el estado local como si hubiera funcionado.
- **Estados diseñados.** Carga con esqueletos, vacío con acción, error con reintento, confirmación con consecuencia y notificación con tono.
- **Tiquete propio.** El código se presenta como un comprobante, con talón, sello de estado y diseño de impresión.
- **Identidad verificada, no UUID.** En local se elige una identidad definida en el backend; en producción se delega en Cognito. La interfaz muestra los estados de configuración y sesión y no permite recuperar una cuenta pegando un identificador. Google es una opción del mismo flujo Cognito, no un callback ni un SDK paralelo.

## Accesibilidad

- Regiones semánticas (`header`, `nav`, `main`, `footer`), un solo `h1` por página y jerarquía de encabezados.
- Enlace para saltar al contenido.
- Foco visible, navegación por teclado y diálogos con foco atrapado y Escape.
- Etiquetas asociadas, `aria-invalid`, `role="alert"`, `aria-live` y `aria-pressed`.
- Contraste AA en texto y controles; los estados no dependen solo del color.
- `prefers-reduced-motion` desactiva animaciones.

## Pruebas

- `pnpm --dir frontend typecheck`: TypeScript estricto.
- `pnpm --dir frontend build`: Vite.
- `tests/oidc-nonce.test.mts` y `tests/auth-request.test.mts`: pruebas unitarias locales de generación/validación de `nonce`, selección de Google, bandera de configuración y política que envía el ID token solo a `POST /auth/profile`. Se ejecutan con `test:unit`, sin Cognito, y requieren Node.js 22.6 o superior por `--experimental-strip-types`.
- `tests/e2e-auth-local.js`: flujo de autenticación local con Playwright. Requiere API y frontend en marcha.

## Limitaciones

- En local se usa el proveedor de desarrollo; en staging/producción se exige Cognito configurado.
- No hay carga de imágenes; se usa una URL.
- No hay edición ni despublicación de eventos.
- No hay servicios adicionales, comunidad, seguimiento, monedas ni catálogo geográfico remoto.
- El servidor de producción debe configurar fallback SPA a `index.html`.
- En local los datos persisten en SQLite; en AWS el adaptador DynamoDB está pendiente de validar.
- La clave de idempotencia se pierde al recargar la página; un reintento manual posterior se considera una acción nueva.
- No hay panel administrativo; la excepción de cancelación administrativa se ejerce por API.
- No hay vista de notificaciones. El Outbox se consulta y procesa con el comando local `python -m app.cli.notifications`.
- `ApiError` conserva `correlationId` desde `X-Correlation-ID`; no se muestra por defecto para no alterar los mensajes actuales ni añadir ruido visual.
