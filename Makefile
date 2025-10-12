.PHONY: help install test build deploy clean lint format check-secrets

help:
	@echo "DynamoDB Cost Comparator - Makefile Commands"
	@echo ""
	@echo "  make install        - Install all dependencies"
	@echo "  make test           - Run all tests"
	@echo "  make build          - Build frontend and package Lambda"
	@echo "  make deploy         - Deploy to AWS (runs deploy script)"
	@echo "  make clean          - Clean build artifacts"
	@echo "  make lint           - Run linters"
	@echo "  make format         - Format code"
	@echo "  make check-secrets  - Check for accidentally committed secrets"
	@echo ""

install:
	@echo "Installing frontend dependencies..."
	cd frontend && npm install
	@echo "Installing backend dependencies..."
	cd backend && pip install -r requirements.txt
	@echo "Dependencies installed!"

test:
	@echo "Running frontend tests..."
	cd frontend && npm test
	@echo "Running backend tests..."
	cd backend && pytest
	@echo "All tests passed!"

build:
	@echo "Building frontend..."
	cd frontend && npm run build
	@echo "Packaging Lambda..."
	./scripts/package_lambda.sh
	@echo "Build complete!"

deploy:
	@echo "Deploying to AWS..."
	./scripts/deploy.sh

clean:
	@echo "Cleaning build artifacts..."
	rm -rf frontend/dist
	rm -rf frontend/node_modules
	rm -rf backend/.venv_build
	rm -f backend/lambda.zip
	rm -rf backend/__pycache__
	rm -rf backend/src/__pycache__
	rm -rf backend/.pytest_cache
	rm -rf backend/htmlcov
	@echo "Clean complete!"

lint:
	@echo "Linting frontend..."
	cd frontend && npm run lint
	@echo "Linting backend..."
	cd backend && pylint src/
	@echo "Linting complete!"

format:
	@echo "Formatting frontend..."
	cd frontend && npm run format
	@echo "Formatting backend..."
	cd backend && black src/
	@echo "Formatting complete!"

validate-cfn:
	@echo "Validating CloudFormation templates..."
	cfn-lint infra/templates/*.yml
	@echo "Validation complete!"

local-dev:
	@echo "Starting local development..."
	cd frontend && npm run dev

check-secrets:
	@echo "Checking for secrets in staged files..."
	@chmod +x scripts/check-secrets.sh
	@./scripts/check-secrets.sh

pre-commit: check-secrets lint
	@echo "Pre-commit checks passed!"