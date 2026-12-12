resource "google_service_account" "api_sa" {
  account_id   = "schoolbase-api-sa"
  display_name = "SchoolBase Cloud Run API Service Account"
}

resource "google_cloud_run_v2_service_iam_member" "public_invoker" {
  name     = google_cloud_run_v2_service.api.name
  location = google_cloud_run_v2_service.api.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}