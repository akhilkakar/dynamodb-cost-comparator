# Security Guidelines

## 🔒 Sensitive Information Management

### Never Commit These Files

The following files contain sensitive information and are excluded from Git:

```
infra/parameters/dev.json      # Contains reCAPTCHA keys
infra/parameters/test.json     # Contains reCAPTCHA keys
infra/parameters/prod.json     # Contains reCAPTCHA keys
```

These files are listed in `.gitignore` to prevent accidental commits.

### Safe to Commit

Example templates without sensitive data:

```
infra/parameters/dev.json.example    ✅ Safe to commit
infra/parameters/test.json.example   ✅ Safe to commit
infra/parameters/prod.json.example   ✅ Safe to commit
```

## 🛡️ Setup Process

### 1. Copy Example Files

```bash
# Copy example files to create your actual parameter files
cp infra/parameters/dev.json.example infra/parameters/dev.json
cp infra/parameters/test.json.example infra/parameters/test.json
cp infra/parameters/prod.json.example infra/parameters/prod.json
```

### 2. Update with Your Secrets

Edit each file and replace placeholder values:

```bash
# Edit dev parameters
nano infra/parameters/dev.json

# Replace:
# - YOUR_RECAPTCHA_SITE_KEY_HERE
# - YOUR_RECAPTCHA_SECRET_HERE
```

### 3. Verify .gitignore

Ensure your actual parameter files are ignored:

```bash
# This should show nothing (files are ignored)
git status infra/parameters/*.json

# This should show the example files (not ignored)
git status infra/parameters/*.json.example
```

## 🔑 Secrets Management

### Local Development

Store secrets in:
- **Parameter files** (git-ignored): `infra/parameters/*.json`
- **Environment variables**: `.env` (also git-ignored)

### CI/CD (GitHub Actions)

Store secrets in **GitHub Secrets**:

1. Go to: Repository → Settings → Secrets and variables → Actions
2. Add these secrets:

**AWS Credentials:**
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `AWS_ACCOUNT_ID`

**reCAPTCHA Keys (per environment):**
- `RECAPTCHA_SITE_KEY_DEV`
- `RECAPTCHA_SECRET_DEV`
- `RECAPTCHA_SITE_KEY_TEST`
- `RECAPTCHA_SECRET_TEST`
- `RECAPTCHA_SITE_KEY_PROD`
- `RECAPTCHA_SECRET_PROD`

### Production

For production deployments, consider using:
- **AWS Secrets Manager** for secret rotation
- **AWS Systems Manager Parameter Store** for configuration
- **Environment-specific IAM roles** instead of access keys

## ⚠️ What to Never Commit

**Never commit:**
- ❌ API keys or secrets
- ❌ AWS access keys
- ❌ reCAPTCHA secrets
- ❌ Private certificates
- ❌ Database credentials
- ❌ Personal access tokens

## 🔍 Verify Before Committing

Before committing, run:

```bash
# Check for accidentally staged secrets
git diff --cached | grep -i "secret\|key\|password"

# Scan for secrets (if you have git-secrets installed)
git secrets --scan

# Review what you're about to commit
git status
git diff --cached
```

## 🚨 If You Accidentally Commit Secrets

### Immediate Actions

1. **Rotate the secrets immediately**
   - Generate new reCAPTCHA keys
   - Create new AWS access keys
   - Delete the compromised keys

2. **Remove from Git history**
   ```bash
   # Use BFG Repo-Cleaner or git-filter-branch
   # WARNING: This rewrites history
   
   # Install BFG
   brew install bfg
   
   # Remove sensitive file from history
   bfg --delete-files dev.json
   
   # Force push (dangerous!)
   git push --force
   ```

3. **Inform your team** if it's a shared repository

### Prevention

Install **git-secrets** to prevent commits with secrets:

```bash
# Install git-secrets
brew install git-secrets

# Initialize in repo
cd dynamodb-cost-comparator
git secrets --install

# Add AWS patterns
git secrets --register-aws

# Add custom patterns
git secrets --add 'recaptcha[_-]?secret'
git secrets --add '[0-9]{12}' # AWS Account IDs
```

## 📋 Security Checklist

Before pushing code:

- [ ] `.gitignore` includes `infra/parameters/*.json`
- [ ] `.gitignore` includes `.env` and `.env.*`
- [ ] Only `.example` files are committed
- [ ] No secrets in code comments
- [ ] No hardcoded API keys
- [ ] GitHub Secrets are configured
- [ ] AWS IAM roles follow least privilege
- [ ] reCAPTCHA keys are environment-specific

## 🔐 Best Practices

### 1. Use Environment Variables

```bash
# Good
export RECAPTCHA_SECRET=$(cat /secure/location/secret.txt)

# Bad - hardcoded in script
RECAPTCHA_SECRET="6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe"
```

### 2. Separate Secrets per Environment

Each environment should have its own secrets:
- Dev uses dev keys
- Test uses test keys
- Prod uses prod keys

### 3. Rotate Secrets Regularly

- Rotate AWS access keys every 90 days
- Rotate reCAPTCHA keys after exposure
- Update GitHub secrets when team members leave

### 4. Audit Access

```bash
# Check who has access to your AWS account
aws iam list-users

# Check CloudWatch logs for unusual activity
aws logs filter-log-events \
  --log-group-name /aws/lambda/dynamodb-cost-calculator-prod \
  --filter-pattern "ERROR"
```

## 📚 Additional Resources

- [Git Secrets](https://github.com/awslabs/git-secrets)
- [AWS Secrets Manager](https://aws.amazon.com/secrets-manager/)
- [GitHub Encrypted Secrets](https://docs.github.com/en/actions/security-guides/encrypted-secrets)
- [OWASP Secret Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

## 🆘 Contact

If you discover a security vulnerability:
1. **Do not** open a public GitHub issue
2. Email: akhil.kakar+security@gmail.com
3. Include details and steps to reproduce

---

**Remember: When in doubt, don't commit it!** 🔒