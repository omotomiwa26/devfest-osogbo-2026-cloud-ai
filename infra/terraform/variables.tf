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
  description = "Percentage of traffic routed to v1 revision (v1 + v2 must equal 100)"
}

variable "v2_traffic_percent" {
  type        = number
  default     = 0
  description = "Percentage of traffic routed to v2 revision (v1 + v2 must equal 100)"
}