# Autenticación y autorización

EasyReserves tiene dos proveedores de autenticación:

- `local`: exclusivo de `APP_ENV=local`; permite desarrollar sin Cognito ni AWS.
- `cognito`: obligatorio en `staging` y `production`.

La selección se hace con `AUTH_PROVIDER` en el backend y `VITE_AUTH_PROVIDER` en el frontend. El backend es la autoridad: si el frontend intenta usar el proveedor local fuera de un entorno local, las rutas locales no existen y el arranque del backend falla con una configuración inválida.

## Flujo general

```text
Frontend
  ├── Authorization: Bearer <access token>
  └── X-Cognito-Id-Token: <id token> (solo POST /auth/profile)
      └── FastAPI
          ├── selecciona el verificador según AUTH_PROVIDER
          ├── valida firma, emisor, audiencia, expiración y tipo de ambos tokens
          ├── exige el mismo sub en access e ID token
          ├── obtiene identidad y rol
          └── carga el perfil local por auth_subject
              └── comprueba rol y propiedad del recurso
```

Los routers y servicios no conocen el proveedor. Ambos producen el mismo `Principal` y las mismas dependencias de autorización.

## Desarrollo local

### Configuración

```bash
cp .env.local.example .env
cp frontend/.env.local.example frontend/.env
```

Backend:

```env
APP_ENV=local
AUTH_PROVIDER=local
FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173
```

Frontend:

```env
VITE_APP_ENV=local
VITE_AUTH_PROVIDER=local
VITE_API_URL=http://127.0.0.1:8000
```

No se necesitan `COGNITO_*` ni un User Pool. El backend es fail-closed: sin `APP_ENV=local` y `AUTH_PROVIDER=local` explícitos no habilita el proveedor local; por eso hay que copiar el archivo de entorno local.

### Identidades

El backend define tres identidades fijas:

| Clave | Rol | Perfil | Recursos iniciales |
|---|---|---|---|
| `client` | `CLIENT` | Valentina Ríos | Reserva de pareja en “Noche de jazz en el centro” |
| `company` | `COMPANY` | Casa Nómada Eventos | Dos eventos publicados |
| `admin` | `ADMIN` | Administración local | Acceso administrativo; sin panel visual todavía |

`GET /auth/local/identities` devuelve la lista para la pantalla de acceso. `POST /auth/local/login` recibe únicamente `{ "identity": "client" | "company" | "admin" }`; no acepta un rol libre. El backend busca la identidad y emite el token.

### Token local

- JWT HS256 firmado por el backend.
- Emisor `easyreserves-local`.
- Audiencia `easyreserves-local-api`.
- `token_use=access`.
- `auth_provider=local`.
- `sub`, `role`, `email`, `name`, `iat`, `exp`, `jti`.
- Expiración por defecto: 480 minutos (`LOCAL_AUTH_TTL_MINUTES`).

El secreto se toma de `LOCAL_AUTH_SECRET`, de `LOCAL_AUTH_SECRET_FILE` o se genera en `backend/.local/dev-auth-secret`. El archivo está ignorado por Git y es exclusivo de desarrollo; no se reutiliza para Cognito.

La verificación comprueba firma, emisor, audiencia, expiración, tipo de token, proveedor, sujeto conocido y coincidencia entre el rol del token y el rol definido en el backend. Un token local manipulado o expirado devuelve `401`.

### Protección contra producción

- `Settings.validate()` falla si `APP_ENV` es `staging` o `production` y `AUTH_PROVIDER=local`.
- Las rutas `/auth/local/*` solo se registran cuando el proveedor es local.
- El verificador local tiene un guard que devuelve `404` si se invoca fuera de local.
- El frontend marca error si `VITE_AUTH_PROVIDER=local` con `VITE_APP_ENV` distinto de `local`.
- El token local no tiene el emisor, la audiencia ni la firma de Cognito.

## Cognito en staging y producción

### Access token e ID token

La API usa el **access token** de Cognito como credencial de autenticación y autorización. La validación comprueba:

- Firma RS256 con JWKS del User Pool.
- `iss` del User Pool.
- `exp` e `iat`.
- `token_use=access`.
- `client_id` igual al App Client.
- Scopes requeridos (`COGNITO_REQUIRED_SCOPES`, por defecto `openid`).
- `sub`.
- `cognito:groups` con un grupo reconocido.

