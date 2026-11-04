variable "environment" {
  type        = string
  description = "Environment selected by an environments/*.tfvars file."

  validation {
    condition     = contains(["dev", "stg", "prod"], var.environment)
    error_message = "environment must be dev, stg, or prod."
  }
}

variable "application_env" {
  type        = map(string)
  description = "Application environment variables checked against the backend contract."
}
