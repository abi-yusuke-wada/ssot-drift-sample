module "application" {
  source = "./modules/application"

  environment     = var.environment
  application_env = var.application_env
}
