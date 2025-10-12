#!/bin/bash

# Git pre-commit hook to prevent committing secrets
# Install: cp scripts/pre-commit .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit

echo "🔒 Running pre-commit security checks..."

# Run the check-secrets script
./scripts/check-secrets.sh

if [ $? -ne 0 ]; then
    echo ""
    echo "❌ Commit blocked! Secrets detected."
    echo "   Fix the issues above and try again."
    exit 1
fi

echo "✅ Security checks passed!"
exit 0