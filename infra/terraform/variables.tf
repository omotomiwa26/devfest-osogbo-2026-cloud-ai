variable "project_id" {
  type        = string
  description = "GCP Project ID"
}

variable "region" {
  type        = string
  default     = "europe-west1"
  description = "Cloud Run deployment region"
}

variable "service_name" {
  type        = string
  default     = "schoolbase-api"
  description = "Cloud Run service name"
}

variable "active_revision" {
  type        = string
  default     = "v1"
  description = "Revision currently deployed by the template block (v1 or v2)"

  validation {
    condition     = contains(["v1", "v2"], var.active_revision)
    error_message = "active_revision must be either 'v1' or 'v2'."
  }
}

variable "image_v1" {
  type        = string
  description = "Artifact Registry image URI for v1"
}

variable "image_v2" {
  type        = string
  description = "Artifact Registry image URI for v2"
}

variable "v1_traffic_percent" {
  type        = number
  default     = 100
  description = "Percentage of traffic routed to v1 revision (0-100)"
}

variable "v2_traffic_percent" {
  type        = number
  default     = 0
  description = "Percentage of traffic routed to v2 revision (0-100)"
}