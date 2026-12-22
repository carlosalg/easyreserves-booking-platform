# Infraestructura como código

## Responsabilidades

La infraestructura tiene dos propietarios y **no se duplica**:

| Componente | Herramienta | Estado |
|---|---|---|
| Cognito User Pool, App Client, dominio, grupos e IdP Google | AWS SAM | Definido en código; no desplegado |
| API Gateway HTTP API | AWS SAM | Definido en código; no desplegado |
| Lambda y su rol de ejecución | AWS SAM | Definido en código; no desplegado |
| Tabla DynamoDB y GSIs | AWS SAM | Definido en código; no desplegado |
| Log group de Lambda y retención | AWS SAM | Definido en código; no desplegado |
| Bucket S3 de estado Terraform | Terraform bootstrap | Definido; no creado |
| Tabla DynamoDB de bloqueo de estado | Terraform bootstrap | Definida; no creada |
| Proveedor OIDC de GitHub | Terraform shared | Definido; no creado |
| Roles de GitHub Actions por ambiente | Terraform environments | Definidos; sin políticas |
| CloudWatch alarms, SES, SQS, S3 de frontend, CloudFront | Ninguna todavía | No definidos/no desplegados |

SAM es la única fuente de recursos de aplicación. Terraform no declara Lambda,
API, Cognito, el proveedor Google, DynamoDB de negocio ni roles de ejecución de
la aplicación. Las credenciales de Google se pasan a SAM como secretos del
entorno de despliegue, no como recursos Terraform.

## Estructura

```text
iac/
  bootstrap/state/       Bucket y tabla de bloqueo del estado
  shared/oidc/           Proveedor OIDC de GitHub (una vez por cuenta)
  environments/
    staging/             Rol OIDC del environment staging
    production/          Rol OIDC del environment production
  modules/
    state_backend/       Bucket S3 + tabla DynamoDB de bloqueo
    github_oidc_role/    Rol con trust de GitHub Environment
```

`iac/main.tf` no declara recursos; documenta la separación para evitar
duplicidades.

## Estado

El estado de Terraform **no vive en Git**.

### Bootstrap

`bootstrap/state` crea:

- bucket S3 con versionado, cifrado AES256, bloqueo público y acceso de
  propietario;
- tabla DynamoDB `LockID` con `PAY_PER_REQUEST`, cifrado y PITR;
- `prevent_destroy` en ambos recursos.

El bootstrap usa estado local porque todavía no existe el bucket. Es el único
stack que puede usar estado local; después de crearlo, los demás stacks usan S3.

### Estado remoto

Cada stack usa backend S3 parcial. Los archivos `backend.hcl.example` muestran
la configuración necesaria. Los estados se separan por clave:

```text
easyreserves/shared/oidc/terraform.tfstate
easyreserves/staging/terraform.tfstate
easyreserves/production/terraform.tfstate
```

El bucket y la tabla son compartidos; las claves y el bloqueo separan los
estados. No se usan workspaces como sustituto del aislamiento.

No se migró ningún estado. No se ejecutó `terraform plan`, `apply` ni `destroy`.
Los cuatro roots se inicializaron localmente con `-backend=false` y sus
`.terraform.lock.hcl` se conservan en el repositorio.

## Orden de aplicación

1. Bootstrap de estado (una vez, revisado manualmente).
2. Shared OIDC.
3. Rol de staging y rol de producción.
4. SAM de staging.
5. SAM de producción.

Los roles no tienen políticas; antes de desplegar deben definirse permisos de
despliegue y la relación con OIDC.

## OIDC

El proveedor OIDC es único por cuenta. Los roles confían en:

```text
repo:<owner>/<repo>:environment:<staging|production>
```

El `sub` se restringe al GitHub Environment. El `aud` se restringe a
`sts.amazonaws.com`. No hay access keys estáticas ni secretos de AWS en el
repositorio.

`permissions_boundary_arn` está disponible para limitar el rol cuando se
creen las políticas.

El thumbprint de GitHub debe verificarse antes de aplicar. No se consultó ni se
validó contra AWS.

## Estado de la configuración

Los cuatro roots tienen lockfiles y configuración de backend local; el backend
remoto sigue sin configurar. No se ejecutó `plan` ni `apply`.
Los lockfiles fijan AWS provider `5.100.0`.

## Variables y secretos

- Los ejemplos `.tfvars.example` no contienen secretos.
- No hay `.tfvars` reales en Git.
- No se incluyen credenciales, access keys ni tokens.
- El frontend no recibe variables de Terraform ni secretos de infraestructura.
- El estado y los planes están excluidos en `.gitignore`.

## Costos

- S3 de estado: almacenamiento pequeño, versionado y solicitudes.
- DynamoDB de bloqueo: modo bajo demanda; costo mínimo sin tráfico.
- OIDC: sin costo directo.
- Roles IAM: sin costo directo.
- SAM define Lambda, API Gateway, DynamoDB, Cognito y CloudWatch Logs; sus
  costos dependen del uso y se detallan en `docs/COSTS.md`.

No se creó ningún recurso ni se generó costo.
