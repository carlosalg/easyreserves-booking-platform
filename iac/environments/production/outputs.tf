output "deploy_role_arn" {
  description = "Rol OIDC para el environment production de GitHub."
  value       = module.deploy_role.role_arn
}

output "deploy_role_name" {
  value = module.deploy_role.role_name
}
