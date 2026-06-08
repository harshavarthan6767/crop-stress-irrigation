# 🚀 Kubernetes Deployment Guide

## Overview

Complete Kubernetes manifests for production deployment of the Intelligent Crop Stress Prediction System.

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│  Kubernetes Cluster                                      │
│  Namespace: crop-stress-system                           │
└──────────────────────────────────────────────────────────┘
            │
            ▼
    ┌───────┴──────────────────┐
    │  NGINX Ingress          │
    │  (crop-stress.local)    │
    └───────┬──────────────────┘
            │
    ┌───────┴────────────────────────────────┐
    │  API Gateway (Port 8009)                │
    │  - JWT Authentication                   │
    │  - Service Aggregation                  │
    └───────┬─────────────────────────────────┘
            │
    ┌───────┴─────────────────────────────────────────────────┐
    │  Microservices (Deployments)                             │
    ├──────────────────────────────────────────────────────────┤
    │  sensor-ingest (3 replicas)                              │
    │  ml-inference (2 replicas)                               │
    │  irrigation-decision (2 replicas)                      │
    │  lstm-inference (2 replicas)                           │
    │  ensemble-combiner (2 replicas)                          │
    │  weather-fetch (2 replicas)                            │
    │  actuator-gateway (2 replicas)                         │
    │  alert-notification (2 replicas)                         │
    └───────┬────────────────────────────────────────────────────┘
            │
    ┌───────┴─────────────────────────────────┐
    │  Infrastructure (StatefulSets)        │
    ├───────────────────────────────────────┤
    │  Kafka (1 replica)                    │
    │  Zookeeper (1 replica)                │
    │  TimescaleDB (1 replica)              │
    │  PostgreSQL (1 replica)               │
    │  MinIO (1 replica)                    │
    │  Redis (1 replica)                    │
    │  Mosquitto (1 replica)                │
    │  MLflow (1 replica)                   │
    └───────────────────────────────────────┘
```

## Prerequisites

- Kubernetes cluster (1.20+)
- kubectl configured
- PersistentVolume provisioner (or use hostPath for single node)
- Nginx Ingress Controller
- Docker registry (or use local images)

## Deployment Steps

### 1. Create Namespace

```bash
kubectl apply -f namespace.yaml
kubectl config set-context --current --namespace=crop-stress-system
```

### 2. Create Storage

```bash
kubectl apply -f storage.yaml
```

Creates PersistentVolumeClaims for:
- kafka-pvc (10Gi)
- timescaledb-pvc (20Gi)
- postgres-pvc (5Gi)
- minio-pvc (10Gi)
- models-pvc (2Gi)
- redis-pvc (2Gi)

### 3. Create Secrets

**Option A: Create secrets file**

```bash
# Edit secrets.yaml with base64-encoded values
echo -n 'your_password' | base64  # Copy output to secrets.yaml
kubectl apply -f secrets.yaml
```

**Option B: Create directly via kubectl**

```bash
kubectl create secret generic db-secrets \
  --from-literal=timescale_user=cropuser \
  --from-literal=timescale_password=croppass123 \
  --from-literal=postgres_user=configuser \
  --from-literal=postgres_password=configpass123 \
  -n crop-stress-system

kubectl create secret generic mqtt-secrets \
  --from-literal=username=field_node \
  --from-literal=password=fieldpass123 \
  -n crop-stress-system
```

### 4. Deploy Infrastructure

```bash
# Deploy Zookeeper first (Kafka dependency)
kubectl apply -f zookeeper-deployment.yaml

sleep 30  # Wait for Zookeeper

# Deploy Kafka
kubectl apply -f kafka-deployment.yaml

# Deploy databases
kubectl apply -f timescaledb-deployment.yaml
kubectl apply -f postgres-deployment.yaml
kubectl apply -f redis-deployment.yaml
kubectl apply -f minio-deployment.yaml