Un token sin grupo `CLIENT`, `COMPANY` o `ADMIN` recibe `403`. No se asigna `CLIENT` por ausencia de claims.

Por configuración, Cognito **no incluye** `email`, `email_verified` ni `name` en el access token. Esos atributos viven en el ID token y en UserInfo. Por eso el backend no los busca en el access token ni los acepta desde el cuerpo de la solicitud:

- El frontend envía el ID token en la cabecera `X-Cognito-Id-Token` **solo en `POST /auth/profile`**, además del access token en `Authorization: Bearer`. No se envía en reservas, eventos, favoritos, finanzas ni en el resto de operaciones.
- El backend valida el ID token con la misma JWKS y exige firma RS256, `iss`, `exp` e `iat`, `token_use=id`, `aud` igual al App Client, `sub` presente y **el mismo `sub` del access token**.
- El correo y `email_verified` se leen del ID token. Un correo solo se usa para crear o cambiar el perfil cuando `email_verified` es el booleano `true`; un claim ausente, `false`, un string `"true"` o cualquier otro tipo no cuentan como verificados.
- Un ID token con otro `sub`, otra audiencia, otro User Pool, expirado o firmado con otra clave produce `401`.
- El ID token **no** se acepta como único token en `Authorization`. La autorización por rol y scopes sigue dependiendo del access token; el ID token solo aporta atributos de identidad.
- Si la operación necesita el correo y no se recibe un ID token válido, la creación de perfil devuelve `422` y un cambio de correo no se aplica. `/auth/me` puede seguir funcionando con el access token si la cuenta ya existe.

Se evaluaron tres alternativas:

1. **UserInfo:** técnicamente válida, pero exige que el backend conozca el dominio de Cognito y haga una llamada HTTP adicional. Añade latencia y un modo de fallo de red; el backend actual no tiene `COGNITO_DOMAIN` configurado.
2. **ID token validado:** es la opción adoptada. El flujo OAuth recibe el ID token con los scopes `openid email profile`; se valida localmente y no requiere configuración adicional de Cognito.
3. **Claims personalizados en el access token:** exigiría un trigger de pre-token generation y configuración adicional del User Pool. No se justifica cuando el ID token ya contiene los atributos.

La verificación de correo no reemplaza la autorización por rol ni la propiedad de los recursos.

### Vinculación de cuentas

La identidad de la API se resuelve por `sub` y por el registro `AUTH#<subject>`. La coincidencia de correo no es suficiente para asociar una identidad con un perfil existente.

- Un usuario nuevo se crea solo si el access token incluye `sub` y el ID token incluye ese mismo `sub`, un `email` válido y `email_verified: true`.
- Si el correo ya pertenece a una cuenta sin ese `sub`, la API responde `409` y no modifica el perfil, el rol ni el `auth_subject` de la cuenta existente.
- Las cuentas heredadas requieren un mecanismo de recuperación o vinculación explícita; no se vinculan automáticamente por correo.
- Un cambio de correo de una cuenta ya vinculada solo se acepta si el nuevo correo está verificado y disponible; el bloqueo anterior se libera en la misma transacción.
- El rol se toma de los grupos autorizados del access token, nunca de un campo del cuerpo enviado por el frontend ni del ID token.
- El mecanismo pendiente para una cuenta heredada es una recuperación con prueba de control del correo o una vinculación administrativa auditada; no existe todavía y no se simula con una coincidencia de correo.

La verificación de correo no reemplaza la autorización por rol ni la propiedad de los recursos.

### Frontend

