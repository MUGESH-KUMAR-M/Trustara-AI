# Docker Deployment Guide

## Quick Start

### Build and Run
```bash
# Build image
docker build -t trustai-platform .

# Run container
docker run -p 8501:8501 trustai-platform
```

Access at: `http://localhost:8501`

### Using Docker Compose
```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

---

## Production Deployment

### Environment Variables
```bash
# Create .env file
cat > .env << EOF
STREAMLIT_SERVER_PORT=8501
STREAMLIT_SERVER_ADDRESS=0.0.0.0
STREAMLIT_SERVER_MAX_UPLOAD_SIZE=200
EOF

# Run with environment
docker run --env-file .env -p 8501:8501 trustai-platform
```

### Persistent Data
```bash
# Mount volumes for data persistence
docker run -p 8501:8501 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/outputs:/app/outputs \
  trustai-platform
```

### Resource Limits
```bash
# Limit CPU and memory
docker run -p 8501:8501 \
  --cpus="2.0" \
  --memory="4g" \
  trustai-platform
```

---

## Cloud Deployment

### AWS ECS
```bash
# Push to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

docker tag trustai-platform:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/trustai-platform:latest

docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/trustai-platform:latest

# Create ECS task definition
# Deploy to ECS cluster
```

### Google Cloud Run
```bash
# Build and push to GCR
gcloud builds submit --tag gcr.io/PROJECT-ID/trustai-platform

# Deploy to Cloud Run
gcloud run deploy trustai-platform \
  --image gcr.io/PROJECT-ID/trustai-platform \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated
```

### Azure Container Instances
```bash
# Push to ACR
az acr build --registry <registry-name> --image trustai-platform:latest .

# Deploy to ACI
az container create \
  --resource-group myResourceGroup \
  --name trustai-platform \
  --image <registry-name>.azurecr.io/trustai-platform:latest \
  --dns-name-label trustai-platform \
  --ports 8501
```

---

## Troubleshooting

### Container Won't Start
```bash
# Check logs
docker logs trustai-platform

# Interactive shell
docker run -it trustai-platform /bin/bash
```

### Port Conflicts
```bash
# Use different port
docker run -p 8502:8501 trustai-platform
```

### Out of Memory
```bash
# Increase memory limit
docker run --memory="8g" -p 8501:8501 trustai-platform
```