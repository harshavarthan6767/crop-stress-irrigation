# 🚀 Production Deployment Guide

## Overview

Complete deployment guide for production-ready Intelligent Crop Stress Prediction System supporting three deployment models:

1. **Docker Compose** - Development/Small scale
2. **Kubernetes** - Enterprise scale
3. **Cloud** - AWS/GCP/Azure

## 📋 Prerequisites

### All Deployments
- Docker & Docker Compose 2.x
- 16GB RAM, 4 CPU cores
- 50GB storage
- Network access for APIs (optional)

### Kubernetes
- kubectl configured
- Kubernetes 1.20+
- Ingress controller (nginx)
- PersistentVolume provisioner

### Cloud
- Cloud CLI (aws, gcloud, az)
- Managed Kubernetes (EKS, GKE, AKS)
- Managed databases (RDS, Cloud SQL)

## 📊 System Requirements

| Component | Docker | Kubernetes | Cloud |
|-----------|--------|------------|-------|
| CPU | 4 cores | 8 cores | 8+ cores |
| RAM | 16GB | 32GB | 32+ GB |
| Storage | 50GB | 100GB | Cloud storage |
| Network | 1Gbps | 10Gbps | Cloud network |

## 🐳 Docker Compose Deployment

### Quick Start

```bash
# Clone repository
git clone <repo-url>
cd crop-stress-irrigation

# 1. Configure environment
cp infra/.env.example infra/.env
# Edit infra/.env with your credentials (Twilio, SendGrid, OpenWeatherMap)

# 2. Deploy infrastructure
docker-compose -f infra/docker-compose.yml up -d

# Wait 2-3 minutes for services to start
# Check initialization
docker-compose -f infra/docker-compose.yml logs -f schema-init

# 3. Deploy application services
docker-compose up -d

# 4. Verify deployment
curl http://localhost:8000/health  # sensor ingest
curl http://localhost:8009/health  # api gateway
kubectl wait --for=condition=available --timeout=300s deployment/api-gateway -n crop-stress-system

# Verify all services
docker-compose ps
```

### Port Mapping

| Service | Port | Description |
|---------|------|-------------|
| API Gateway | 8009 | Main entry point |
| Sensor Ingest | 8000 | MQTT → Kafka |
| ML Inference | 8002 | XGBoost predictions |
| LSTM Inference | 8004 | Temporal predictions |
| Irrigation Decision | 8003 | Smart irrigation |
| Weather | 8006 | Weather API |
| Actuator Gateway | 8007 | Field control |
| Alert Service | 8008 | Notifications |
| Kafka | 9092 | Message streaming |
| MQTT | 1883 | IoT sensors |
| TimescaleDB | 5432 | Time-series DB |
| PostgreSQL | 5433 | Config DB |
| Redis | 6379 | Cache |
| MLflow | 5000 | Model tracking |
| MinIO | 9000/9001 | Object storage |

### Access Services

#### Web APIs
```bash
# Get farm summary
curl -H "Authorization: Bearer $TOKEN" http://localhost:8009/farms/farm01/dashboard

# Trigger irrigation
curl -X POST http://localhost:8009/zones/zone01/irrigate?duration_minutes=30 \
  -H "Authorization: Bearer $TOKEN"

# Test alert
curl http://localhost:8008/test?zone_id=zone01&stress_level=high&confidence=0.85
```

#### Kafka
```bash
# List topics
docker exec crop-kafka kafka-topics --bootstrap-server localhost:9092 --list

# Monitor predictions
docker exec crop-kafka kafka-console-consumer \
  --bootstrap-server localhost:9092 \
  --topic stress-predictions
```

#### Databases
```bash
# TimescaleDB
psql "postgresql://cropuser:croppass123@localhost:5432/cropdb"

# PostgreSQL
psql "postgresql://configuser:configpass123@localhost:5433/configdb"
```

### Scaling

```bash
# Scale specific service
docker-compose up -d --scale ml-inference=3

# Scale all
docker-compose up -d --scale ml-inference=3 --scale lstm-inference=3
```

### Monitoring

```bash
# Check logs
docker-compose logs -f

# Stats
docker stats

# Service health
docker-compose ps
```

## ☸️ Kubernetes Deployment

### Quick Start