- `VITE_APP_ENV=staging|production`.
- `VITE_AUTH_PROVIDER=cognito`.
- `VITE_COGNITO_SCOPES` debe incluir `openid email profile`; sin el scope `email`, el ID token no trae el correo y el perfil no se puede crear o cambiar.
- OAuth Authorization Code + PKCE contra el Hosted UI.
- `/auth/callback` intercambia el código.
- El access token se envía en `Authorization`; el ID token se envía en `X-Cognito-Id-Token` solo en `POST /auth/profile`; el refresh token queda en `sessionStorage`.
- `GET /auth/me` carga el perfil local; si no existe, `/completar-perfil` lo crea con `POST /auth/profile`, que exige un ID token válido con el mismo `sub` para crear el perfil o cambiar el correo.
- En cada inicio de sesión se genera un `nonce` aleatorio de 256 bits con `crypto.getRandomValues`. Se guarda junto con `state`, `code_verifier` y `returnTo`, se envía en el parámetro `nonce` del authorize y se elimina después del intercambio. Al recibir el ID token, el frontend compara su claim `nonce` con el valor guardado; si falta o no coincide, rechaza la respuesta y no guarda los tokens. El refresh no reautentica y no vuelve a validar `nonce`.
- El `nonce` es una defensa contra replay/mezcla de respuestas. La validación criptográfica del ID token sigue siendo responsabilidad del backend.
- Ni el access token ni el ID token se escriben en logs, consola, trazas ni mensajes de error. Los errores de autenticación son genéricos y no repiten el valor del token.
- `VITE_COGNITO_GOOGLE_ENABLED=true` muestra el botón «Continuar con Google». La bandera solo controla la interfaz; Cognito y el backend siguen validando el flujo y los tokens.
- Un `401` intenta refresh una vez; si falla, limpia la sesión. Un `403` se muestra como falta de permisos.

### Sesiones y almacenamiento

- El access token y el ID token viven en memoria; el refresh token queda en `sessionStorage`. No se usa `localStorage` para identidad ni permisos.
- El refresh se intenta 30 segundos antes de la expiración. Si falla, se limpian los tokens y el estado OAuth; un `401` reintenta el refresh una sola vez.
- El cierre de sesión limpia la memoria y `sessionStorage` antes de redirigir al logout de Cognito.
- `state`, `code_verifier` y `nonce` son de un solo uso. Un callback repetido no puede reutilizarlos.
- Si el callback obtiene tokens pero el perfil no queda utilizable (`403` sin grupo, `409` por correo en otra cuenta o error de API), se limpian los tokens; no se conserva una sesión a medias. El caso `404` se conserva solo para completar el perfil.
- El BFF con cookies `HttpOnly`, `Secure` y `SameSite` no está implementado. Exigiría sesión de servidor, CSRF, cambios de API, dominio y despliegue. El riesgo residual es el acceso al refresh token por XSS. Cada pestaña mantiene su propia sesión de `sessionStorage`; el cierre de sesión no se propaga a otras pestañas.
- La sesión no tiene un timeout por inactividad adicional al del refresh token de Cognito. La duración se controla en el App Client.

### Inicio de sesión con Google mediante Cognito

La arquitectura es **Google → Amazon Cognito → EasyReserves**. El backend no recibe tokens de Google, no intercambia códigos con Google y no habla con Google Cloud. Cognito sigue siendo el proveedor central y emite los tokens que la API valida.

La plantilla SAM declara, solo cuando existen `GoogleClientId` y `GoogleClientSecret`:

- `GoogleIdentityProvider` (`AWS::Cognito::UserPoolIdentityProvider`) con `ProviderType: Google` y scopes `openid email profile`.
- `ProviderDetails` con `client_id` y `client_secret` tomados de parámetros del despliegue. `GoogleClientSecret` usa `NoEcho` y debe venir de un secreto del entorno de GitHub o del mecanismo de secretos equivalente; no se versiona.
- `AttributeMapping`: `email`, `email_verified`, `name`, `given_name`, `family_name` y `picture` desde los claims de Google. No se mapean grupos ni roles ni se usa `username` como correo; Cognito deriva el username federado y el backend usa el `sub` y el claim `email` del token.
- Un App Client específico con `SupportedIdentityProviders: [COGNITO, Google]`, Authorization Code y los mismos callbacks, logout y scopes. Si Google no está configurado, el App Client base solo admite `COGNITO`.
- El App Client activo cambia cuando se habilita Google. El backend recibe el `COGNITO_APP_CLIENT_ID` activo desde SAM y el frontend debe usar el `UserPoolClientId` de la salida del stack como `VITE_COGNITO_CLIENT_ID`. Las sesiones emitidas con el App Client anterior deben volver a iniciar sesión después del cambio.

