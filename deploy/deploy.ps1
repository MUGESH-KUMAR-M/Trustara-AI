# TrustAI Platform - Kubernetes Deploy Script (Windows PowerShell)
# Usage:
#   .\deploy\deploy.ps1                          → build local images + apply all K8s manifests
#   .\deploy\deploy.ps1 -Down                    → tear down entire deployment
#   .\deploy\deploy.ps1 -Restart                 → rolling restart all pods (no rebuild)
#   .\deploy\deploy.ps1 -CodeUpdate              → rebuild & push BOTH images, restart pods  ← USE THIS for code changes
#   .\deploy\deploy.ps1 -CodeUpdate -BackendIP 1.2.3.4  → override backend IP
#   .\deploy\deploy.ps1 -RedeployFrontend        → full redeploy: build + push + apply manifests + restart
#   .\deploy\deploy.ps1 -AzureRedeploy           → same as -RedeployFrontend (alias)

param(
    [switch]$Down,
    [switch]$Restart,
    [switch]$CodeUpdate,
    [switch]$RedeployFrontend,
    [switch]$AzureRedeploy,
    [string]$BackendIP    = "20.62.184.96",
    [string]$AcrRegistry  = "trustara.azurecr.io",
    [string]$AcrName      = "trustara"
)

$ErrorActionPreference = "Stop"
# This script lives in deploy/; $ROOT is the repository root
$ROOT = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Write-Step($msg) {
    Write-Host ""
    Write-Host "══════════════════════════════════════════════" -ForegroundColor Cyan
    Write-Host "  $msg" -ForegroundColor Cyan
    Write-Host "══════════════════════════════════════════════" -ForegroundColor Cyan
}

# ── Tear Down ────────────────────────────────────────────────────
if ($Down) {
    Write-Step "Tearing down TrustAI from Kubernetes"
    kubectl delete namespace trustai --ignore-not-found
    Write-Host "Done. All TrustAI resources removed." -ForegroundColor Green
    exit 0
}

# ── Restart Pods (no rebuild) ───────────────────────────────────
if ($Restart) {
    Write-Step "Restarting all TrustAI pods"
    kubectl rollout restart deployment/backend  -n trustai
    kubectl rollout restart deployment/frontend -n trustai
    kubectl rollout restart deployment/postgres -n trustai
    Write-Host "Restart triggered." -ForegroundColor Green
    exit 0
}

