#!/bin/bash

# Crop Stress Monitoring System Launcher
# This script orchestrates the entire system startup

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
COMPOSE_FILE="${COMPOSE_FILE:-infra/docker-compose.yml}"
ENV_FILE="${ENV_FILE:-.env}"
PROJECT_DIR="$(pwd)"

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."

    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed or not in PATH"
        exit 1
    fi

    # Check Docker Compose
    if ! docker compose version &> /dev/null; then
        log_error "Docker Compose is not installed or not in PATH"
        exit 1
    fi

    # Check Python (for ML training)
    if ! command -v python3 &> /dev/null; then
        log_warning "Python3 is not installed - ML training will not be available"
    fi

    # Check environment file
    if [ ! -f "$ENV_FILE" ]; then
        log_warning "Environment file not found at $ENV_FILE"
        log_info "Creating default environment file..."
        cp .env.example "$ENV_FILE" 2>/dev/null || true
    fi

    log_success "Prerequisites check completed"
}

# Show system status
show_status() {
    log_info "System Status"
    echo "================"

    # Check Docker containers
    local running_containers=$(docker compose -f "$COMPOSE_FILE" ps --format json 2>/dev/null | grep -c '"State":"running"' || echo "0")
    local total_containers=$(docker compose -f "$COMPOSE_FILE" ps --format json 2>/dev/null | grep -c '"State":' || echo "0")

    echo "Docker Containers: $running_containers/$total_containers running"

    # Check ports
    for port in 3000 8009 1883 5432 9092 6379 5000 9000; do
        if lsof -i :$port >/dev/null 2>&1; then
            echo "✓ Port $port: In use"
        else
            echo "✗ Port $port: Available"
        fi
    done

    # Check web dashboard
    if curl -s http://localhost:3000 > /dev/null; then
        echo "✓ Web Dashboard: Running"
    else
        echo "✗ Web Dashboard: Not running"
    fi

    # Check API Gateway
    if curl -s http://localhost:8009/health > /dev/null; then
        echo "✓ API Gateway: Running"
    else
        echo "✗ API Gateway: Not running"
    fi
}

# Start infrastructure services
start_infrastructure() {
    log_info "Starting infrastructure services..."

    # Create necessary directories
    mkdir -p data/postgres data/kafka data/redis data/mosquitto/log data/minio/bucket

    # Start infrastructure services
    docker compose -f infra/docker-compose.yml up -d

    # Wait for services to be ready
    log_info "Waiting for infrastructure to be ready..."

    # Wait for PostgreSQL
    until docker compose -f infra/docker-compose.yml exec -T postgres pg_isready -U postgres; do
        echo "Waiting for PostgreSQL..."
        sleep 2
    done
    log_success "PostgreSQL is ready"

    # Wait for Kafka
    until docker compose -f infra/docker-compose.yml exec -T kafka kafka-broker-api-versions.sh --bootstrap-server localhost:9092 2>/dev/null; do
        echo "Waiting for Kafka..."
        sleep 3
    done
    log_success "Kafka is ready"

    # Wait for Redis
    until docker compose -f infra/docker-compose.yml exec -T redis redis-cli ping 2>/dev/null; do
        echo "Waiting for Redis..."
        sleep 2
    done
    log_success "Redis is ready"

    # Wait for MQTT broker
    until docker compose -f infra/docker-compose.yml exec -T mqtt-broker mosquitto_pub -t test -m 'test' 2>/dev/null || echo "MQTT check"; do
        echo "Waiting for MQTT broker..."
        sleep 2
    done
    log_success "MQTT broker is ready"

    # Initialize database schema
    log_info "Initializing database schema..."
    docker compose -f infra/docker-compose.yml exec -T postgres psql -U postgres -d cropstressdb < infra/init-scripts/01_create_tables.sql
    log_success "Database schema initialized"

    log_success "Infrastructure services started successfully"
}

# Start application services
start_services() {
    log_info "Starting application services..."

    # Build and start all microservices
    docker compose -f "$COMPOSE_FILE" up -d --build

    log_success "Application services started"

    # Display service URLs
    echo ""
    log_info "Service URLs:"
    echo "  Web Dashboard:     http://localhost:3000"
    echo "  API Gateway:       http://localhost:8009"
    echo "  MLflow:            http://localhost:5000"
    echo "  MinIO Console:     http://localhost:9001"
    echo "  Kafka UI:          http://localhost:8080 (if enabled)"
    echo "  Mosquitto MQTT:    mqtt://localhost:1883"
    echo ""
}

# Stop all services
stop_services() {
    log_info "Stopping all services..."

    docker compose -f "$COMPOSE_FILE" down
    docker compose -f infra/docker-compose.yml down

    log_success "All services stopped"
}

