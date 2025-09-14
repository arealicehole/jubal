# Jubal Development Makefile

.PHONY: help
help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# Development
.PHONY: dev
dev: ## Run Jubal Core in development mode
	cd core && uvicorn main:app --reload --port 8000

.PHONY: install
install: ## Install dependencies
	cd core && pip install -r requirements.txt

.PHONY: test
test: ## Run tests
	cd core && pytest

# Docker
.PHONY: build
build: ## Build Docker images
	docker-compose build

.PHONY: up
up: ## Start all services with Docker Compose
	docker-compose up -d

.PHONY: down
down: ## Stop all services
	docker-compose down

.PHONY: logs
logs: ## Show logs from all services
	docker-compose logs -f

.PHONY: restart
restart: down up ## Restart all services

# Database
.PHONY: db-init
db-init: ## Initialize database
	cd core && python -c "import asyncio; from storage import DataStore; asyncio.run(DataStore('sqlite:///./jubal.db').init())"

.PHONY: db-clean
db-clean: ## Clean database
	rm -f core/jubal.db

# Redis
.PHONY: redis
redis: ## Start Redis locally
	redis-server

.PHONY: redis-cli
redis-cli: ## Connect to Redis CLI
	redis-cli

# Testing Services
.PHONY: test-register
test-register: ## Test service registration
	@echo "Registering test service..."
	@curl -X POST http://localhost:8000/register \
		-H "Content-Type: application/json" \
		-d '{"service":"test","version":"1.0","endpoint":"http://localhost:9999","capabilities":{"accepts":["text"],"provides":["json"],"operations":["test"]}}'

.PHONY: test-health
test-health: ## Check Jubal Core health
	@curl http://localhost:8000/health | python -m json.tool

.PHONY: test-services
test-services: ## List registered services
	@curl http://localhost:8000/services | python -m json.tool

# Cleanup
.PHONY: clean
clean: ## Clean up generated files
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -f core/jubal.db

.PHONY: reset
reset: down clean ## Full reset (stop services and clean)
	docker-compose rm -f
	docker volume rm jubal_redis_data || true