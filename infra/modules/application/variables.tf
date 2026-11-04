variable "environment" {
  type        = string
  description = "Environment name supplied by the root module."
}

variable "application_env" {
  type        = map(string)
  description = "Environment variables supplied by the root module."
}
