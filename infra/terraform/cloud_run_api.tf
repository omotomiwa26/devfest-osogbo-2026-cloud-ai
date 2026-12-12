resource "google_cloud_run_v2_service" "api" {
  name                = var.service_name
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false # Set to true for real production environments

  # Revision v1 template
  template {
    revision        = "${var.service_name}-v1"
    service_account = google_service_account.api_sa.email

    scaling {
      min_instance_count = 1 # Keeps 1 warm instance to avoid cold starts during demo/peak hours
      max_instance_count = 5 # Caps scale-out to protect downstream resources & budgets
    }

    containers {
      image = var.image_v1
      ports {
        container_port = 8080
      }

      env {
        name  = "APP_REVISION"
        value = "v1"
      }
      env {
        name  = "CLOUD_RUN_REGION"
        value = var.region
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }

      startup_probe {
        http_get {
          path = "/healthz"
          port = 8080
        }
        initial_delay_seconds = 2
        period_seconds        = 5
        failure_threshold     = 3
      }
    }
  }

  # Revision v2 template (canary / new release)
  template {
    revision        = "${var.service_name}-v2"
    service_account = google_service_account.api_sa.email

    scaling {
      min_instance_count = 1
      max_instance_count = 5
    }

    containers {
      image = var.image_v2
      ports {
        container_port = 8080
      }

      env {
        name  = "APP_REVISION"
        value = "v2"
      }
      env {
        name  = "CLOUD_RUN_REGION"
        value = var.region
      }

      resources {
        limits = {
          cpu    = "1"
          memory = "512Mi"
        }
      }

      startup_probe {
        http_get {
          path = "/healthz"
          port = 8080
        }
        initial_delay_seconds = 2
        period_seconds        = 5
        failure_threshold     = 3
      }
    }
  }

  traffic {
    type     = "TRAFFIC_TARGET_ALLOCATION_TYPE_REVISION"
    revision = "${var.service_name}-v1"
    percent  = var.v1_traffic_percent
  }

  traffic {
    type     = "TRAFFIC_TARGET_ALLOCATION_TYPE_REVISION"
    revision = "${var.service_name}-v2"
    percent  = var.v2_traffic_percent
  }
}