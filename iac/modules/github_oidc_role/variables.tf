variable "role_name" {
  description = "Nombre del rol de GitHub Actions."
  type        = string
  validation {
    condition     = can(regex("^[A-Za-z0-9+=,.@_-]{1,64}$", var.role_name))
    error_message = "role_name no es un nombre IAM válido."
  }
}

variable "oidc_provider_arn" {
  description = "ARN del proveedor OIDC de GitHub compartido."
  type        = string
}

variable "github_repository" {
  description = "Repositorio en formato owner/repo."
  type        = string
  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository debe tener formato owner/repo."
  }
}

variable "github_environment" {
  description = "GitHub Environment que puede asumir el rol."
  type        = string
  validation {
    condition     = contains(["staging", "production"], var.github_environment)
    error_message = "github_environment debe ser staging o production."
  }
}

variable "policy_arns" {
  description = "Políticas gestionadas que se adjuntan al rol."
  type        = list(string)
  default     = []
}

variable "permissions_boundary_arn" {
  description = "Boundary opcional para limitar el rol."
  type        = string
  default     = null
}

variable "max_session_duration" {
  description = "Duración máxima de sesión en segundos."
  type        = number
  default     = 3600
  validation {
    condition     = var.max_session_duration >= 900 && var.max_session_duration <= 43200
    error_message = "max_session_duration debe estar entre 900 y 43200."
  }
}

variable "tags" {
  description = "Etiquetas adicionales."
  type        = map(string)
  default     = {}
}
