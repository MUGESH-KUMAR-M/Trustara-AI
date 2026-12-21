# Kubernetes manifests

`02-secret.example.yaml` is a **template with empty values**. Never put real
values in a committed file. Create the secret out-of-band:

```bash
kubectl -n trustai create secret generic trustai-secret \
  --from-literal=POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" \
  --from-literal=SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
```

`deploy/deploy.ps1` does this automatically when the secret does not exist yet.
In managed clusters prefer Sealed Secrets or External Secrets.
