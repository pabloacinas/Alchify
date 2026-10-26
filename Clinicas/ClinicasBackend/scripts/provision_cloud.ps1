param(
  [Parameter(Mandatory=$true)][string]$EnvironmentJson,
  [Parameter(Mandatory=$true)][string]$BackendImage,
  [Parameter(Mandatory=$true)][string]$BootstrapEnvironmentJson,
  [Parameter(Mandatory=$true)][string]$MigrationImage,
  [string]$Project='alchify',
  [string]$Region='europe-southwest1',
  [string]$SqlInstance='alchify-database',
  [string]$SchedulerLocation='europe-west1',
  [string]$Service='alchify-clinic-demo',
  [string]$RuntimeServiceAccount='alchify-runtime@alchify.iam.gserviceaccount.com',
  [switch]$InfrastructureOnly,
  [switch]$Apply
)
$ErrorActionPreference='Stop'
function Run-Gcloud {
  & gcloud @args
  if ($LASTEXITCODE -ne 0) { throw 'gcloud failed; subsequent provisioning stopped' }
}
$values=Get-Content -Raw -LiteralPath (Resolve-Path -LiteralPath $EnvironmentJson).Path | ConvertFrom-Json
if ($Service -notmatch '^alchify-clinic-[a-z0-9-]+$' -or $values.DB_NAME -ne 'alchify_clinics' -or $values.DB_USER -ne 'alchify_clinics_runtime' -or $values.APP_ENV -ne 'production' -or -not $values.CLINIC_ID -or $values.DATABASE_URL) { throw 'Expected dedicated clinics identity/database/user and production socket configuration' }
if ($values.CLINIC_ASSETS_BUCKET -notmatch '^alchify-clinics-[a-z0-9-]+$') { throw 'Bucket must use the independent alchify-clinics-* namespace' }
if ($values.PSObject.Properties.Name -match '^(RESTAURANT_|INITIAL_APP_)') { throw 'Restaurant environment forbidden' }
foreach ($name in @('DB_PASSWORD','APP_JWT_SECRET','INTERNAL_DISPATCH_SECRET','CLINIC_ASSETS_BUCKET','TELEFONIA_PUBLIC_HOST')) { if (-not $values.$name) { throw "Missing setting: $name" } }
if ($BackendImage -notmatch '/alchify-clinics-backend[:@]' -or $MigrationImage -notmatch '/alchify-clinics-migrate[:@]') { throw 'Only clinics images are accepted' }
if (-not $Apply) { Write-Output "Validated plan: $Service, alchify_clinics database/user, private bucket, migration job, economics/notification jobs and schedulers. Use -Apply only when cloud provisioning is requested."; return }
$existing=& gcloud sql databases list --instance=$SqlInstance --project=$Project --format='value(name)'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect SQL instance' }
if ('alchify_clinics' -notin $existing) { Run-Gcloud sql databases create alchify_clinics --instance=$SqlInstance --project=$Project }
$existingUsers=& gcloud sql users list --instance=$SqlInstance --project=$Project --format='value(name)'
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect SQL users' }
# The password argument is passed to the CLI only, never printed or versioned.
if ('alchify_clinics_runtime' -notin $existingUsers) { Run-Gcloud sql users create alchify_clinics_runtime --instance=$SqlInstance --project=$Project --password=$($values.DB_PASSWORD) }
& gcloud storage buckets describe "gs://$($values.CLINIC_ASSETS_BUCKET)" --project=$Project *> $null
if ($LASTEXITCODE -ne 0) { Run-Gcloud storage buckets create "gs://$($values.CLINIC_ASSETS_BUCKET)" --project=$Project --location=$Region --uniform-bucket-level-access }
Run-Gcloud storage buckets add-iam-policy-binding "gs://$($values.CLINIC_ASSETS_BUCKET)" --member="serviceAccount:$RuntimeServiceAccount" --role=roles/storage.objectUser --project=$Project
$assets=Join-Path $PSScriptRoot '../examples/assets'
Run-Gcloud storage rsync --recursive --no-clobber $assets "gs://$($values.CLINIC_ASSETS_BUCKET)" --project=$Project
$bootstrapValues=Get-Content -Raw -LiteralPath (Resolve-Path -LiteralPath $BootstrapEnvironmentJson).Path | ConvertFrom-Json
if ($bootstrapValues.DB_NAME -ne $values.DB_NAME -or $bootstrapValues.CLINIC_ID -ne $values.CLINIC_ID -or -not $bootstrapValues.INITIAL_APP_USERNAME -or -not $bootstrapValues.INITIAL_APP_PASSWORD) { throw 'Bootstrap identity must match runtime, with its own INITIAL_APP_* fields' }
if ($InfrastructureOnly) { Write-Output 'Database, user and bucket prepared. Apply scripts/prepare_database.sql in the CLINICS database as owner before running the remaining provisioning.'; return }
$connection=$values.INSTANCE_CONNECTION_NAME
Run-Gcloud run jobs deploy alchify-clinics-migrate --project=$Project --region=$Region --image=$MigrationImage --service-account=$RuntimeServiceAccount --set-cloudsql-instances=$connection --env-vars-file=$EnvironmentJson --max-retries=0 --quiet
Run-Gcloud run jobs execute alchify-clinics-migrate --project=$Project --region=$Region --wait
# Bootstrap is an explicit separate administrative job. INITIAL_APP_* must be present in the private file.
Run-Gcloud run jobs deploy alchify-clinics-bootstrap --project=$Project --region=$Region --image=$BackendImage --service-account=$RuntimeServiceAccount --set-cloudsql-instances=$connection --env-vars-file=$BootstrapEnvironmentJson --command=python --args=scripts/bootstrap_clinic.py --max-retries=0 --quiet
Run-Gcloud run jobs execute alchify-clinics-bootstrap --project=$Project --region=$Region --wait
Run-Gcloud run deploy $Service --project=$Project --region=$Region --image=$BackendImage --service-account=$RuntimeServiceAccount --set-cloudsql-instances=$connection --env-vars-file=$EnvironmentJson --cpu=1 --memory=512Mi --concurrency=80 --timeout=300 --min-instances=0 --max-instances=20 --cpu-throttling --cpu-boost --execution-environment=gen2 --port=8080 --startup-probe='httpGet.path=/health/ready,httpGet.port=8080,initialDelaySeconds=0,timeoutSeconds=3,periodSeconds=10,failureThreshold=24' --allow-unauthenticated --quiet
foreach ($kind in @('economics','notifications')) {
  $suffix=$Service.Substring('alchify-clinic-'.Length)
  $job="alchify-clinics-$kind-$suffix"
  $script=if ($kind -eq 'economics') {'scripts/reconcile_call_economics.py'} else {'scripts/dispatch_notifications.py'}
  Run-Gcloud run jobs deploy $job --project=$Project --region=$Region --image=$BackendImage --service-account=$RuntimeServiceAccount --set-cloudsql-instances=$connection --env-vars-file=$EnvironmentJson --command=python --args=$script --max-retries=0 --task-timeout=600s --quiet
  Run-Gcloud run jobs add-iam-policy-binding $job --project=$Project --region=$Region --member="serviceAccount:$RuntimeServiceAccount" --role=roles/run.invoker --quiet
  $schedule=if ($kind -eq 'economics') {'0 4 * * *'} else {'* * * * *'}
  $uri="https://run.googleapis.com/v2/projects/$Project/locations/$Region/jobs/${job}:run"
  & gcloud scheduler jobs describe $job --project=$Project --location=$SchedulerLocation *> $null
  $operation=if ($LASTEXITCODE -eq 0) {'update'} else {'create'}
  Run-Gcloud scheduler jobs $operation http $job --project=$Project --location=$SchedulerLocation --schedule=$schedule --time-zone=Europe/Madrid --uri=$uri --http-method=POST --oauth-service-account-email=$RuntimeServiceAccount --quiet
}
Write-Output 'Clinic resources provisioned. Verify revision/health and configure only the dedicated clinic Twilio webhooks.'
