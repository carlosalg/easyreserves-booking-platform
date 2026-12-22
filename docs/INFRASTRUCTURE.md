# Infraestructura

## Estado real

La infraestructura está **definida en código**, pero **no desplegada**. No existe
un entorno AWS real de EasyReserves. Terraform tiene lockfiles y configuración
local; SAM no se validó ni se desplegó y no se crearon recursos AWS.

Local sigue siendo SQLite + autenticación local y no requiere AWS.

## Propietarios

| Recurso | Propietario | Estado |
|---|---|---|
| User Pool, App Client, dominio, grupos e IdP Google de Cognito | SAM | Definido; no desplegado |
| HTTP API y autorizador JWT | SAM | Definido; no desplegado |
| Lambda `easyreserves-api-<env>` | SAM | Definida; no desplegada |
| Rol de ejecución Lambda y permisos DynamoDB | SAM | Definido; no desplegado |
| Log group `/aws/lambda/easyreserves-api-<env>` | SAM | Definido; no desplegado |
| Tabla DynamoDB `easyreserves-<env>` y GSIs | SAM | Definida; no desplegada |
| Bucket S3 del estado Terraform | Terraform bootstrap | Definido; no creado |
| Tabla DynamoDB de bloqueo del estado | Terraform bootstrap | Definida; no creada |
| Proveedor OIDC de GitHub | Terraform shared | Definido; no creado |
| Roles GitHub Actions de staging/producción | Terraform environments | Definidos; sin políticas |
| Alarmas CloudWatch | Ninguna | No definidas como recursos |
| SES, SQS, EventBridge | Ninguna | No definidos |
| S3 de imágenes/frontend, CloudFront | Ninguna | No definidos |
| NAT Gateway, ALB, RDS, EC2, VPC | Ninguna | No definidos y no necesarios para el diseño actual |

Un recurso tiene un único propietario. SAM no declara el estado de Terraform ni
los roles OIDC; Terraform no declara recursos de aplicación.

## Dependencias

```text
Terraform bootstrap/state
  └── bucket S3 + tabla de bloqueo

Terraform shared/oidc
  └── proveedor OIDC de GitHub
      └── Terraform environments/staging
      └── Terraform environments/production
          └── roles OIDC (sin políticas)

AWS SAM
  ├── Cognito
  ├── API Gateway HTTP API
  ├── Lambda
  │   └── DynamoDB
  └── CloudWatch Logs (log group de Lambda)
```

Terraform no es necesario para ejecutar local. SAM no se usa en local.

## SAM

`infrastructure/template.yaml` define:

### Cognito

- User Pool con email como usuario y verificación automática.
- Protección contra eliminación configurable (`ACTIVE` por defecto).
- Contraseña mínima de 10 caracteres, mayúsculas, minúsculas, números y símbolos.
- App Client SPA sin secreto, flujo Authorization Code + PKCE, refresh habilitado. Cuando Google está configurado se crea un App Client específico con `SupportedIdentityProviders: [COGNITO, Google]`; sin Google se conserva el App Client solo `COGNITO`.
- Proveedor `AWS::Cognito::UserPoolIdentityProvider` de Google, condicionado a `GoogleConfigured`. Mapea `email`, `email_verified`, `name`, `given_name`, `family_name` y `picture`; no mapea roles.
- Dominio Hosted UI.
- Grupos `CLIENT`, `COMPANY` y `ADMIN`.
- URLs de callback y logout parametrizadas.
- `GoogleClientId` y `GoogleClientSecret` como parámetros SAM. El secreto usa `NoEcho` y se pasa desde el secreto del GitHub Environment; no se versiona.

### API Gateway y Lambda

- HTTP API con CORS restringido por `FrontendOrigin`.
- Cabeceras permitidas: `Content-Type`, `Authorization`, `Idempotency-Key`,
  `X-Correlation-ID` y `X-Cognito-Id-Token`.
- `X-Correlation-ID` expuesto al navegador.
- Lambda Python 3.11, 256 MB, timeout 15 s, nombre determinista por ambiente.
- Variables de entorno de autenticación, persistencia, observabilidad y
  notificaciones.
- Log group explícito con retención configurable (30 días por defecto).

### IAM de ejecución

