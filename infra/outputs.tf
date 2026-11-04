output "application" {
  description = "Local application configuration; no cloud resources are created."
  value       = module.application.configuration
}
