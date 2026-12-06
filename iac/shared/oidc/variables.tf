variable "aws_region" {
  description = "Región del proveedor OIDC. El proveedor es único por cuenta."
  type        = string
}

variable "github_thumbprint" {
  description = "Thumbprint TLS de token.actions.githubusercontent.com."
  type        = string
  default     = "1c58a3a8518e8759bf075b76b750d4f2df264fcd"
  validation {
    condition     = can(regex("^[a-f0-9]{40}$", var.github_thumbprint))
    error_message = "github_thumbprint debe ser un SHA-1 hexadecimal de 40 caracteres."
  }
}

variable "tags" {
  description = "Etiquetas adicionales."
  type        = map(string)
  default     = {}
}
