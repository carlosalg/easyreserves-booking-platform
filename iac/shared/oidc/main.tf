locals {
  tags = merge(
    {
      Project     = "EasyReserves"
      Environment = "shared"
      ManagedBy   = "Terraform"
    },
    var.tags,
  )
}

resource "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"

  client_id_list = ["sts.amazonaws.com"]

  # GitHub rota sus certificados; verificar el thumbprint durante la
  # habilitación real antes de aplicar este stack.
  thumbprint_list = [var.github_thumbprint]

  tags = local.tags
}
