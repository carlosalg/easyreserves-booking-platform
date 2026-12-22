provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "EasyReserves"
      Environment = "staging"
      ManagedBy   = "Terraform"
    }
  }
}
