variable "aws_region" {
  description = "Región AWS del ambiente de production."
  type        = string
}

variable "github_repository" {
  description = "Repositorio GitHub autorizado, en formato owner/repo."
  type        = string
}

variable "role_name" {
  description = "Nombre del rol de despliegue de production."
  type        = string
  default     = "easyreserves-production-github-deploy"
}

variable "policy_arns" {
  description = "Políticas que se adjuntarán al rol de despliegue."
  type        = list(string)
  default     = []
}

variable "permissions_boundary_arn" {
  description = "Boundary opcional para el rol."
  type        = string
  default     = null
}

variable "tags" {
  description = "Etiquetas adicionales."
  type        = map(string)
  default     = {}
}
