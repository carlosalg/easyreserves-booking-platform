# CI/CD

## Estado

La automatización está **definida en archivos**, pero no hay workflows
ejecutados, entornos de GitHub configurados, roles OIDC reales ni despliegues.

## Workflows

| Archivo | Evento | Propósito |
|---|---|---|
| `.github/workflows/ci.yml` | Pull request a `main`, push a ramas de trabajo, `workflow_call` | Backend, frontend, Terraform, SAM y E2E local |
| `.github/workflows/app-deploy.yml` | Solo `workflow_dispatch` | Despliegue manual y bloqueado por defecto |
| `.github/dependabot.yml` | Semanal | Actualizaciones de GitHub Actions y npm |

Los antiguos `validate.yml` e `iac.yml` se consolidaron en `ci.yml`; no se
mantienen dos pipelines compitiendo por los mismos jobs.

## CI

### Disparadores

- `pull_request` hacia `main`.
- `push` a `main`, `chore/**`, `feat/**`, `fix/**`, `refactor/**`, `docs/**`,
  `test/**`, `ci/**`, `perf/**` y `build/**`.
- `workflow_call` para que el deploy manual reutilice los chequeos.

### Concurrencia

```text
ci-<workflow>-<ref>
```

`cancel-in-progress: true`: una ejecución nueva del mismo grupo cancela la
anterior.

### Permisos

- Global: `contents: read`.
- Dependency review: `contents: read`, `pull-requests: read`.
- No `id-token` en CI.
- No secrets.
- No AWS.

## Jobs

### `backend`

- Ubuntu.
- Python 3.11.
- uv `0.11.x`.
- `uv sync --locked` (falla si `uv.lock` no coincide).
- `compileall` del paquete.
- `pytest -q`.
- Entorno local: SQLite, auth local, notificaciones locales, métricas locales.
- No usa AWS.

### `frontend`

- Node.js 22.
- pnpm `11.4.0`.
- `pnpm --dir frontend install --frozen-lockfile`.
- `pnpm --dir frontend typecheck`.
- `pnpm --dir frontend build`.

No existe script de lint o test unitario en `frontend/package.json`; no se
inventaron.

### `terraform`

Matriz:

- `iac/bootstrap/state`
- `iac/shared/oidc`
- `iac/environments/staging`
- `iac/environments/production`

Pasos:

- `terraform init -backend=false -input=false -lockfile=readonly`.
- `terraform validate`.

No hay backend remoto, plan, apply ni destroy en CI. No hay credenciales AWS.

La comprobación de formato es bloqueante: `terraform fmt -check -recursive`
sobre `iac/`.

### `sam`

- Python 3.11.
- SAM CLI fijado a `1.120.0`.
- `sam validate --template infrastructure/template.yaml`.
- No `build`, `package`, `deploy` ni llamadas AWS.

### `dependency-review`

Solo en pull requests. Usa `actions/dependency-review-action@v4` y falla con
severidad `high`. No ejecuta código del proyecto ni accede a AWS.

Requiere Dependency Graph habilitado en **Settings > Code security and analysis**.
Si no está disponible, el job falla y debe habilitarse manualmente; no se omite
el control.

### `e2e`

- Solo en `pull_request` y `push`; se omite cuando CI es invocado por el deploy.
- Instala backend, frontend y pruebas.
- Construye el frontend.
- Instala Chromium.
- Arranca FastAPI local y Vite preview.
- Ejecuta `pnpm --dir frontend/tests test`.
- Usa SQLite, auth local, notificaciones y métricas locales.
- No usa AWS.

## Herramientas fijadas

| Herramienta | Versión |
|---|---|
| Python | 3.11 |
| Node.js | 22 |
| pnpm | 11.4.0 |
| uv | 0.11.x |
| Terraform | 1.17.2 |
| SAM CLI | 1.120.0 |

Las versiones están alineadas con `pyproject.toml`, SAM y `packageManager`. No
se añadieron Python, Node, pnpm ni Docker.

## Gestión de dependencias

- Backend: `uv.lock` con `--locked`; no `pip install` de la aplicación.
- Frontend: `frontend/pnpm-lock.yaml` con `--frozen-lockfile`; no npm.
- Pruebas E2E: `frontend/tests/pnpm-lock.yaml`.
- GitHub Actions: Dependabot semanal.
- npm: Dependabot semanal.
- Python y uv: actualización manual, porque Dependabot no mantiene
  automáticamente `uv.lock` de forma fiable.
- Terraform providers: actualización manual; `.terraform.lock.hcl` ya se generó
  y valida con `-lockfile=readonly` en CI.

CI no actualiza dependencias de producto; solo verifica los lockfiles.

