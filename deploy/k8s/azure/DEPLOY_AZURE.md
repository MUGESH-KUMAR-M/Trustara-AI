# Trustara AI — Azure AKS Step-by-Step Deployment Guide

> **Your configuration** (from Azure Portal):
> - Resource Group: `Trustara-rg` | Cluster: `Trustara-ai` | Region: `East US`
> - ACR: `trustara` → `trustara.azurecr.io` (auto-attached ✅)
> - Network: Azure CNI Overlay + Cilium | Identity: System-assigned

## Prerequisites
- Azure CLI installed: `winget install Microsoft.AzureCLI`
- Docker Desktop running
- kubectl installed

---

## STEP 1 — Login & Set Variables

> Your cluster was already created in the Azure Portal. Skip straight to connecting kubectl.

```powershell
az login

# ── Exact values from your Azure Portal config ──
$RESOURCE_GROUP = "Trustara-rg"
$AKS_CLUSTER    = "Trustara-ai"
$ACR_NAME       = "trustara"           # ACR created with cluster, already attached
$ACR_URL        = "trustara.azurecr.io"

# Connect kubectl to your portal-created cluster
az aks get-credentials --resource-group $RESOURCE_GROUP --name $AKS_CLUSTER
kubectl get nodes   # should show 1 node Ready
```

---

## STEP 2 — Verify ACR Is Attached

```powershell
# Confirm the cluster can pull from ACR (should show acr-trustara or similar)
az aks check-acr --resource-group $RESOURCE_GROUP --name $AKS_CLUSTER --acr $ACR_NAME
# Expected: "Your cluster can pull images from trustara.azurecr.io"
```

---

## STEP 3 — Build & Push Backend Image

```powershell
az acr login --name $ACR_NAME

docker build -t $ACR_URL/trustara-backend:latest -f d:\Trust-AI\backend\Dockerfile d:\Trust-AI\
docker push $ACR_URL/trustara-backend:latest

# Verify image is in ACR
az acr repository list --name $ACR_NAME
```

---

## STEP 4 — Deploy Everything Except Frontend

```powershell
cd d:\Trust-AI

# Namespace
kubectl apply -f deploy\k8s\00-namespace.yaml

# Azure PVCs (NOT the hostpath ones)
kubectl apply -f deploy\k8s\azure\03-postgres-pvc-azure.yaml
kubectl apply -f deploy\k8s\azure\05b-backend-data-pvc-azure.yaml

# Secrets & Config
# Real values are never committed; see deploy/k8s/02-secret.example.yaml
kubectl -n trustai create secret generic trustai-secret `
  --from-literal=POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" `
  --from-literal=SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')" `
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f deploy\k8s\azure\01-configmap-azure.yaml

# PostgreSQL
kubectl apply -f deploy\k8s\04-postgres.yaml

# Backend (patch image name first)
(Get-Content deploy\k8s\05-backend.yaml) `
  -replace 'image: trustai-backend:latest', "image: $ACR_URL/trustara-backend:latest" `
  -replace 'imagePullPolicy: Never', 'imagePullPolicy: Always' |
  kubectl apply -f -

# LoadBalancers (creates Azure Public IPs)
kubectl apply -f deploy\k8s\azure\07-loadbalancers-azure.yaml

# Wait for backend public IP (takes 2-3 minutes)
kubectl get svc -n trustai -w
# Watch until backend-lb shows an EXTERNAL-IP — copy it!
```

---

## STEP 5 — Get Backend Public IP & Build Frontend

```powershell
# Get the backend external IP
$BACKEND_IP = kubectl get svc backend-lb -n trustai -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
Write-Host "Backend IP: $BACKEND_IP"

# Update configmap with real IP
(Get-Content deploy\k8s\azure\01-configmap-azure.yaml) `
  -replace 'BACKEND_PUBLIC_IP', $BACKEND_IP |
  kubectl apply -f -

# Build frontend with baked-in backend URL
docker build -t $ACR_URL/trustara-frontend:latest `
  --build-arg NEXT_PUBLIC_API_URL="http://${BACKEND_IP}:8000" `
  d:\Trust-AI\frontend\
docker push $ACR_URL/trustara-frontend:latest
```

---

## STEP 6 — Deploy Frontend

```powershell
(Get-Content deploy\k8s\06-frontend.yaml) `
  -replace 'image: trustai-frontend:latest', "image: $ACR_URL/trustara-frontend:latest" `
  -replace 'imagePullPolicy: Never', 'imagePullPolicy: Always' |
  kubectl apply -f -
```

---

## STEP 7 — Get Frontend Public IP & Open App

```powershell
# Wait for frontend IP
kubectl get svc frontend-lb -n trustai -w

$FRONTEND_IP = kubectl get svc frontend-lb -n trustai -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
Write-Host "Open: http://$FRONTEND_IP"
Start-Process "http://$FRONTEND_IP"
```

---

## STEP 8 — Verify Everything is Running

```powershell
kubectl get pods -n trustai
kubectl get svc  -n trustai
kubectl get pvc  -n trustai

# Logs
kubectl logs -f deployment/backend  -n trustai
kubectl logs -f deployment/frontend -n trustai
kubectl logs -f deployment/postgres -n trustai
```

---

## Update / Redeploy (after code changes)

```powershell
# Backend update
docker build -t $ACR_URL/trustara-backend:latest -f d:\Trust-AI\backend\Dockerfile d:\Trust-AI\
docker push $ACR_URL/trustara-backend:latest
kubectl rollout restart deployment/backend -n trustai

# Frontend update
docker build -t $ACR_URL/trustara-frontend:latest `
  --build-arg NEXT_PUBLIC_API_URL="http://${BACKEND_IP}:8000" `
  d:\Trust-AI\frontend\
docker push $ACR_URL/trustara-frontend:latest
kubectl rollout restart deployment/frontend -n trustai
```

---

## Teardown (delete everything + stop billing)

```powershell
az group delete --name $RESOURCE_GROUP --yes --no-wait
```

---

## Cost Estimate (your exact config — 1 node, East US)
| Resource | Monthly Cost |
|----------|-------------|
| AKS Node (1× Standard_D4s_v3 — 4vCPU/16Gi) | ~$140/mo |
| Azure Container Registry (Basic) | ~$5/mo |
| Azure Disks (15Gi total) | ~$2/mo |
| Load Balancers (2× Standard) | ~$18/mo |
| Azure Policy add-on | Free tier |
| **Total** | **~$165/mo** |

> **Stop billing when not in use:**
> ```powershell
> az aks stop  --name $AKS_CLUSTER --resource-group $RESOURCE_GROUP
> az aks start --name $AKS_CLUSTER --resource-group $RESOURCE_GROUP
> ```

## Your Azure Resources Summary
| Resource | Name | Notes |
|----------|------|-------|
| Resource Group | `Trustara-rg` | Contains everything |
| AKS Cluster | `Trustara-ai` | East US, 1.33.6 |
| Container Registry | `trustara` | `trustara.azurecr.io`, Basic SKU |
| Infra Resource Group | `MC_Trustara-rg_Trustara-ai_eastus` | Auto-managed by AKS |
| DNS prefix | `Trustara-ai-dns` | |
| Network | Azure CNI Overlay + Cilium | |
| Identity | System-assigned managed identity | ACR pull built-in |
