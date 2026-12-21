# 🚀 TrustAI Platform — Complete Kubernetes Deployment Guide

> **Your cluster:** `docker-desktop` | Status: `Ready` | K8s: `v1.34.1`  
> **OS:** Windows | **Path:** `d:\Trust-AI`

---

## ✅ Prerequisites Check

Open PowerShell as Administrator and verify:

```powershell
docker --version
# Expected: Docker version 27.x.x

kubectl version --client
# Expected: Client Version: v1.34.1

kubectl get nodes
# Expected:
# NAME             STATUS   ROLES           AGE    VERSION
# docker-desktop   Ready    control-plane   ...    v1.34.1
```

---

## STEP 1 — Navigate to Project Root

```powershell
cd d:\Trust-AI
```

---

## STEP 2 — Build Docker Images

Build both images locally (must be done before K8s can use them):

### 2a. Build Backend (FastAPI)

```powershell
docker build -t trustai-backend:latest .\backend\
```

Expected output (last lines):
```
Successfully built xxxxxxxxxx
Successfully tagged trustai-backend:latest
```

### 2b. Build Frontend (Next.js)

```powershell
docker build -t trustai-frontend:latest .\frontend\
```

Expected output (last lines):
```
Successfully built xxxxxxxxxx
Successfully tagged trustai-frontend:latest
```

### 2c. Verify Both Images Exist

```powershell
docker images | Select-String "trustai"
```

Expected:
```
trustai-frontend   latest   xxxxxxx   ...   xxx MB
trustai-backend    latest   xxxxxxx   ...   xxx MB
```

---

## STEP 3 — Apply Kubernetes Manifests

Apply in order (namespace first, then dependencies):

### 3a. Create Namespace

```powershell
kubectl apply -f deploy\k8s\00-namespace.yaml
```
```
namespace/trustai created
```

### 3b. Create ConfigMap (environment variables)

```powershell
kubectl apply -f deploy\k8s\01-configmap.yaml
```
```
configmap/trustai-config created
```

### 3c. Create Secret (passwords & JWT key)

```powershell
# Real values are never committed; see deploy/k8s/02-secret.example.yaml
kubectl -n trustai create secret generic trustai-secret `
  --from-literal=POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" `
  --from-literal=SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')" `
  --dry-run=client -o yaml | kubectl apply -f -
```
```
secret/trustai-secret created
```

### 3d. Create PostgreSQL Persistent Volume

```powershell
kubectl apply -f deploy\k8s\03-postgres-pvc.yaml
```
```
persistentvolumeclaim/postgres-pvc created
```

### 3e. Deploy PostgreSQL

```powershell
kubectl apply -f deploy\k8s\04-postgres.yaml
```
```
deployment.apps/postgres created
service/postgres-service created
```

### 3f. Deploy Backend (FastAPI)

```powershell
kubectl apply -f deploy\k8s\05-backend.yaml
```
```
deployment.apps/backend created
service/backend-service created
```

### 3g. Deploy Frontend (Next.js)

```powershell
kubectl apply -f deploy\k8s\06-frontend.yaml
```
```
deployment.apps/frontend created
service/frontend-service created
```

### 3h. Expose Backend NodePort (for API access)

```powershell
kubectl apply -f deploy\k8s\07-backend-nodeport.yaml
```
```
service/backend-nodeport created
```

### ✅ Apply ALL at once (alternative to 3a–3h):

```powershell
kubectl apply -f deploy\k8s\
```

---

## STEP 4 — Wait for Pods to Be Ready

### 4a. Watch pods start up (live view)

```powershell
kubectl get pods -n trustai -w
```

Wait until ALL pods show `Running` and `READY 1/1`:
```
NAME                        READY   STATUS    RESTARTS   AGE
postgres-xxxxxxxxx-xxxxx    1/1     Running   0          60s
backend-xxxxxxxxx-xxxxx     1/1     Running   0          45s
backend-xxxxxxxxx-yyyyy     1/1     Running   0          45s
frontend-xxxxxxxxx-xxxxx    1/1     Running   0          30s
```

Press `Ctrl+C` to stop watching once all are Running.

### 4b. Check Rollout Status

```powershell
kubectl rollout status deployment/postgres  -n trustai
kubectl rollout status deployment/backend   -n trustai
kubectl rollout status deployment/frontend  -n trustai
```

Expected for each:
```
deployment "xxx" successfully rolled out
```

---

## STEP 5 — Verify Everything is Running

```powershell
# All pods
kubectl get pods -n trustai

# All services + ports
kubectl get services -n trustai

# All deployments
kubectl get deployments -n trustai

