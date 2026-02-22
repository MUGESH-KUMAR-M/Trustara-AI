# TrustAI Platform - Kubernetes Deploy Script (Windows PowerShell)
# Usage:
#   .\deploy.ps1           → build images + apply all K8s manifests
#   .\deploy.ps1 -Down     → tear down entire deployment
#   .\deploy.ps1 -Restart  → delete pods (triggers rolling restart)

param(
    [switch]$Down,
    [switch]$Restart
)

$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path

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

# ── Restart Pods ────────────────────────────────────────────────
if ($Restart) {
    Write-Step "Restarting all TrustAI pods"
    kubectl rollout restart deployment/backend  -n trustai
    kubectl rollout restart deployment/frontend -n trustai
    kubectl rollout restart deployment/postgres -n trustai
    Write-Host "Restart triggered." -ForegroundColor Green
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
Set-Location "$ROOT\backend"
docker build -t trustai-backend:latest .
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
    "k8s\00-namespace.yaml",
    "k8s\01-configmap.yaml",
    "k8s\02-secret.yaml",
    "k8s\03-postgres-pvc.yaml",
    "k8s\04-postgres.yaml",
    "k8s\05-backend.yaml",
    "k8s\06-frontend.yaml",
    "k8s\07-backend-nodeport.yaml"
)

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
Write-Host "  .\deploy.ps1 -Restart    # restart all pods"
Write-Host "  .\deploy.ps1 -Down       # remove everything"
Write-Host ""
