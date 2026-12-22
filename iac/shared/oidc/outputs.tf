output "provider_arn" {
  description = "ARN del proveedor OIDC compartido de GitHub."
  value       = aws_iam_openid_connect_provider.github.arn
}

output "provider_url" {
  description = "URL del proveedor OIDC."
  value       = aws_iam_openid_connect_provider.github.url
}