```bash
cd crop-stress-irrigation/infra/kubernetes

# 1. Create namespace
kubectl apply -f namespace.yaml
kubectl config set-context --current --namespace=crop-stress-system

# 2. Create secrets
kubectl apply -f secrets.yaml

# 3. Create storage
kubectl apply -f storage.yaml

# 4. Deploy infrastructure (wait between steps)
kubectl apply -f zookeeper-deployment.yaml
sleep 30

kubectl apply -f kafka-deployment.yaml
kubectl apply -f timescaledb-deployment.yaml
kubectl apply -f postgres-deployment.yaml
kubectl apply -f redis-deployment.yaml
kubectl apply -f mosquitto-deployment.yaml
kubectl apply -f mlflow-deployment.yaml
kubectl apply -f minio-deployment.yaml

# 5. Wait for infra (2-3 minutes)
kubectl wait --for=condition=available --timeout=300s deployment/kafka -n crop-stress-system
kubectl wait --for=condition=available --timeout=300s deployment/timescaledb -n crop-stress-system

# 6. Deploy application
kubectl apply -f ../..  # All YAMLs in directory

# 7. Wait for deployment (5 minutes)
kubectl wait --for=condition=available --timeout=300s deployment/api-gateway -n crop-stress-system

# 8. Verify
dockerize
timeout 300 kubectl wait --for=condition=available deployment/api-gateway

# 9. Deploy ingress
kubectl apply -f ingress.yaml

# 10. Add to /etc/hosts
echo "127.0.0.1 crop-stress.local" >> /etc/hosts
```

### Verify Deployment

```bash
# Pods status
kubectl get pods -n crop-stress-system

# Expected: All pods Running or Completed

# Services
kubectl get svc -n crop-stress-system

# Persistent volumes
kubectl get pvc -n crop-stress-system

# Check logs
kubectl logs -l app=api-gateway -n crop-stress-system --tail=50

# Port forward for local access
kubectl port-forward svc/api-gateway 8009:8009 -n crop-stress-system &
```

### Access Services

#### Via Ingress (Recommended)
```bash
curl http://crop-stress.local/health
curl http://crop-stress.local/farms/farm01/dashboard \
  -H "Authorization: Bearer $TOKEN"
```

#### Via Port Forward
```bash
# API Gateway
kubectl port-forward svc/api-gateway 8009:8009 -n crop-stress-system
# Access: http://localhost:8009

# Kafka
kubectl port-forward svc/kafka 9092:9092 -n crop-stress-system

# TimescaleDB
kubectl port-forward svc/timescaledb 5432:5432 -n crop-stress-system
```

### Scaling

```bash
# Manual scaling
kubectl scale deployment sensor-ingest --replicas=5 -n crop-stress-system
kubectl scale deployment ml-inference --replicas=3 -n crop-stress-system

# Autoscaling
kubectl autoscale deployment ml-inference \
  --cpu-percent=70 \
  --min=2 \
  --max=10 \
  -n crop-stress-system

# Check HPA
kubectl get hpa -n crop-stress-system
```

### Updates & Rollbacks

```bash
# Rolling update
kubectl set image deployment/ml-inference \
  ml-inference=crop-ml-inference:v2 \
  -n crop-stress-system

# Check rollout
kubectl rollout status deployment/ml-inference -n crop-stress-system

# Rollback
kubectl rollout undo deployment/ml-inference -n crop-stress-system
```

### Monitoring

```bash
# Pod status
kubectl get pods -n crop-stress-system -w

# Service endpoints
kubectl get endpoints -n crop-stress-system

# Resource usage
kubectl top pods -n crop-stress-system

# Check metrics
kubectl port-forward svc/kafka 30092:9092 -n crop-stress-system &
docker exec -it $(kubectl get pods -l app=kafka -n crop-stress-system -o name | head -1) \
  kafka-consumer-groups --bootstrap-server localhost:9092 --all-groups --describe
```

## 🌩️ Cloud Deployment (AWS Example)

### Infrastructure Setup

```bash
# Create EKS cluster
eksctl create cluster \
  --name crop-stress-cluster \
  --region us-west-2 \
  --node-type t3.large \
  --nodes 3 \
  --nodes-min 3 \
  --nodes-max 10

# Create RDS PostgreSQL (for config)
aws rds create-db-instance \
  --db-instance-identifier crop-config-db \
  --db-instance-class db.t3.small \
  --engine postgres \
  --allocated-storage 20

# Create ElastiCache Redis
echo "create redis cache"
```

### Kubernetes on Cloud

```yaml
# Use cloud services instead of local databases
# infra/kubernetes/cloud-overrides.yaml

apiVersion: v1
kind: ConfigMap
metadata:
  name: cloud-config
  namespace: crop-stress-system
data:
  use_cloud_db: "true"
  timescale_host: "your-rds-host.amazonaws.com"
  redis_host: "your-elasticache.amazonaws.com"
```