# Storage
kubectl get pvc -n trustai
```

Expected services output:
```
NAME               TYPE        CLUSTER-IP      PORT(S)          AGE
postgres-service   ClusterIP   10.96.x.x       5432/TCP         ...
backend-service    ClusterIP   10.96.x.x       8000/TCP         ...
backend-nodeport   NodePort    10.96.x.x       8000:30800/TCP   ...
frontend-service   NodePort    10.96.x.x       3000:30300/TCP   ...
```

---

## STEP 6 — Access the Application

| Service | URL | Description |
|---|---|---|
| 🖥️ **Frontend** | http://localhost:30300 | TrustAI Web App |
| ⚙️ **Backend API** | http://localhost:30800 | FastAPI Root |
| 📖 **API Docs (Swagger)** | http://localhost:30800/docs | Interactive API docs |
| 📘 **API Docs (ReDoc)** | http://localhost:30800/redoc | ReDoc API docs |

Open your browser and go to **http://localhost:30300**

---

## STEP 7 — View Logs (Debugging)

### Backend logs (live)
```powershell
kubectl logs -f deployment/backend -n trustai
```

### Frontend logs
```powershell
kubectl logs -f deployment/frontend -n trustai
```

### PostgreSQL logs
```powershell
kubectl logs -f deployment/postgres -n trustai
```

### Logs from a specific pod
```powershell
# First get the pod name
kubectl get pods -n trustai

# Then tail its logs
kubectl logs -f <pod-name> -n trustai
# Example:
kubectl logs -f backend-7d9f6b8c4-xk2pq -n trustai
```

---

## STEP 8 — Useful Management Commands

### Restart all pods (after code change + rebuild)
```powershell
# 1. Rebuild image
docker build -t trustai-backend:latest .\backend\

# 2. Restart deployment to pick up new image
kubectl rollout restart deployment/backend -n trustai
kubectl rollout restart deployment/frontend -n trustai
```

### Scale backend replicas
```powershell
# Scale up to 3 replicas
kubectl scale deployment/backend --replicas=3 -n trustai

# Scale back to 2
kubectl scale deployment/backend --replicas=2 -n trustai
```

### Open a shell inside a running pod
```powershell
# Get pod name first
kubectl get pods -n trustai

# Exec into backend pod
kubectl exec -it <backend-pod-name> -n trustai -- /bin/bash
# Example:
kubectl exec -it backend-7d9f6b8c4-xk2pq -n trustai -- /bin/bash
```

### Describe a pod (detailed info + events)
```powershell
kubectl describe pod <pod-name> -n trustai
```

### Check resource usage
```powershell
kubectl top pods -n trustai
kubectl top nodes
```

---

## STEP 9 — Tear Down (Remove Everything)

```powershell
# Delete the entire namespace (removes ALL resources inside it)
kubectl delete namespace trustai
```

Or use the script:
```powershell
.\deploy\deploy.ps1 -Down
```

---

## 🔁 One-Command Deploy (Using Script)

Instead of steps 2–3, you can use the included PowerShell script:

```powershell
cd d:\Trust-AI

# Full deploy (build + apply)
.\deploy\deploy.ps1

# Restart pods
.\deploy\deploy.ps1 -Restart

# Tear down
.\deploy\deploy.ps1 -Down
```

---

## 🛠️ Troubleshooting

### Pod stuck in `Pending`
```powershell
kubectl describe pod <pod-name> -n trustai
# Look at "Events" section at the bottom
```
**Cause:** Usually not enough memory. Increase Docker Desktop memory:  
Settings → Resources → Memory → set to at least **4 GB**

### Pod in `CrashLoopBackOff`
```powershell
kubectl logs <pod-name> -n trustai --previous
```
**Common causes:**
- Backend: PostgreSQL not ready yet → wait 30s and retry
- Frontend: Bad `NEXT_PUBLIC_API_URL` env var

### Image not found / `ErrImagePull`
```powershell
# Verify image exists locally
docker images | Select-String "trustai"

# Re-build if missing
docker build -t trustai-backend:latest .\backend\
docker build -t trustai-frontend:latest .\frontend\
```
> **Important:** `imagePullPolicy: Never` is set in manifests — this means K8s uses the local Docker image only. You must build before deploying.

### Port already in use
```powershell
# Check what's using port 30300 or 30800
netstat -ano | findstr "30300"
netstat -ano | findstr "30800"
```

### Backend can't connect to PostgreSQL
```powershell
# Check postgres pod is Running first
kubectl get pods -n trustai

# Test DB connection from inside backend pod
kubectl exec -it <backend-pod-name> -n trustai -- /bin/bash
curl http://localhost:8000/
```

### Check all events in namespace
```powershell
kubectl get events -n trustai --sort-by='.lastTimestamp'
```

---

## 📋 Quick Reference Card

```powershell
# ── Deploy ──────────────────────────────────────────────────────
cd d:\Trust-AI
docker build -t trustai-backend:latest .\backend\
docker build -t trustai-frontend:latest .\frontend\
kubectl apply -f deploy\k8s\

# ── Status ──────────────────────────────────────────────────────
kubectl get pods        -n trustai
kubectl get services    -n trustai
kubectl get deployments -n trustai

# ── Logs ────────────────────────────────────────────────────────
kubectl logs -f deployment/backend  -n trustai
kubectl logs -f deployment/frontend -n trustai
kubectl logs -f deployment/postgres -n trustai

# ── Access ──────────────────────────────────────────────────────
# Frontend  → http://localhost:30300
# API Docs  → http://localhost:30800/docs

# ── Tear Down ───────────────────────────────────────────────────
kubectl delete namespace trustai
```


============================

kubectl logs deployment/frontend -n trustai --tail=50

kubectl logs deployment/backend -n trustai --tail=50