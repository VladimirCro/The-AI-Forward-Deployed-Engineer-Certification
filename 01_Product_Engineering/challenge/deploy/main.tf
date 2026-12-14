# The things around the app. The GKE cluster is not created here: the platform team owns it.

variable "project" {}
variable "region" {}
variable "namespace" {}

resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "assessor"
  format        = "DOCKER"
}

resource "google_service_account" "assessor" {
  account_id = "assessor"
}

resource "google_project_iam_member" "vertex" {
  project = var.project
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.assessor.email}"
}

# Lets the Kubernetes service account act as the Google one.
resource "google_service_account_iam_member" "workload_identity" {
  service_account_id = google_service_account.assessor.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project}.svc.id.goog[${var.namespace}/assessor]"
}