# ── Code Update: build + push + restart (NO kubectl apply) ─────────
# Use this whenever you change backend or frontend code.
# Skips manifest apply so existing K8s config is not touched.
if ($CodeUpdate) {
    $NEXT_PUBLIC_API_URL = "http://$($BackendIP):8000"
    $FRONTEND_IMAGE      = "$AcrRegistry/trustara-frontend:latest"
    $BACKEND_IMAGE       = "$AcrRegistry/trustara-backend:latest"

    Write-Step "ACR Login  →  $AcrName"
    az acr login --name $AcrName
    if ($LASTEXITCODE -ne 0) { Write-Host "ACR login FAILED" -ForegroundColor Red; exit 1 }

    Write-Step "Building Frontend  →  $FRONTEND_IMAGE"
    Write-Host "  NEXT_PUBLIC_API_URL = $NEXT_PUBLIC_API_URL" -ForegroundColor Yellow
    docker build --no-cache `
        --build-arg NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL `
        -t $FRONTEND_IMAGE `
        "$ROOT\frontend"
    if ($LASTEXITCODE -ne 0) { Write-Host "Frontend build FAILED" -ForegroundColor Red; exit 1 }
    Write-Host "Frontend image built OK" -ForegroundColor Green

    Write-Step "Building Backend  →  $BACKEND_IMAGE"
    docker build --no-cache -t $BACKEND_IMAGE -f "$ROOT\backend\Dockerfile" "$ROOT"
    if ($LASTEXITCODE -ne 0) { Write-Host "Backend build FAILED" -ForegroundColor Red; exit 1 }
    Write-Host "Backend image built OK" -ForegroundColor Green

    Write-Step "Pushing Frontend  →  ACR"
    docker push $FRONTEND_IMAGE
    if ($LASTEXITCODE -ne 0) { Write-Host "Frontend push FAILED" -ForegroundColor Red; exit 1 }

    Write-Step "Pushing Backend  →  ACR"
    docker push $BACKEND_IMAGE
    if ($LASTEXITCODE -ne 0) { Write-Host "Backend push FAILED" -ForegroundColor Red; exit 1 }

    Write-Step "Rolling Restart  →  forcing fresh image pull"
    kubectl rollout restart deployment/frontend -n trustai
    kubectl rollout restart deployment/backend  -n trustai

    Write-Step "Waiting for rollout to complete"
    kubectl rollout status deployment/frontend -n trustai --timeout=120s
    kubectl rollout status deployment/backend  -n trustai --timeout=180s

    Write-Host ""
    Write-Host "  Code update deployed!" -ForegroundColor Green
    Write-Host "  Frontend : $FRONTEND_IMAGE" -ForegroundColor Yellow
    Write-Host "  Backend  : $BACKEND_IMAGE"  -ForegroundColor Yellow
    Write-Host ""
    kubectl get pods -n trustai
    exit 0
}

# ── Redeploy Both Frontend + Backend to Azure (ACR → AKS) ────────
if ($RedeployFrontend -or $AzureRedeploy) {
    $NEXT_PUBLIC_API_URL = "http://$($BackendIP):8000"
    $FRONTEND_IMAGE      = "$AcrRegistry/trustara-frontend:latest"
    $BACKEND_IMAGE       = "$AcrRegistry/trustara-backend:latest"

    Write-Step "ACR Login  →  $AcrName"
    az acr login --name $AcrName
    if ($LASTEXITCODE -ne 0) { Write-Host "ACR login FAILED" -ForegroundColor Red; exit 1 }

    # ── Build ─────────────────────────────────────────────────────
    Write-Step "Building Frontend  →  $FRONTEND_IMAGE"
    Write-Host "  NEXT_PUBLIC_API_URL = $NEXT_PUBLIC_API_URL" -ForegroundColor Yellow
    docker build --no-cache `
        --build-arg NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL `
        -t $FRONTEND_IMAGE `
        "$ROOT\frontend"
    if ($LASTEXITCODE -ne 0) { Write-Host "Frontend build FAILED" -ForegroundColor Red; exit 1 }
    Write-Host "Frontend image built OK" -ForegroundColor Green

    Write-Step "Building Backend  →  $BACKEND_IMAGE"
    docker build --no-cache -t $BACKEND_IMAGE -f "$ROOT\backend\Dockerfile" "$ROOT"
    if ($LASTEXITCODE -ne 0) { Write-Host "Backend build FAILED" -ForegroundColor Red; exit 1 }
    Write-Host "Backend image built OK" -ForegroundColor Green

    # ── Push ──────────────────────────────────────────────────────
    Write-Step "Pushing Frontend  →  ACR"
    docker push $FRONTEND_IMAGE
    if ($LASTEXITCODE -ne 0) { Write-Host "Frontend push FAILED" -ForegroundColor Red; exit 1 }

    Write-Step "Pushing Backend  →  ACR"
    docker push $BACKEND_IMAGE
    if ($LASTEXITCODE -ne 0) { Write-Host "Backend push FAILED" -ForegroundColor Red; exit 1 }

    # ── Apply manifests ───────────────────────────────────────────
    Write-Step "Applying Azure K8s manifests"
    $azureManifests = @(
        "deploy\k8s\azure\01-configmap-azure.yaml",
        "deploy\k8s\azure\03-postgres-pvc-azure.yaml",
        "deploy\k8s\azure\05-backend-azure.yaml",
        "deploy\k8s\azure\05b-backend-data-pvc-azure.yaml",
        "deploy\k8s\azure\06-frontend-azure.yaml",
        "deploy\k8s\azure\07-loadbalancers-azure.yaml"
    )
    foreach ($m in $azureManifests) {
        Write-Host "  Applying $m ..." -NoNewline
        kubectl apply -f "$ROOT\$m"
        if ($LASTEXITCODE -ne 0) { Write-Host " FAILED" -ForegroundColor Red; exit 1 }
    }

    # ── Rollout ───────────────────────────────────────────────────
    Write-Step "Rolling Restart  →  forcing fresh image pull"
    kubectl rollout restart deployment/frontend -n trustai
    kubectl rollout restart deployment/backend  -n trustai

    Write-Step "Waiting for rollout to complete"
    kubectl rollout status deployment/frontend -n trustai --timeout=120s
    kubectl rollout status deployment/backend  -n trustai --timeout=180s

    Write-Host ""
    Write-Host "  Redeploy complete!" -ForegroundColor Green
    Write-Host "  Frontend image : $FRONTEND_IMAGE" -ForegroundColor Yellow
    Write-Host "  Backend image  : $BACKEND_IMAGE"  -ForegroundColor Yellow
    Write-Host "  Backend URL    : $NEXT_PUBLIC_API_URL" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "  Verify pods :"
    kubectl get pods -n trustai
    exit 0
}

# ── PRE-CHECKS ───────────────────────────────────────────────────
Write-Step "Checking prerequisites"

