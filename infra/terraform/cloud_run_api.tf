locals {
  active_image = var.active_revision == "v2" ? var.image_v2 : var.image_v1
}

resource "google_cloud_run_v2_service" "api" {
  name                = var.service_name
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false # Set to true for real production environments

  lifecycle {
    precondition {
      condition     = var.v1_traffic_percent + var.v2_traffic_percent == 100
      error_message = "v1_traffic_percent + v2_traffic_percent must equal 100."
    }
    precondition {
      condition     = !(var.active_revision == "v1" && var.v2_traffic_percent > 0)
      error_message = "Deploy v2 (active_revision = \"v2\") before routing traffic to v2."
    }

    # Prevents Terraform from trying to overwrite immutable revision names
    # (schoolbase-api-v1 / schoolbase-api-v2) when only shifting traffic.
    ignore_changes = [
      template[0].revision,
    ]
  }

  template {
    service_account = google_service_account.api_sa.email

    scaling {
      min_instance_count = 1 # Keeps 1 warm instance to avoid cold starts during peak hours
      max_instance_count = 1 # Caps scale-out to protect downstream resources & budgets
    }

    containers {
      image = local.active_image

      ports {
        container_port = 8080
      }

      env {
        name  = "APP_REVISION"
        value = var.active_revision
      }

      env {
        name  = "CLOUD_RUN_REGION"
        value = var.region
      }

      env {
        name  = "AI_WORKER_URL"
        value = "https://schoolbase-ai-worker-c2drrgiuta-ew.a.run.app"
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

  dynamic "traffic" {
    for_each = var.v1_traffic_percent > 0 ? [1] : []
    content {
      type     = "TRAFFIC_TARGET_ALLOCATION_TYPE_REVISION"
      revision = "${var.service_name}-v1"
      percent  = var.v1_traffic_percent
    }
  }

  dynamic "traffic" {
    for_each = var.v2_traffic_percent > 0 ? [1] : []
    content {
      type     = "TRAFFIC_TARGET_ALLOCATION_TYPE_REVISION"
      revision = "${var.service_name}-v2"
      percent  = var.v2_traffic_percent
    }
  }
}