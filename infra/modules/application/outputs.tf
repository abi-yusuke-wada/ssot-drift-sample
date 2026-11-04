output "configuration" {
  value = {
    name            = "ssot-drift-${var.environment}"
    environment     = var.environment
    application_env = var.application_env
  }
}
