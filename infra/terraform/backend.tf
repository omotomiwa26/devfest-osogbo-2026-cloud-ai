terraform {
  backend "gcs" {
    bucket = "tfstate-devfest-osogbo-1085200702653"
    prefix = "devfest-osogbo/cloud-run-api"
  }
}