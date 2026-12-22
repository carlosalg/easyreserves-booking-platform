# La infraestructura de aplicación vive en AWS SAM, incluido Cognito y su
# proveedor externo Google:
#   ../../infrastructure/template.yaml
#
# Terraform administra únicamente la base compartida de CI/estado:
#   - bootstrap/state: bucket S3 y tabla de bloqueo
#   - shared/oidc: proveedor OIDC de GitHub Actions
#   - environments/{staging,production}: roles de despliegue
#
# Este archivo raíz no declara recursos para evitar duplicar SAM.