# View logs
view_logs() {
    local service_name=$1
    if [ -z "$service_name" ]; then
        docker compose -f "$COMPOSE_FILE" logs -f
    else
        docker compose -f "$COMPOSE_FILE" logs -f "$service_name"
    fi
}

# Restart specific service
restart_service() {
    local service_name=$1
    if [ -z "$service_name" ]; then
        log_error "Service name required"
        return 1
    fi

    log_info "Restarting service: $service_name"
    docker compose -f "$COMPOSE_FILE" restart "$service_name"
    log_success "Service $service_name restarted"
}

# Health check
health_check() {
    log_info "Performing health check..."

    local failed=0

    # Check API Gateway
    if curl -s http://localhost:8009/health > /dev/null; then
        log_success "API Gateway: OK"
    else
        log_error "API Gateway: UNHEALTHY"
        ((failed++))
    fi

    # Check Web Dashboard
    if curl -s http://localhost:3000 > /dev/null; then
        log_success "Web Dashboard: OK"
    else
        log_error "Web Dashboard: UNHEALTHY"
        ((failed++))
    fi

    # Check database
    if docker compose -f infra/docker-compose.yml exec -T postgres pg_isready -U postgres > /dev/null; then
        log_success "PostgreSQL: OK"
    else
        log_error "PostgreSQL: UNHEALTHY"
        ((failed++))
    fi

    # Check Redis
    if docker compose -f infra/docker-compose.yml exec -T redis redis-cli ping > /dev/null; then
        log_success "Redis: OK"
    else
        log_error "Redis: UNHEALTHY"
        ((failed++))
    fi

    if [ $failed -eq 0 ]; then
        log_success "All services healthy!"
        return 0
    else
        log_error "$failed service(s) are unhealthy"
        return 1
    fi
}

# Train ML models
train_models() {
    log_info "Training ML models..."

    if [ ! -f "ml/train_xgb.py" ]; then
        log_error "ML training script not found"
        return 1
    fi

    cd "$PROJECT_DIR/ml"
    python3 train_xgb.py
    cd "$PROJECT_DIR"

    log_success "ML models trained"
}

# Setup for development
setup_dev() {
    log_info "Setting up development environment..."

    # Install Python dependencies
    if [ -f "ml/requirements.txt" ]; then
        pip3 install -r ml/requirements.txt
    fi

    # Install Node.js dependencies for dashboard
    if [ -f "services/web-dashboard/package.json" ]; then
        cd services/web-dashboard && npm install
        cd "$PROJECT_DIR"
    fi

    log_success "Development environment setup complete"
}

# Show help
show_help() {
    cat << EOF
Crop Stress Monitoring System Launcher

Usage: $0 [COMMAND] [OPTIONS]

Commands:
  start          Start all services (infrastructure + applications)
  start-infra    Start only infrastructure services
  start-apps     Start only application services
  stop           Stop all services
  restart        Restart application services
  restart [svc]  Restart specific service
  status         Show system status
  logs [svc]     View logs (all or specific service)
  health         Perform health check
  train          Train ML models
  setup          Setup development environment
  dashboard      Open web dashboard in browser
  help           Show this help message

Examples:
  $0 start                    # Start everything
  $0 start-infra              # Start infrastructure only
  $0 restart sensor-ingest     # Restart specific service
  $0 logs                     # View all logs
  $0 logs api-gateway         # View specific service logs

Environment Variables:
  COMPOSE_FILE    Docker Compose file path (default: infra/docker-compose.yml)
  ENV_FILE        Environment file path (default: .env)
  PROJECT_DIR     Project directory (default: current directory)

EOF
}

# Open dashboard in browser
open_dashboard() {
    if command -v xdg-open &> /dev/null; then
        xdg-open http://localhost:3000
    elif command -v open &> /dev/null; then
        open http://localhost:3000
    else
        log_info "Please open http://localhost:3000 in your browser"
    fi
}

# Main command handler
main() {
    case "${1:-help}" in
        start)
            check_prerequisites
            start_infrastructure
            sleep 5
            start_services
            ;;
        start-infra)
            check_prerequisites
            start_infrastructure
            ;;
        start-apps)
            check_prerequisites
            start_services
            ;;
        stop)
            stop_services
            ;;
        restart)
            if [ -n "$2" ]; then
                restart_service "$2"
            else
                stop_services
                sleep 3
                start_services
            fi
            ;;
        status)
            show_status
            ;;
        logs)
            view_logs "$2"
            ;;
        health)
            health_check
            ;;
        train)
            train_models
            ;;
        setup)
            setup_dev
            ;;
        dashboard)
            open_dashboard
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            log_error "Unknown command: $1"
            show_help
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"