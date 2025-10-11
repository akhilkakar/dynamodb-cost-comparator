#!/bin/bash

set -e

echo "Packaging Lambda function..."

# Clean previous build
rm -rf backend/.venv_build
rm -f backend/lambda.zip

# Create temporary virtual environment
cd backend
python3 -m venv .venv_build

# Activate virtual environment
source .venv_build/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt -t .venv_build/lib/python3.12/site-packages/

# Create deployment package
cd .venv_build/lib/python3.12/site-packages/
zip -r ../../../../lambda.zip . -q

# Add Lambda source code
cd ../../../../src
zip -r ../lambda.zip . -q

cd ..

# Deactivate and clean up
deactivate
rm -rf .venv_build

echo "Lambda package created: backend/lambda.zip"
ls -lh lambda.zip