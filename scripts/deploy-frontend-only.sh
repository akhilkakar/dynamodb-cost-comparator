#!/bin/bash

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Get environment
echo "Select environment:"
echo "  1) dev"
echo "  2) test"
echo "  3) prod"
read -p "Enter choice [1-3]: " env_choice

case $env_choice in
    1) ENVIRONMENT="dev" ;;
    2) ENVIRONMENT="test" ;;
    3) ENVIRONMENT="prod" ;;
    *)
        print_error "Invalid choice"
        exit 1
        ;;
esac

print_info "Selected environment: $ENVIRONMENT"

# Get AWS profile
prompt_input() {
    local prompt="$1"
    local var_name="$2"
    local default="$3"

    if [ -n "$default" ]; then
        read -p "$prompt [$default]: " input
        # Trim whitespace
        input="$(echo "${input:-$default}" | xargs)"
        eval "$var_name=\"$input\""
    else
        read -p "$prompt: " input
        # Trim whitespace
        input="$(echo "$input" | xargs)"
        eval "$var_name=\"$input\""
    fi
}

prompt_input "AWS Profile" AWS_PROFILE "default"
export AWS_PROFILE

# Get AWS region
AWS_REGION=$(aws configure get region || echo "ap-southeast-2")
print_info "AWS Profile: $AWS_PROFILE"
print_info "AWS Region: $AWS_REGION"

# Get stack name
STACK_NAME="dynamodb-cost-comparator-${ENVIRONMENT}"

print_info "Step 1/3: Building frontend..."
cd frontend

if [ ! -d "node_modules" ]; then
    print_info "Installing frontend dependencies..."
    npm install
fi

print_info "Building React application..."
npm run build

cd ..

print_info "Step 2/3: Getting S3 bucket name..."
S3_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`S3BucketName`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

if [ -z "$S3_BUCKET" ] || [ "$S3_BUCKET" = "None" ]; then
    print_error "Could not find S3 bucket for stack: $STACK_NAME"
    print_error "Make sure the stack is deployed first"
    exit 1
fi

print_info "S3 Bucket: $S3_BUCKET"

print_info "Step 3/3: Uploading frontend to S3..."

# Upload static assets with long cache
aws s3 sync frontend/dist/ "s3://${S3_BUCKET}/" \
    --delete \
    --cache-control "public, max-age=31536000, immutable" \
    --exclude "index.html" \
    --exclude "*.map"

# Upload index.html with no cache
aws s3 cp frontend/dist/index.html "s3://${S3_BUCKET}/index.html" \
    --cache-control "public, max-age=0, must-revalidate" \
    --content-type "text/html"

print_info "Getting CloudFront Distribution ID..."
CLOUDFRONT_DIST_ID=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontDistributionId`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

if [ -n "$CLOUDFRONT_DIST_ID" ] && [ "$CLOUDFRONT_DIST_ID" != "None" ]; then
    print_info "Invalidating CloudFront cache..."
    INVALIDATION_ID=$(aws cloudfront create-invalidation \
        --distribution-id "$CLOUDFRONT_DIST_ID" \
        --paths "/*" \
        --query 'Invalidation.Id' \
        --output text)

    print_info "Invalidation ID: ${INVALIDATION_ID}"
    print_warn "CloudFront invalidation may take 2-3 minutes to complete"
else
    print_warn "No CloudFront distribution found - changes will be available immediately"
fi

echo ""
echo "=================================================="
print_info "Frontend deployment completed successfully!"
echo "=================================================="
echo ""
echo "Environment: ${ENVIRONMENT}"
echo "S3 Bucket: ${S3_BUCKET}"
echo "AWS Region: ${AWS_REGION}"
if [ -n "$CLOUDFRONT_DIST_ID" ] && [ "$CLOUDFRONT_DIST_ID" != "None" ]; then
    echo "CloudFront Distribution ID: ${CLOUDFRONT_DIST_ID}"
fi
echo ""