## OIDC y despliegue

`app-deploy.yml`:

- Solo se inicia manualmente.
- `deploy` es booleano y por defecto `false`.
- Si es `false`, no se ejecuta el job de despliegue.
- El job de deploy usa el GitHub Environment elegido.
- Production debe tener revisores obligatorios y protección configurada en
  GitHub, no una variable del workflow.
- Usa `permissions: id-token: write` solo en el job de deploy.
- Asume un rol con `aws-actions/configure-aws-credentials@v4`.
- No usa access keys.
- No despliega frontend porque no existe infraestructura de hosting definida.

Los roles OIDC todavía no tienen políticas. El workflow está preparado, pero
**no puede desplegar** hasta que se añadan y validen las políticas.

## Roles y permisos propuestos

### Terraform state

- S3: `ListBucket`, `GetObject`, `PutObject`, `DeleteObject` limitado al bucket
  de estado.
- DynamoDB: `GetItem`, `PutItem`, `DeleteItem` limitado a la tabla de bloqueo.

### Terraform shared/roles

- IAM OIDC provider y roles de despliegue limitados por nombre/path.
- `iam:PassRole` solo a roles de aplicación y con `iam:PassedToService =
  cloudformation.amazonaws.com`.
- No `AdministratorAccess`, no `iam:*` general.

### SAM/CloudFormation deploy

- CloudFormation sobre stacks `easyreserves-staging` y
  `easyreserves-production` y sus change sets.
- S3 de artefactos limitado al bucket de despliegue.
- Lambda, API Gateway, DynamoDB, Cognito y CloudWatch Logs limitados por nombre
  o tag de ambiente.
- `iam:PassRole` limitado.
- La creación de recursos por CloudFormation puede requerir un alcance amplio
  de acciones; se documenta como limitación y se restringe por prefijo de
  recurso y ambiente. No se usa `AdministratorAccess`.

### Lambda de aplicación

Ya está en SAM y es independiente del pipeline:

- DynamoDB limitado a tabla e índices.
- CloudWatch Logs básico.
- Sin SES, SQS, métricas CloudWatch ni administración.

## Staging y production

- Stacks SAM separados: `easyreserves-staging`, `easyreserves-production`.
- Roles OIDC separados.
- GitHub Environments separados.
- Variables de repositorio/entorno separadas.
- Production exige aprobación manual y revisores.
- No se comparten credenciales ni roles entre ambos.

## Variables de GitHub

No sensibles, configuradas por environment o repositorio:

- `AWS_REGION`
- `AWS_DEPLOY_ROLE_ARN`
- `SAM_ARTIFACT_BUCKET`
- `FRONTEND_ORIGIN`
- `COGNITO_CALLBACK_URL`
- `COGNITO_LOGOUT_URL`
- `COGNITO_DOMAIN_PREFIX`
- `LOG_RETENTION_IN_DAYS`
- `COGNITO_DELETION_PROTECTION`

No hay secretos de AWS. No se usa `AWS_ACCESS_KEY_ID` ni
`AWS_SECRET_ACCESS_KEY`.

## Seguridad

- `permissions: contents: read` por defecto.
- Sin `pull_request_target`.
- Sin secretos en logs.
- Sin credenciales en el repositorio.
- JSON de logs de aplicación no incluye tokens ni cuerpos.
- E2E y CI no acceden a AWS.
- Dependabot y dependency review preparados.
- Las acciones usan versiones mayores explícitas (`@v4`, `@v6`, etc.). El
  equipo puede fijarlas a SHA y mantenerlas con Dependabot; no se hizo un pin
  SHA sin verificar el hash remoto.
- Branch protection y environments se configuran manualmente según
  `docs/GITHUB_SETUP.md`.

## Recuperación ante fallos

- CI fallido: corregir el job y volver a ejecutar; no se salta la protección de
  rama.
- Deploy fallido: revisar change set y logs; CloudFormation conserva el estado
  del stack. No se ejecuta rollback automático desde el workflow.
- OIDC fallido: revisar trust, environment y `sub`; no cambiar a access keys.
- SAM artifact bucket ausente: detener y configurarlo; no usar `--resolve-s3`
  para crear recursos implícitos.
- Estado Terraform: no se modifica manualmente; restaurar desde versiones S3 si
  fuera necesario, con revisión.

## Pendiente

- Configurar GitHub Environments y branch protection.
- Añadir políticas a los roles OIDC y validarlas.
- Configurar bucket de artefactos SAM.
- Validar SAM/Terraform/CI en una ejecución real.
- Definir hosting de frontend si se decide desplegarlo.
- Probar rotación de providers/acciones y actualizaciones Dependabot.