Configuración externa necesaria:

1. Crear un OAuth client de tipo **Web application** en Google Cloud.
2. Registrar como redirect URI autorizada `https://<CognitoDomainPrefix>.auth.<region>.amazoncognito.com/oauth2/idpresponse`. No se registra el callback directo de EasyReserves.
3. Configurar los scopes `openid`, `email` y `profile`.
4. Guardar el Client ID y el Client Secret como secretos del GitHub Environment (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`) o pasarlos como parámetros SAM `GoogleClientId` y `GoogleClientSecret`.
5. Desplegar SAM con ambos parámetros y poner `VITE_COGNITO_GOOGLE_ENABLED=true` en el build del frontend; es una variable de build, así que requiere reconstruir el frontend. Sin ambos parámetros, el proveedor no se crea; el botón permanece oculto mientras la bandera no sea `true`.

Flujo:

1. El usuario pulsa «Continuar con Google».
2. `beginLogin` genera `state`, `code_verifier` y `nonce`, y agrega `identity_provider=Google` a la URL de autorización de Cognito.
3. Cognito redirige a Google y recibe la respuesta en `/oauth2/idpresponse`.
4. Cognito devuelve el código al callback de EasyReserves; el frontend intercambia el código con PKCE y valida `nonce`.
5. La API valida el access token, el ID token y la coincidencia de `sub`. El rol sale de `cognito:groups`; Google no puede asignar `CLIENT`, `COMPANY` ni `ADMIN`.

Escenarios de cuenta:

| Escenario | Comportamiento |
|---|---|
| Google nuevo | Cognito crea una identidad federada. El backend no crea perfil hasta que la cuenta tenga un grupo reconocido y un correo verificado. Un operador asigna `CLIENT`; después se completa el perfil. |
| Cuenta de contraseña existente con el mismo correo | Cognito no se configura para vincular automáticamente. Si crea una identidad federada separada, la API responde `409` por conflicto de correo; si Cognito rechaza el duplicado, el callback muestra el error. En ningún caso se modifica la cuenta existente. |
| Cuenta heredada con el mismo correo | La API responde `409`; no hay apropiación ni vinculación automática. |
| Correo de Google no verificado | El backend no lo usa: creación `422`, cambio de correo no aplicado. |
| Identidad externa ya registrada | Se resuelve por `sub`; si el correo cambió y está verificado se actualiza, si pertenece a otra cuenta se rechaza. |
| Intento de vincular dos identidades | No se implementa vinculación automática ni `AdminLinkProviderForUser`. Requiere prueba de control de ambas identidades y una operación auditada, todavía pendiente. |

La asignación de grupos sigue siendo manual en Cognito. Google no otorga roles y el frontend no puede elegirlos.

### Roles

| Grupo | Rol efectivo | Alcance |
|---|---|---|
| `ADMIN` | `ADMIN` | Acceso administrativo según cada ruta; prioridad máxima. |
| `COMPANY` | `COMPANY` | Su empresa, eventos, reservas, finanzas y asistencia. |
| `CLIENT` | `CLIENT` | Sus reservas, tiquetes, favoritos, recomendaciones y reseñas. |
| Sin grupo | — | `403`; no hay rol implícito. |

La asignación de grupos se hace en Cognito. El registro público no debe permitir elegir `COMPANY` o `ADMIN`; un operador los asigna.

## Endpoints

Públicos:

- `GET /health`
- `GET /events`
- `GET /events/{id}`
- `GET /profiles/{id}`
- `GET /events/{id}/reviews`

Autenticados:

- `GET /auth/me`
- `POST /auth/profile` (solo Cognito; crea el perfil local y exige un ID token válido)
- `GET/PATCH /users/{id}`: el propio usuario o `ADMIN`
- `POST /events`: solo `COMPANY`
- `POST /events/{id}/bookings`: solo `CLIENT`
- `POST /bookings/{id}/cancel`: solo el cliente titular
- `GET /bookings/{id}/ticket`: titular, empresa organizadora o `ADMIN`
- `GET /clients/{id}/bookings`: el propio cliente o `ADMIN`
- `GET/POST/DELETE /clients/{id}/favorites...`: solo el cliente propietario
- `GET /clients/{id}/recommendations`: solo el cliente propietario
- `GET /companies/{id}/dashboard|bookings|finance`: la empresa propietaria o `ADMIN`
- `POST /companies/{id}/events/{id}/expenses`: la empresa propietaria o `ADMIN`
- `POST /companies/{id}/bookings/{id}/attendance`: la empresa propietaria o `ADMIN`
- `POST /events/{id}/reviews`: solo `CLIENT` con asistencia confirmada

Solo en local:

- `GET /auth/local/identities`
- `POST /auth/local/login`

## Variables

Backend:

- `APP_ENV`: `local`, `staging` o `production`.
- `AUTH_PROVIDER`: `local` o `cognito`.
- `FRONTEND_ORIGINS`.
- `COGNITO_REGION`.
- `COGNITO_USER_POOL_ID`.
- `COGNITO_APP_CLIENT_ID`.
- `COGNITO_REQUIRED_SCOPES`.
- `LOCAL_AUTH_TTL_MINUTES` (opcional).
- `LOCAL_AUTH_SECRET` / `LOCAL_AUTH_SECRET_FILE` (opcionales en local).

Frontend:

- `VITE_APP_ENV`.
- `VITE_AUTH_PROVIDER`.
- `VITE_API_URL`.
- `VITE_COGNITO_REGION`.
- `VITE_COGNITO_USER_POOL_ID`.
- `VITE_COGNITO_CLIENT_ID`.
- `VITE_COGNITO_DOMAIN`.
- `VITE_COGNITO_REDIRECT_URI`.
- `VITE_COGNITO_LOGOUT_URI`.
- `VITE_COGNITO_SCOPES`.
- `VITE_COGNITO_GOOGLE_ENABLED` (`true` solo después de habilitar Google en Cognito).

No hay secretos ni credenciales reales en el repositorio. `GoogleClientSecret` es un parámetro SAM `NoEcho` que se pasa desde un secreto del entorno de despliegue; no es una variable del frontend ni del `.env` del backend.

## Configuración manual de AWS

1. Crear User Pool con email y verificación.
2. Crear App Client público sin secreto, flujo `code`.
3. Configurar dominio Hosted UI.
4. Registrar callback y logout de staging/producción.
5. Crear grupos `CLIENT`, `COMPANY`, `ADMIN`.
6. Asignar grupos manualmente.
7. Configurar CORS con el origen real, `Authorization`, `Idempotency-Key` y `X-Cognito-Id-Token`.
8. Para Google, crear el OAuth client Web, registrar el redirect URI de Cognito, cargar `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` como secretos del environment y desplegar SAM con `GoogleClientId`/`GoogleClientSecret`.
9. Cargar variables por entorno; nunca reutilizar el User Pool de producción en local.
10. Desplegar SAM solo cuando se autorice; no se ha desplegado.

La plantilla SAM declara User Pool, App Client base y App Client con Google, dominio, grupos, CORS y autorizador JWT. El proxy de FastAPI sigue validando el access token en la Lambda; el autorizador de API Gateway queda preparado para separar rutas públicas y privadas.

## Limites actuales

- La identidad sale de los tokens validados y los IDs de ruta se contrastan con el perfil.
- SQLite y DynamoDB implementan los bloqueos de correo y subject; DynamoDB no se validó contra AWS.
- La vinculación de cuentas heredadas queda pendiente de un mecanismo de recuperación explícito.
- La sesión de Cognito se guarda en `sessionStorage`; un BFF con cookies HttpOnly queda pendiente. El riesgo residual es XSS; no se implementó un BFF parcial.
- La API usa el ID token para los atributos de identidad; UserInfo no está implementado y no se añade una llamada de red al backend.
- Google está preparado en SAM, pero no se validó contra Google Cloud ni contra un User Pool real. La asignación de `CLIENT` a usuarios nuevos sigue siendo manual.
- No se implementa vinculación automática entre una cuenta de contraseña y una identidad Google; los correos coincidentes no se fusionan.
- Las pestañas no comparten sesión: cada una mantiene su propio refresh token en `sessionStorage` y el logout no se propaga entre pestañas.
