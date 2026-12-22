data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

module "deploy_role" {
  source = "../../modules/github_oidc_role"

  role_name                = var.role_name
  oidc_provider_arn        = data.aws_iam_openid_connect_provider.github.arn
  github_repository        = var.github_repository
  github_environment       = "production"
  policy_arns              = var.policy_arns
  permissions_boundary_arn = var.permissions_boundary_arn
  tags                     = var.tags
}