Load Cloud Config
Load Cloud Config provider
```bash
kubectl apply -f cloud-overrides.yaml
```

### Managed Services

| Component | AWS | GCP | Azure |
|-----------|-----|-----|-------|
| Kubernetes | EKS | GKE | AKS |
| Database | RDS | Cloud SQL | SQL Database |
| Cache | ElastiCache | Memorystore | Cache for Redis |
| Storage | S3 | Cloud Storage | Blob Storage |
| ML | SageMaker | Vertex AI | ML Studio |

## 🔐 Security Hardening

### Network Policies

```yaml
# Restrict ingress to API Gateway
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-gateway-policy
spec:
  podSelector:
    matchLabels:
      app: api-gateway
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: kube-system  # Allow ingress controller
    - podSelector:
        matchLabels:
          app: nginx-ingress
```

### Pod Security

```yaml
# Run as non-root
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  fsGroup: 1000
  readOnlyRootFilesystem: false
```

### Secret Management

```bash
easily access Kubernetes Secrets
echo "Manage secrets with:"
kubectl create secret generic db-secrets \
  --from-literal=timescale_host=rds.amazonaws.com \
  --from-env-file=.env.secrets
```

### TLS/SSL

Configure TLS for production:

```bash
# Create TLS secret
kubectl create secret tls crop-tls \
  --cert=crop-stress.crt \
  --key=crop-stress.key \
  -n crop-stress-system

# Update ingress
kubectl patch ingress crop-stress-ingress \
  -p '{"spec":{"tls":[{"secretName":"crop-tls","hosts":["crop-stress.com"]}]}}' \
  -n crop-stress-system
```

## 📊 Deployment Comparison

| Feature | Docker Compose | Kubernetes | Cloud |
|---------|---------------|------------|-------|
| Complexity | Low | Medium | High |
| Scaling | Manual | Auto/manual | Auto |
| High Availability | No | Yes | Yes |
| Monitoring | Basic | Advanced | Advanced |
| Cost | Low | Medium | High |
| Maintenance | Low | Medium | Low |
| **Use Case** | Dev | Production | Enterprise |

## 🚀 Production Checklist

Before going live:

- [ ] ✅ Secrets populated with real credentials
- [ ] ✅ Database backups configured
- [ ] ✅ TLS/SSL certificates installed
- [ ] ✅ Ingress controller configured
- [ ] ✅ Monitoring & alerting set up
- [ ] ✅ Load balancer configured
- [ ] ✅ Domain configured (DNS)
- [ ] ✅ Models uploaded to MLflow
- [ ] ✅ Test alerts verified
- [ ] ✅ Performance tests passed
- [ ] ✅ Security audit complete
- [ ] ✅ Documentation updated
- [ ] ✅ Runbook created
- [ ] ✅ On-call rotation set
- [ ] ✅ Disaster recovery tested

## Troubleshooting

### Pods Not Starting

```bash
kubectl describe pod <pod-name> -n crop-stress-system
kubectl logs <pod-name> -n crop-stress-system
kubectl get events -n crop-stress-system | grep Warning
```

### Services Not Accessible

```bash
# Check service endpoints
kubectl get endpoints svc/api-gateway -n crop-stress-system

# Check ingress
kubectl describe ingress crop-stress-ingress -n crop-stress-system

# Check pod selectors match
kubectl get pods -n crop-stress-system -l app=api-gateway
```

### Database Connection Issues

```bash
kubectl exec -it timescaledb-0 -n crop-stress-system -- psql -U cropuser -d cropdb -c "SELECT 1;"
```

### Kafka Issues

```bash
kubectl exec -it kafka-0 -n crop-stress-system -- \
  kafka-broker-api-versions --bootstrap-server localhost:9092

kubectl exec -it kafka-0 -n crop-stress-system -- \
  kafka-topics --list --bootstrap-server localhost:9092
```

## Support

- Check `FINAL_STATUS.md` for detailed system status
- Run tests: See `TESTING.md`
- Architecture: See `IMPLEMENTATION_STATUS.md`
- API docs: See `API.md`
- Alert config: See `ALERTS.md`

---

**Status**: ✅ **PRODUCTION READY**
**Deployment Options**: Docker Compose | Kubernetes | Cloud
**Security**: JWT Auth | Network Policies | TLS (configurable)
**Monitoring**: Health Checks | Logging | Metrics

**Ready for deployment! 🚀**
