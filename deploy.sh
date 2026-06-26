#!/bin/bash
# Deployment script for Earth Intelligence System

set -e

echo "=========================================="
echo "🌍 Earth Intelligence System - Deployment"
echo "=========================================="

# Check prerequisites
echo "📋 Checking prerequisites..."

if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose not found. Please install Docker Compose first."
    exit 1
fi

# Load environment variables
if [ -f .env ]; then
    echo "✅ Loading environment variables..."
    source .env
else
    echo "⚠️ .env file not found. Creating from template..."
    if [ ! -f .env ]; then
    echo "Error: .env not found. Create it from .env.example:"
    echo "  cp .env.example .env"
    exit 1
fi
    echo "Please edit .env file with your API keys and settings."
    exit 1
fi

# Create data directories
echo "📁 Creating data directories..."
mkdir -p data/{raw,processed,cache,reports}
mkdir -p logs

# Setup Docker network
echo "🌐 Setting up Docker network..."
docker network create earth_intel_network 2>/dev/null || true

# Build and start services
echo "🚀 Building and starting services..."
docker-compose up -d --build

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 10

# Run database migrations
echo "🗄️ Running database migrations..."
docker-compose exec api python -m src.db.migrate

# Check service health
echo "🏥 Checking service health..."

for service in api web db redis; do
    if docker-compose ps $service | grep -q "Up"; then
        echo "✅ $service is running"
    else
        echo "❌ $service is not running"
    fi
done

# Show deployment info
echo ""
echo "=========================================="
echo "✅ DEPLOYMENT COMPLETE!"
echo "=========================================="
echo ""
echo "Access the platform:"
echo "  Dashboard: http://localhost"
echo "  API: http://localhost:5000"
echo "  API Documentation: http://localhost:5000/docs"
echo "  Grafana: http://localhost:3000"
echo "  Prometheus: http://localhost:9090"
echo ""
echo "Default credentials:"
echo "  Grafana: admin/admin (change on first login)"
echo ""
echo "Useful commands:"
echo "  docker-compose logs -f api    # View API logs"
echo "  docker-compose logs -f worker # View worker logs"
echo "  docker-compose down           # Stop all services"
echo "=========================================="

# Show system status
echo ""
echo "📊 System Status:"
docker-compose ps