if (-not (Get-Command "docker" -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: Docker is not installed or not in PATH." -ForegroundColor Red; exit 1
}
if (-not (Get-Command "kubectl" -ErrorAction SilentlyContinue)) {
    Write-Host "ERROR: kubectl is not installed or not in PATH." -ForegroundColor Red; exit 1
}

$dockerInfo = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Docker Desktop is not running. Please start it." -ForegroundColor Red; exit 1
}

$k8sContext = kubectl config current-context 2>&1
Write-Host "Docker OK  |  kubectl context: $k8sContext" -ForegroundColor Green

# ── BUILD DOCKER IMAGES ──────────────────────────────────────────
Write-Step "Building Backend Docker image  →  trustai-backend:latest"
Set-Location "$ROOT"
docker build -t trustai-backend:latest -f backend\Dockerfile .
if ($LASTEXITCODE -ne 0) { Write-Host "Backend build FAILED" -ForegroundColor Red; exit 1 }
Write-Host "Backend image built OK" -ForegroundColor Green

Write-Step "Building Frontend Docker image  →  trustai-frontend:latest"
Set-Location "$ROOT\frontend"
docker build -t trustai-frontend:latest .
if ($LASTEXITCODE -ne 0) { Write-Host "Frontend build FAILED" -ForegroundColor Red; exit 1 }
Write-Host "Frontend image built OK" -ForegroundColor Green

Set-Location $ROOT

# ── APPLY KUBERNETES MANIFESTS ───────────────────────────────────
Write-Step "Applying Kubernetes manifests"

$manifests = @(
    "deploy\k8s\00-namespace.yaml",
    "deploy\k8s\01-configmap.yaml",
    "deploy\k8s\03-postgres-pvc.yaml",
    "deploy\k8s\04-postgres.yaml",
    "deploy\k8s\05-backend.yaml",
    "deploy\k8s\06-frontend.yaml",
    "deploy\k8s\07-backend-nodeport.yaml"
)

# The secret is created out-of-band (never from a committed file). Generate one
# with fresh random values unless it already exists. See deploy/k8s/02-secret.example.yaml.
kubectl get namespace trustai 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) { kubectl apply -f "$ROOT\deploy\k8s\00-namespace.yaml" }
kubectl -n trustai get secret trustai-secret 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    $pg  = python -c "import secrets; print(secrets.token_urlsafe(32))"
    $jwt = python -c "import secrets; print(secrets.token_urlsafe(64))"
    kubectl -n trustai create secret generic trustai-secret --from-literal=POSTGRES_PASSWORD=$pg --from-literal=SECRET_KEY=$jwt
    if ($LASTEXITCODE -ne 0) { Write-Host "Secret creation FAILED" -ForegroundColor Red; exit 1 }
}

foreach ($m in $manifests) {
    Write-Host "  Applying $m ..." -NoNewline
    kubectl apply -f "$ROOT\$m"
    if ($LASTEXITCODE -ne 0) { Write-Host " FAILED" -ForegroundColor Red; exit 1 }
}

# ── WAIT FOR ROLLOUT ─────────────────────────────────────────────
Write-Step "Waiting for PostgreSQL to be ready"
kubectl rollout status deployment/postgres -n trustai --timeout=120s

Write-Step "Waiting for Backend to be ready"
kubectl rollout status deployment/backend -n trustai --timeout=180s

Write-Step "Waiting for Frontend to be ready"
kubectl rollout status deployment/frontend -n trustai --timeout=120s

# ── DONE ─────────────────────────────────────────────────────────
Write-Step "Deployment Complete!"
Write-Host ""
Write-Host "  Frontend  →  http://localhost:30300" -ForegroundColor Yellow
Write-Host "  Backend   →  http://localhost:30800" -ForegroundColor Yellow
Write-Host "  API Docs  →  http://localhost:30800/docs" -ForegroundColor Yellow
Write-Host ""
Write-Host "Useful commands:" -ForegroundColor Cyan
Write-Host "  kubectl get pods -n trustai"
Write-Host "  kubectl logs -f deployment/backend  -n trustai"
Write-Host "  kubectl logs -f deployment/frontend -n trustai"
Write-Host "  kubectl logs -f deployment/postgres -n trustai"
Write-Host "  .\deploy\deploy.ps1 -CodeUpdate                  # ← code changed? use this" -ForegroundColor Green
Write-Host "  .\deploy\deploy.ps1 -Restart                     # restart pods (no rebuild)"
Write-Host "  .\deploy\deploy.ps1 -RedeployFrontend            # rebuild + apply manifests + restart"
Write-Host "  .\deploy\deploy.ps1 -Down                        # remove everything"
Write-Host ""
