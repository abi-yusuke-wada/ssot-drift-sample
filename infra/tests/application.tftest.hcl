run "development_configuration" {
  command = plan

  variables {
    environment = "dev"
  }

  assert {
    condition     = output.application.name == "ssot-drift-dev"
    error_message = "The development configuration must have a stable environment-specific name."
  }

  assert {
    condition     = output.application.environment == "dev"
    error_message = "The environment value must reach the application module."
  }

  assert {
    condition     = output.application.application_env == tomap(var.application_env)
    error_message = "Application environment variables must be forwarded without dropping or adding keys."
  }
}

run "production_configuration" {
  command = plan

  variables {
    environment = "prod"
  }

  assert {
    condition     = output.application.name == "ssot-drift-prod"
    error_message = "Production configuration must have its own name."
  }
}

run "invalid_environment_is_rejected" {
  command = plan

  variables {
    environment = "production"
  }

  expect_failures = [var.environment]
}
