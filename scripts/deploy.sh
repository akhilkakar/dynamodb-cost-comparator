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

prompt_input() {
    local prompt="$1"
    local var_name="$2"
    local default="$3"
    
    if [ -n "$default" ]; then
        read -p "$prompt [$default]: " input
        eval "$var_name=\"${input:-$default}\""
    else
        read -p "$prompt: " input
        eval "$var_name=\"$input\""
    fi
}

echo "=================================================="
echo "  DynamoDB Cost Comparator - Deployment Script"
echo "=================================================="
echo ""

print_info "Checking prerequisites..."

if ! command -v aws &> /dev/null; then
    print_error "AWS CLI not found. Please install it first."
    exit 1
fi

if ! command -v node &> /dev/null; then
    print_error "Node.js not found. Please install it first."
    exit 1
fi

if ! command -v python3 &> /dev/null; then
    print_error "Python 3 not found. Please install it first."
    exit 1
fi

print_info "All prerequisites met!"
echo ""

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
echo ""

prompt_input "AWS Profile" AWS_PROFILE "default"
export AWS_PROFILE

AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
AWS_REGION=$(aws configure get region || echo "us-east-1")

print_info "AWS Account: $AWS_ACCOUNT_ID"
print_info "AWS Region: $AWS_REGION"
echo ""

print_info "Configuration Parameters:"
echo ""

prompt_input "reCAPTCHA Site Key" RECAPTCHA_SITE_KEY
prompt_input "reCAPTCHA Secret Key" RECAPTCHA_SECRET
prompt_input "Custom Domain (optional)" SITE_DOMAIN ""
prompt_input "ACM Certificate ARN (optional)" CERT_ARN ""
prompt_input "Global Rate Limit (req/5min)" GLOBAL_RATE_LIMIT "100"
prompt_input "Per-IP Rate Limit (req/5sec)" PER_IP_RATE_LIMIT "20"

echo ""

print_warn "You are about to deploy to: $ENVIRONMENT"
print_warn "AWS Account: $AWS_ACCOUNT_ID"
print_warn "AWS Region: $AWS_REGION"
echo ""
read -p "Do you want to continue? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    print_info "Deployment cancelled"
    exit 0
fi

echo ""
print_info "Starting deployment..."

STACK_NAME="dynamodb-cost-comparator-${ENVIRONMENT}"
DEPLOYMENT_BUCKET="dynamodb-cost-calc-deploy-${ENVIRONMENT}-${AWS_ACCOUNT_ID}"

print_info "Step 1/7: Checking deployment bucket..."

if ! aws s3 ls "s3://${DEPLOYMENT_BUCKET}" 2>/dev/null; then
    print_info "Creating deployment bucket: ${DEPLOYMENT_BUCKET}"
    aws s3 mb "s3://${DEPLOYMENT_BUCKET}" --region "$AWS_REGION"
    
    aws s3api put-bucket-versioning \
        --bucket "${DEPLOYMENT_BUCKET}" \
        --versioning-configuration Status=Enabled
    
    aws s3api put-bucket-encryption \
        --bucket "${DEPLOYMENT_BUCKET}" \
        --server-side-encryption-configuration '{
            "Rules": [{
                "ApplyServerSideEncryptionByDefault": {
                    "SSEAlgorithm": "AES256"
                }
            }]
        }'
else
    print_info "Deployment bucket already exists"
fi

print_info "Step 2/7: Building frontend..."
cd frontend

if [ ! -d "node_modules" ]; then
    print_info "Installing frontend dependencies..."
    npm install
fi

print_info "Building React application..."
VITE_RECAPTCHA_SITE_KEY="$RECAPTCHA_SITE_KEY" \
VITE_ENVIRONMENT="$ENVIRONMENT" \
npm run build

cd ..

print_info "Step 3/7: Packaging Lambda function..."
./scripts/package_lambda.sh

print_info "Step 4/7: Uploading Lambda package..."
aws s3 cp backend/lambda.zip "s3://${DEPLOYMENT_BUCKET}/lambda/${ENVIRONMENT}/lambda.zip"

print_info "Step 5/7: Uploading CloudFormation templates..."
aws s3 sync infra/templates/ "s3://${DEPLOYMENT_BUCKET}/templates/" --delete

print_info "Step 6/7: Deploying CloudFormation stack..."

PARAMETERS="ParameterKey=Environment,ParameterValue=${ENVIRONMENT}"
PARAMETERS="${PARAMETERS} ParameterKey=RecaptchaSiteKey,ParameterValue=${RECAPTCHA_SITE_KEY}"
PARAMETERS="${PARAMETERS} ParameterKey=RecaptchaSecret,ParameterValue=${RECAPTCHA_SECRET}"
PARAMETERS="${PARAMETERS} ParameterKey=GlobalRateLimit,ParameterValue=${GLOBAL_RATE_LIMIT}"
PARAMETERS="${PARAMETERS} ParameterKey=PerIPRateLimit,ParameterValue=${PER_IP_RATE_LIMIT}"

if [ -n "$SITE_DOMAIN" ]; then
    PARAMETERS="${PARAMETERS} ParameterKey=SiteDomain,ParameterValue=${SITE_DOMAIN}"
fi

if [ -n "$CERT_ARN" ]; then
    PARAMETERS="${PARAMETERS} ParameterKey=CertificateArn,ParameterValue=${CERT_ARN}"
fi

aws cloudformation deploy \
    --template-file infra/templates/main.yml \
    --stack-name "$STACK_NAME" \
    --parameter-overrides $PARAMETERS \
    --capabilities CAPABILITY_NAMED_IAM \
    --region "$AWS_REGION"

print_info "Retrieving stack outputs..."

S3_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`S3BucketName`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

CLOUDFRONT_DIST_ID=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontDistributionId`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

CLOUDFRONT_URL=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontURL`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

API_URL=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`APIURL`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

DASHBOARD_URL=$(aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[?OutputKey==`DashboardURL`].OutputValue' \
    --output text \
    --region "$AWS_REGION")

print_info "Step 7/7: Uploading frontend to S3..."

aws s3 sync frontend/dist/ "s3://${S3_BUCKET}/" \
    --delete \
    --cache-control "public, max-age=31536000" \
    --exclude "index.html"

aws s3 cp frontend/dist/index.html "s3://${S3_BUCKET}/index.html" \
    --cache-control "no-cache, no-store, must-revalidate"

print_info "Invalidating CloudFront cache..."
aws cloudfront create-invalidation \
    --distribution-id "$CLOUDFRONT_DIST_ID" \
    --paths "/*" \
    > /dev/null

echo ""
echo "=================================================="
print_info "Deployment completed successfully!"
echo "=================================================="
echo ""
echo "Frontend URL: https://${CLOUDFRONT_URL}"
echo "API URL: ${API_URL}"
echo "Dashboard URL: ${DASHBOARD_URL}"
echo ""
echo "S3 Bucket: ${S3_BUCKET}"
echo "CloudFront Distribution ID: ${CLOUDFRONT_DIST_ID}"
echo ""
print_info "Note: CloudFront invalidation may take 5-10 minutes to complete"
echo ""