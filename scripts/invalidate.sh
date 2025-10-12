#!/bin/bash

set -e

if [ $# -ne 1 ]; then
    echo "Usage: $0 <distribution-id>"
    exit 1
fi

DIST_ID=$1

echo "Creating CloudFront invalidation for distribution: $DIST_ID"

INVALIDATION_ID=$(aws cloudfront create-invalidation \
    --distribution-id "$DIST_ID" \
    --paths "/*" \
    --query 'Invalidation.Id' \
    --output text)

echo "Invalidation created: $INVALIDATION_ID"
echo "Checking status..."

aws cloudfront wait invalidation-completed \
    --distribution-id "$DIST_ID" \
    --id "$INVALIDATION_ID" &

WAIT_PID=$!

while kill -0 $WAIT_PID 2>/dev/null; do
    echo -n "."
    sleep 2
done

echo ""
echo "Invalidation completed!"