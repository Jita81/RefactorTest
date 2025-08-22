#!/bin/bash
set -e

echo "🏗️  Building work-item-migration..."

# Build Docker image
docker build -t work-item-migration:latest .

# Run security scan
echo "🔒 Running security scan..."
docker run --rm -v "$(pwd):/app" aquasec/trivy fs --security-checks vuln /app

# Run tests in container
echo "🧪 Running tests..."
docker run --rm work-item-migration:latest python -m pytest tests/ -v

# Tag for registry
if [ ! -z "${GITHUB_SHA}" ]; then
    docker tag work-item-migration:latest ghcr.io/${GITHUB_REPOSITORY}/work-item-migration:${GITHUB_SHA}
    echo "✅ Built and tagged work-item-migration:${GITHUB_SHA}"
else
    echo "✅ Built work-item-migration:latest"
fi
