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

- `lib/api.ts`: base URL, `fetch`, JSON, errores.
- `lib/types.ts`: contratos de cuenta, evento, reserva, tiquete, empresa, finanzas, reseña y perfil.
- `lib/errors.ts`: interpretación de `detail` de FastAPI, errores por campo y mensajes de red.
- `lib/queryKeys.ts`: claves de caché.
- `hooks/events.ts`, `hooks/bookings.ts`, `hooks/company.ts`, `hooks/community.ts`: consultas y mutaciones.

Ningún componente llama a `fetch`. Las mutaciones invalidan las claves afectadas: eventos, detalle, reservas del cliente, recomendaciones, dashboard, finanzas y tiquete.

### Estado

- **Servidor:** TanStack Query. Se comparte entre rutas y se invalida después de cada mutación.
- **Sesión:** contexto de React con persistencia en `localStorage`. Guarda solo la cuenta; no guarda datos de negocio. No es autenticación.
- **Notificaciones:** contexto con cola máxima de tres avisos y `aria-live`.
- **Formularios:** estado local con validación explícita antes de enviar. Los errores del servidor se muestran junto al campo cuando FastAPI devuelve `loc`.

### Rutas

| Ruta | Componente |
|---|---|
| `/` | `HomePage` |
| `/eventos` | `EventsPage` |
| `/eventos/:eventId` | `EventDetailPage` |
| `/ingresar` | `AuthPage` |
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
- **Identidad por cuenta, no contraseña.** La interfaz explica que no hay autenticación real y permite recuperar la sesión con el ID.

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
- `tests/e2e-app.js`: 10 flujos con Playwright, API real y dos contextos de navegador (empresa y cliente). Cubre registro, publicación, reserva, tiquete, cancelación, favoritos, perfil, asistencia, reseña, gasto, finanzas, 404 y responsive.

## Limitaciones

- No hay autenticación ni autorización.
- No hay carga de imágenes; se usa una URL.
- No hay edición ni despublicación de eventos.
- No hay servicios adicionales, comunidad, seguimiento, monedas ni catálogo geográfico remoto.
- El servidor de producción debe configurar fallback SPA a `index.html`.
- Los datos del backend se pierden al reiniciar.
