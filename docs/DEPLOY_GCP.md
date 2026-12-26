# Deploying to Google Cloud Platform

Status: the deployment files are prepared (`Dockerfile`, `cloudbuild.yaml`) but this has not been
deployed yet. Update this line after you do it once.

Target: API on **Cloud Run**, database on **Cloud SQL for PostgreSQL**, secrets in **Secret Manager**.
Cloud SQL is not free-tier. Delete the instance after a demo to avoid charges.

## One-time setup
```bash
export PROJECT=<your-project-id> REGION=us-central1
gcloud config set project $PROJECT
gcloud services enable run.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com \
  artifactregistry.googleapis.com cloudbuild.googleapis.com

gcloud artifacts repositories create findoc --repository-format=docker --location=$REGION

gcloud sql instances create findoc-db --database-version=POSTGRES_16 --tier=db-f1-micro --region=$REGION
gcloud sql databases create findoc --instance=findoc-db
gcloud sql users create findoc --instance=findoc-db --password='<choose-a-strong-password>'
```

## Secrets
```bash
printf '<your-gemini-key>' | gcloud secrets create gemini-api-key --data-file=-
printf 'postgresql+psycopg://findoc:<password>@/findoc?host=/cloudsql/'$PROJECT:$REGION':findoc-db' \
  | gcloud secrets create findoc-database-url --data-file=-

SA=$(gcloud projects describe $PROJECT --format='value(projectNumber)')-compute@developer.gserviceaccount.com
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=roles/cloudsql.client
gcloud projects add-iam-policy-binding $PROJECT --member=serviceAccount:$SA --role=roles/secretmanager.secretAccessor
```

## Build and deploy the API
```bash
gcloud builds submit --config cloudbuild.yaml \
  --substitutions=_REGION=$REGION,_SQL_INSTANCE=$PROJECT:$REGION:findoc-db
```

## Frontend
Build the React app with the API URL baked in, then host the static files (Firebase Hosting or a
Cloud Storage bucket):
```bash
cd frontend-react && VITE_API_BASE=https://<your-cloud-run-url> npm run build
```
Then set `CORS_ORIGINS=<your-frontend-origin>` on the Cloud Run service.

## Security warning
The app has no authentication. The deploy file keeps Cloud Run private. A browser frontend cannot call a
private service, so either add login (or put it behind Identity-Aware Proxy), or, for a short demo
with synthetic data only, add `--allow-unauthenticated` and delete the service afterwards.