- `AWSLambdaBasicExecutionRole` para logs.
- DynamoDB limitado a la tabla y sus índices:
  - `GetItem`
  - `PutItem`
  - `UpdateItem`
  - `DeleteItem`
  - `Query`
  - `ConditionCheckItem`
  - `DescribeTable` (readiness)
  - `TransactWriteItems`
- Sin `BatchGetItem`, `BatchWriteItem`, `Scan` ni permisos administrativos.
- Sin SES, SQS, CloudWatch Metrics ni otros permisos no usados.

### DynamoDB

- Tabla única `easyreserves-<env>`.
- `PAY_PER_REQUEST`.
- Cifrado en reposo con SSE.
- PITR activo.
- Protección de eliminación activa.
- TTL `expires_at`.
- Tres GSIs con proyección `ALL`: consultas de usuarios/eventos/reservas y Outbox.
- Etiquetas de aplicación y ambiente.

### Observabilidad

- Logs JSON de la aplicación a CloudWatch Logs.
- Métricas CloudWatch preparadas en el adaptador local, con
  `CLOUDWATCH_ENABLED=false`.
- No se concede `cloudwatch:PutMetricData` mientras el adaptador no lo use.
- No se crearon alarmas ni filtros de métricas.

## Terraform

### Bootstrap

`iac/bootstrap/state` crea el bucket de estado y la tabla de bloqueo:

- S3 versionado, AES256, público bloqueado, ownership controls y aborto de
  multipart incompleto.
- DynamoDB `PAY_PER_REQUEST`, cifrado, PITR y protección de eliminación.
- `prevent_destroy` en ambos recursos.

Se ejecuta una vez, con revisión manual. Usa estado local solo para el bootstrap;
no se migró ningún estado.

### Shared OIDC

`iac/shared/oidc` define el proveedor OIDC de GitHub. Es único por cuenta AWS.
No se creó ni se consultó.

### Roles de ambiente

`iac/environments/staging` y `iac/environments/production` crean un rol cada uno,
con trust restringido a:

```text
repo:<owner>/<repo>:environment:<staging|production>
```

Los roles todavía no tienen políticas. Antes de desplegar deben definirse las políticas de
despliegue, el `PassRole` y la separación entre plan y apply.

## Separación de ambientes

| Aspecto | Local | Staging | Producción |
|---|---|---|---|
| Persistencia | SQLite | DynamoDB SAM | DynamoDB SAM |
| Auth | Local HS256 | Cognito | Cognito |
| Cómputo | uvicorn | Lambda/API Gateway | Lambda/API Gateway |
| Notificaciones | Local provider | SES/AWS deshabilitado | SES/AWS deshabilitado |
| Observabilidad | texto + memoria | JSON + CloudWatch preparado | JSON + CloudWatch preparado |
| Terraform | No aplica | rol OIDC + state key | rol OIDC + state key |
| SAM stack | No aplica | `easyreserves-staging` | `easyreserves-production` |
| Logs | Consola | retención configurable | retención configurable |

Los nombres de tabla, User Pool, dominio, Lambda y stack incluyen el ambiente.
No se comparten recursos de negocio entre staging y producción.

## Seguridad

- No hay credenciales estáticas en el repositorio.
- El frontend no recibe secretos.
- Los roles OIDC no tienen access keys.
- Los permisos de la Lambda se limitan a la tabla y sus índices.
- Cognito no genera secreto para el cliente SPA.
- La tabla tiene protección de eliminación y PITR.
- El estado de Terraform se cifra, versiona y bloquea.
- Los logs de acceso no incluyen cuerpos ni credenciales.
- No se definen buckets públicos, NAT, ALB ni bases relacionales.

## CI/CD

- `ci.yml` valida backend, frontend, Terraform, SAM, dependencias y E2E local.
- `app-deploy.yml` es manual, `deploy=false` por defecto y usa OIDC.
- Los roles OIDC no tienen políticas todavía.
- No hay despliegues automáticos.
- Detalle en [CI_CD.md](CI_CD.md) y [GITHUB_SETUP.md](GITHUB_SETUP.md).

## Fuera de alcance

- Alarmas CloudWatch reales.
- SES verificado, SQS, EventBridge o worker de notificaciones.
- S3/CloudFront para frontend.
- OIDC aplicado, roles con permisos y despliegue.
- Terraform aplicado y validación contra AWS. La validación local y los
  lockfiles ya existen; no hay backend remoto inicializado.
- SAM build/deploy.
- Migración de estado.