# Deploy Others
kubectl apply -f mosquitto-deployment.yaml
kubectl apply -f mlflow-deployment.yaml
```

### 5. Deploy Application Services

```bash
# Deploy microservices
kubectl apply -f sensor-ingest-deployment.yaml
kubectl apply -f data-preprocess-deployment.yaml
kubectl apply -f ml-inference-deployment.yaml
kubectl apply -f lstm-inference-deployment.yaml
kubectl apply -f ensemble-combiner-deployment.yaml
kubectl apply -f irrigation-decision-deployment.yaml
kubectl apply -f weather-fetch-deployment.yaml
kubectl apply -f actuator-gateway-deployment.yaml
kubectl apply -f alert-notification-deployment.yaml
kubectl apply -f api-gateway-deployment.yaml
```

### 6. Deploy Ingress

```bash
# Make sure your /etc/hosts has: 127.0.0.1 crop-stress.local
kubectl apply -f ingress.yaml
```

## Verify Deployment

```bash
# Check all pods
kubectl get pods -n crop-stress-system

# Get service endpoints
kubectl get svc -n crop-stress-system

# Check pod logs
kubectl logs -l app=ml-inference -n crop-stress-system --tail=50

# Port forward individual services (if needed)
kubectl port-forward svc/sensor-ingest 8000:8000 -n crop-stress-system
kubectl port-forward svc/api-gateway 8009:8009 -n crop-stress-system
```

## Access Services

### Via Ingress (Recommended)
```bash
curl http://crop-stress.local/health
```

### Via NodePort
```bash
# Get node IPs
kubectl get nodes -o wide

# Access Kafka (NodePort 30092)
kafka-node:30092
```

### Via Port Forward
```bash
kubectl port-forward -n crop-stress-system svc/api-gateway 8009:8009
# Access: http://localhost:8009
```

## Monitoring

### Check Service Health
```bash
kubectl get pods -n crop-stress-system -o=jsonpath='{.items[*].status.containerStatuses[0].state}'
```

### Get Logs
```bash
# All logs
kubectl logs -f deployment/ml-inference -n crop-stress-system

# Specific container
kubectl logs -f ml-inference-xxx -c ml-inference -n crop-stress-system
```

### Check Events
```bash
kubectl get events -n crop-stress-system --sort-by='.lastTimestamp'
```

## Scaling

### Scale Services
```bash
# Scale to more replicas
kubectl scale deployment sensor-ingest --replicas=5 -n crop-stress-system
kubectl scale deployment ml-inference --replicas=3 -n crop-stress-system
```

### Set Horizontal Pod Autoscaler (HPA)
```bash
# Based on CPU
kubectl autoscale deployment ml-inference --cpu-percent=70 --min=2 --max=10 -n crop-stress-system

# Check HPA
kubectl get hpa -n crop-stress-system
```

## Updates

### Rolling Update
```bash
# Update image tag
kubectl set image deployment/ml-inference ml-inference=crop-ml-inference:v2 -n crop-stress-system

# Check rollout status
kubectl rollout status deployment/ml-inference -n crop-stress-system
```

### Rollback
```bash
kubectl rollout undo deployment/ml-inference -n crop-stress-system
```

## Debugging

### Pod Issues
```bash
# Describe pod for events
kubectl describe pod ml-inference-xxx -n crop-stress-system

# Check logs for errors
kubectl logs ml-inference-xxx -n crop-stress-system | grep ERROR
```

### Service Connectivity
```bash
# Test from within cluster
kubectl run curl-test --image=curlimages/curl -i --rm --restart=Never \
  -- curl -s http://api-gateway:8009/health
```

### Check Secrets
```bash
kubectl get secrets -n crop-stress-system
kubectl describe secret db-secrets -n crop-stress-system
```

### Check PVC
```bash
kubectl get pvc -n crop-stress-system
kubectl describe pvc timescaledb-pvc -n crop-stress-system
```

## Production Considerations

### Resource Limits
Set appropriate limits in storage.yaml:
- TimescaleDB: 4GB RAM, 2 cores
- Kafka: 2GB RAM, 1 core
- ML Inference Services: 1GB RAM, 1 core
- Redis: 500MB RAM, 250m cores

### Pod Disruption Budgets
```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: ml-inference-pdb
  namespace: crop-stress-system
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: ml-inference
```

### Network Policies
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-sensor-ingress
  namespace: crop-stress-system
spec:
  podSelector:
    matchLabels:
      app: sensor-ingest
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: mosquitto
```

### Init Containers
For schema initialization:

```yaml
initContainers:
- name: schema-init
  image: postgres:16-alpine
  command: ['sh', '-c']
  args:
  - |
    until pg_isready -h timescaledb -p 5432 -U cropuser; do
      echo "Waiting for TimescaleDB..."
      sleep 2
    done
    psql -h timescaledb -U cropuser -d cropdb -f /sql/init.sql
```

## Cleanup

### Delete Everything
```bash
kubectl delete namespace crop-stress-system
kubectl delete pvc -n crop-stress-system --all
```

### Delete Specific Deployment
```bash
kubectl delete -f ml-inference-deployment.yaml
```

## Helm Alternative

For production, consider using Helm charts:

```bash
# Create Helm chart
helm create crop-stress-system

# Install
helm install crop-stress ./crop-stress-system -n crop-stress-system

# Upgrade
helm upgrade crop-stress ./crop-stress-system -n crop-stress-system
```

## Troubleshooting Checklist

- [ ] PVCs bound and have storage?
- [ ] Secrets created and decoded correctly?
- [ ] Zookeeper running before Kafka?
- [ ] All pods healthy (kubectl get pods)?
- [ ] Services have endpoints (kubectl get endpoints)?
- [ ] Ingress controller installed?
- [ ] Kafka topics created (check logs)?
- [ ] MLflow accessible?
- [ ] Models uploaded to MLflow?
- [ ] Service discovery working?

## YAML Files

### Core Service YAMLs
- `namespace.yaml` - Isolate resources
- `secrets.yaml` - Credentials (encode in base64)
- `storage.yaml` - Persistent storage
- `ingress.yaml` - External access

### Application YAMLs
- `sensor-ingest-deployment.yaml` - MQTT → Kafka bridge
- `ml-inference-deployment.yaml` - XGBoost model
- `irrigation-decision-deployment.yaml` - Decision engine
- `kafka-deployment.yaml` - Message streaming
- `timescaledb-deployment.yaml` - Time-series database

### Support YAMLs
- `postgres-deployment.yaml` - Configuration DB
- `redis-deployment.yaml` - Cache
- `mosquitto-deployment.yaml` - MQTT broker
- `mlflow-deployment.yaml` - ML tracking
- and 5 more service deployments...

## Deployment Status Template

Use this checklist after deployment:

```
✅ Namespace created
✅ Storage provisioned
✅ Secrets defined
✅ Kafka running
✅ Databases ready
✅ Sensor ingest active
✅ ML inference ready
✅ Irrigation decisions working
✅ Ingress accessible
✅ Health checks passing
```

---

**Deployment Command Quick Reference:**

```bash
# Full deployment (assuming kubectl configured)
kubectl apply -f namespace.yaml
kubectl apply -f secrets.yaml
kubectl apply -f storage.yaml
kubectl apply -f zookeeper-deployment.yaml
git add . &&!

sleep 30
kubectl apply -f kafka-deployment.yaml
kubectl apply -f timescaledb-deployment.yaml
kubectl apply -f postgres-deployment.yaml
kubectl apply -f redis-deployment.yaml
kubectl apply -f mosquitto-deployment.yaml
kubectl apply -f mlflow-deployment.yaml
kubectl apply -f minio-deployment.yaml

sleep 60
kubectl apply -f sensor-ingest-deployment.yaml
kubectl apply -f data-preprocess-deployment.yaml
kubectl apply -f ml-inference-deployment.yaml
kubectl apply -f lstm-inference-deployment.yaml
kubectl apply -f ensemble-combiner-deployment.yaml
kubectl apply -f irrigation-decision-deployment.yaml
kubectl apply -f weather-fetch-deployment.yaml
kubectl apply -f actuator-gateway-deployment.yaml
kubectl apply -f alert-notification-deployment.yaml
kubectl apply -f api-gateway-deployment.yaml

# Verify
kubectl wait --for=condition=available --timeout=300s deployment/api-gateway -n crop-stress-system
kubectl get pods -n crop-stress-system
```

---

**Alternative**: Use `kubectl apply -f .` on entire directory (will deploy in alphabetical order, add numbered prefixes if needed for dependency order)

**Production Deployment**: Use Helm charts for version management and easier upgrades

---

**Status**: ✅ **Kubernetes manifests complete - ready for production deployment**
