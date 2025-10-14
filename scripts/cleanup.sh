#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if required arguments are provided
if [ $# -lt 2 ]; then
    echo -e "${RED}Usage: $0 <environment> <aws-profile>${NC}"
    echo "Example: $0 dev my-sso-profile"
    exit 1
fi

ENVIRONMENT=$1
AWS_PROFILE=$2
REGION="ap-southeast-2"
WAF_REGION="us-east-1"

# Verify AWS profile exists
if ! aws sts get-caller-identity --profile ${AWS_PROFILE} &>/dev/null; then
    echo -e "${RED}Error: AWS profile '${AWS_PROFILE}' not found or not authenticated${NC}"
    echo "Please run: aws sso login --profile ${AWS_PROFILE}"
    exit 1
fi

ACCOUNT_ID=$(aws sts get-caller-identity --profile ${AWS_PROFILE} --query Account --output text)
BUCKET_NAME="ddb-cost-calc-${ENVIRONMENT}-${ACCOUNT_ID}"

echo -e "${YELLOW}=== Cleaning up DynamoDB Cost Calculator ===${NC}"
echo "Environment: ${ENVIRONMENT}"
echo "AWS Profile: ${AWS_PROFILE}"
echo "Account ID: ${ACCOUNT_ID}"
echo "Main Region: ${REGION}"
echo "WAF Region: ${WAF_REGION}"
echo "Bucket Name: ${BUCKET_NAME}"
echo ""

# Confirmation prompt
read -p "Are you sure you want to delete all resources? (yes/no): " CONFIRM
if [ "$CONFIRM" != "yes" ]; then
    echo -e "${YELLOW}Cleanup cancelled${NC}"
    exit 0
fi

# Empty S3 bucket
echo -e "\n${YELLOW}[1/3] Emptying S3 bucket...${NC}"
if aws s3 ls "s3://${BUCKET_NAME}" --profile ${AWS_PROFILE} --region ${REGION} 2>/dev/null; then
    echo "Found bucket: ${BUCKET_NAME}"

    # Check if bucket has objects
    OBJECT_COUNT=$(aws s3 ls "s3://${BUCKET_NAME}" --recursive --profile ${AWS_PROFILE} --region ${REGION} | wc -l)
    echo "Object count: ${OBJECT_COUNT}"

    if [ ${OBJECT_COUNT} -gt 0 ]; then
        echo "Deleting objects..."
        aws s3 rm "s3://${BUCKET_NAME}/" --recursive --profile ${AWS_PROFILE} --region ${REGION}
    fi

    # Delete all versions (for versioned buckets)
    echo "Checking for object versions..."
    VERSIONS=$(aws s3api list-object-versions \
      --bucket ${BUCKET_NAME} \
      --profile ${AWS_PROFILE} \
      --region ${REGION} \
      --output json \
      --query 'Versions[].{Key:Key,VersionId:VersionId}' 2>/dev/null || echo "[]")

    if [ "$VERSIONS" != "[]" ] && [ "$VERSIONS" != "null" ]; then
        echo "Deleting object versions..."
        echo "$VERSIONS" | \
        jq -r '.[] | "aws s3api delete-object --bucket '${BUCKET_NAME}' --key \"\(.Key)\" --version-id \(.VersionId) --profile '${AWS_PROFILE}' --region '${REGION}'"' | \
        bash
    fi

    # Delete all delete markers
    echo "Checking for delete markers..."
    DELETE_MARKERS=$(aws s3api list-object-versions \
      --bucket ${BUCKET_NAME} \
      --profile ${AWS_PROFILE} \
      --region ${REGION} \
      --output json \
      --query 'DeleteMarkers[].{Key:Key,VersionId:VersionId}' 2>/dev/null || echo "[]")

    if [ "$DELETE_MARKERS" != "[]" ] && [ "$DELETE_MARKERS" != "null" ]; then
        echo "Deleting delete markers..."
        echo "$DELETE_MARKERS" | \
        jq -r '.[] | "aws s3api delete-object --bucket '${BUCKET_NAME}' --key \"\(.Key)\" --version-id \(.VersionId) --profile '${AWS_PROFILE}' --region '${REGION}'"' | \
        bash
    fi

    echo -e "${GREEN}✓ S3 bucket emptied${NC}"
else
    echo "Bucket doesn't exist or already deleted"
fi

# Delete main stack
echo -e "\n${YELLOW}[2/3] Deleting main stack...${NC}"
STACK_STATUS=$(aws cloudformation describe-stacks \
    --stack-name dynamodb-cost-comparator-${ENVIRONMENT} \
    --profile ${AWS_PROFILE} \
    --region ${REGION} \
    --query 'Stacks[0].StackStatus' \
    --output text 2>/dev/null || echo "DOES_NOT_EXIST")

if [ "$STACK_STATUS" != "DOES_NOT_EXIST" ] && [ "$STACK_STATUS" != "DELETE_COMPLETE" ]; then
    echo "Found stack with status: $STACK_STATUS"
    echo "Deleting stack: dynamodb-cost-comparator-${ENVIRONMENT}"
    aws cloudformation delete-stack \
      --stack-name dynamodb-cost-comparator-${ENVIRONMENT} \
      --profile ${AWS_PROFILE} \
      --region ${REGION}

    echo "Waiting for stack deletion (this may take a few minutes)..."
    aws cloudformation wait stack-delete-complete \
      --stack-name dynamodb-cost-comparator-${ENVIRONMENT} \
      --profile ${AWS_PROFILE} \
      --region ${REGION} && \
    echo -e "${GREEN}✓ Main stack deleted${NC}" || \
    echo -e "${RED}✗ Failed to delete main stack${NC}"
else
    echo "Main stack doesn't exist or already deleted"
fi

# Delete WAF stack
echo -e "\n${YELLOW}[3/3] Deleting WAF stack...${NC}"
if aws cloudformation describe-stacks \
    --stack-name ddb-cost-calc-waf-${ENVIRONMENT} \
    --profile ${AWS_PROFILE} \
    --region ${WAF_REGION} 2>/dev/null; then

    echo "Deleting WAF stack: ddb-cost-calc-waf-${ENVIRONMENT}"
    aws cloudformation delete-stack \
      --stack-name ddb-cost-calc-waf-${ENVIRONMENT} \
      --profile ${AWS_PROFILE} \
      --region ${WAF_REGION}

    echo "Waiting for WAF stack deletion (this may take a few minutes)..."
    aws cloudformation wait stack-delete-complete \
      --stack-name ddb-cost-calc-waf-${ENVIRONMENT} \
      --profile ${AWS_PROFILE} \
      --region ${WAF_REGION} && \
    echo -e "${GREEN}✓ WAF stack deleted${NC}" || \
    echo -e "${RED}✗ Failed to delete WAF stack${NC}"
else
    echo "WAF stack doesn't exist or already deleted"
fi

echo -e "\n${GREEN}✅ Cleanup complete!${NC}"
echo ""
echo "To verify all resources are deleted:"
echo "  aws cloudformation list-stacks --profile ${AWS_PROFILE} --region ${REGION} --stack-status-filter DELETE_COMPLETE"
echo "  aws cloudformation list-stacks --profile ${AWS_PROFILE} --region ${WAF_REGION} --stack-status-filter DELETE_COMPLETE"
