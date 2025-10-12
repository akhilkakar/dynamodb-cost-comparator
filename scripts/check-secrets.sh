#!/bin/bash

# Check for accidentally committed secrets
# Run this before committing: ./scripts/check-secrets.sh

set -e

echo "🔍 Checking for accidentally committed secrets..."
echo ""

FOUND_ISSUES=0

# Check if parameter files are staged
echo "Checking for sensitive parameter files..."
if git diff --cached --name-only | grep -E "infra/parameters/(dev|test|prod)\.json$"; then
    echo "❌ ERROR: Sensitive parameter file is staged!"
    echo "   These files contain secrets and should not be committed."
    echo "   Run: git reset HEAD infra/parameters/*.json"
    FOUND_ISSUES=1
else
    echo "✅ No sensitive parameter files staged"
fi
echo ""

# Check for .env files
echo "Checking for .env files..."
if git diff --cached --name-only | grep -E "\.env$|\.env\..*$" | grep -v "\.env\.example$"; then
    echo "❌ ERROR: .env file is staged!"
    echo "   Environment files contain secrets."
    echo "   Run: git reset HEAD .env*"
    FOUND_ISSUES=1
else
    echo "✅ No .env files staged"
fi
echo ""

# Check for common secret patterns in staged files
echo "Checking for secret patterns in staged files..."
if git diff --cached | grep -iE "recaptcha.?secret.*['\"]6Le[A-Za-z0-9_-]{38}"; then
    echo "❌ ERROR: Found reCAPTCHA secret pattern!"
    FOUND_ISSUES=1
fi

if git diff --cached | grep -iE "AKIA[0-9A-Z]{16}"; then
    echo "❌ ERROR: Found AWS Access Key pattern!"
    FOUND_ISSUES=1
fi

if git diff --cached | grep -iE "aws.?secret.?access.?key.*['\"][A-Za-z0-9/+=]{40}"; then
    echo "❌ ERROR: Found AWS Secret Key pattern!"
    FOUND_ISSUES=1
fi

if [ $FOUND_ISSUES -eq 0 ]; then
    echo "✅ No secret patterns detected in staged files"
else
    echo ""
    echo "⚠️  Please review and remove secrets before committing!"
    exit 1
fi

echo ""
echo "🎉 All checks passed! Safe to commit."
exit 0