# DynamoDB Cost Comparator

A production-ready application to compare AWS DynamoDB Provisioned vs On-Demand monthly costs across regions with robust security, observability, and CI/CD.

![License](https://img.shields.io/badge/license-MIT-blue.svg)
![AWS](https://img.shields.io/badge/AWS-CloudFormation-orange.svg)
![React](https://img.shields.io/badge/React-18-blue.svg)
![Python](https://img.shields.io/badge/Python-3.12-green.svg)

## 🌟 Features

- **Modern React UI** with TypeScript and Tailwind CSS
- **Real-time AWS Pricing Discovery** using AWS Price List Query API
- **Bot Protection** with Google reCAPTCHA v3
- **Enterprise Security**: CloudFront + WAF with rate limiting and bot mitigation
- **Full Observability**: CloudWatch dashboards with metrics by country
- **Multi-Environment**: dev, test, prod with automated CI/CD
- **One-Click Deployment** via CloudFormation and deployment scripts

## 🏗️ Architecture

```mermaid
flowchart TB
    User[User Browser] -->|HTTPS| CF[CloudFront + WAF]
    CF -->|Static Assets| S3[S3 Bucket]
    CF -->|/api/*| APIGW[API Gateway]
    APIGW --> Lambda[Lambda Python 3.12]
    Lambda -->|Query Pricing| Pricing[AWS Pricing API]
    Lambda --> CW[CloudWatch Logs/Metrics]
    CF -->|Viewer-Country Header| APIGW
    
    WAF -->|Rate Limiting| CF
    WAF -->|Bot Protection| CF
```

## 📋 Prerequisites

- **AWS Account** with appropriate permissions
- **AWS CLI** v2 configured with credentials
- **Node.js** 18+ and npm
- **Python** 3.12+
- **Git** and GitHub account
- **Google reCAPTCHA** keys (v3 or v2 invisible)
  - Get keys at: https://www.google.com/recaptcha/admin

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/akhilkakar/dynamodb-cost-comparator.git
cd dynamodb-cost-comparator
```

### 2. Set Up reCAPTCHA

1. Visit https://www.google.com/recaptcha/admin
2. Register a new site with reCAPTCHA v3
3. Add your domains (dev, test, prod)
4. Save the **Site Key** and **Secret Key**

### 3. Configure Parameters

**⚠️ SECURITY: Never commit actual parameter files with secrets!**

Edit parameter files for each environment:

```bash
# Copy example files (these are safe templates)
cp infra/parameters/dev.json.example infra/parameters/dev.json
cp infra/parameters/test.json.example infra/parameters/test.json
cp infra/parameters/prod.json.example infra/parameters/prod.json

# Edit with your actual values (these files are git-ignored)
nano infra/parameters/dev.json
```

**Note:** The actual `*.json` files are excluded from Git via `.gitignore` to protect your secrets. Only commit the `.example` files.

See [SECURITY.md](SECURITY.md) for detailed security guidelines.

### 4. One-Click Deploy

```bash
# Make scripts executable
chmod +x scripts/*.sh

# Deploy to environment
./scripts/deploy.sh
# Follow prompts to select environment and AWS profile
```

The deployment script will:
1. Package the Lambda function
2. Build the React frontend
3. Deploy CloudFormation stack
4. Upload static assets to S3
5. Invalidate CloudFront cache
6. Output the frontend and API URLs

## 🔧 Local Development

### Frontend Development

#### Option 1: Frontend Only (for production-like testing)
```bash
cd frontend
npm install
npm run dev
```

#### Option 2: Full Development Setup (Frontend + Mock API)
```bash
cd frontend
npm install
npm run start  # This starts both the mock API server and frontend
```

The frontend will be available at `http://localhost:5173` and the mock API at `http://localhost:3000`

**Note**: For local development with cost calculations, use Option 2 to start both servers. The mock API provides realistic pricing data for testing.

### Backend Development

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Run tests
pytest src/tests/
```

## 📁 Repository Structure

```
dynamodb-cost-comparator/
├── README.md
├── LICENSE
├── SECURITY.md
├── Makefile
├── .gitignore
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   ├── mock-api.js
│   ├── index.html
│   ├── public/
│   └── src/
│       ├── app.tsx
│       ├── main.tsx
│       ├── vite-env.d.ts
│       ├── components/
│       ├── hooks/
│       ├── styles/
│       │   └── index.css
│       └── tests/
│           └── setup.js
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   └── src/
│       ├── cost_calculator.py
│       ├── pricing_discovery.py
│       ├── recaptcha.py
│       └── tests/
│           ├── __init__.py
│           └── test_lambda_unit.py
├── infra/
│   ├── templates/
│   │   ├── main.yml
│   │   └── waf.yml
│   └── parameters/
│       ├── dev.json.example
│       ├── test.json.example
│       └── prod.json.example
└── scripts/
    ├── deploy.sh
    ├── deploy-frontend-only.sh
    ├── package_lambda.sh
    ├── invalidate.sh
    ├── cleanup.sh
    ├── check-secrets.sh
    └── pre-commit.sh
```

## 🌍 Adding New Regions

To add support for additional AWS regions:

1. **Update frontend dropdown** in `frontend/src/App.tsx`:

```typescript
const AWS_REGIONS = [
  // ... existing regions
  { value: 'Asia Pacific (Jakarta)', label: 'Asia Pacific (Jakarta)' },
];
```

2. **No backend changes needed** - pricing discovery automatically handles new regions!

## 📊 Observability

### CloudWatch Dashboard

Access at: AWS Console → CloudWatch → Dashboards → `DDBCostCalc-{env}`

**Metrics tracked:**
- API requests per hour/day
- Lambda invocations and errors
- Request duration (p50, p95, p99)
- Top countries by request volume
- WAF blocked requests

## 🔐 Security Features

- CloudFront + WAF with rate limiting
- reCAPTCHA v3 bot protection
- Security headers (CSP, HSTS, etc.)
- Least-privilege IAM roles
- Encrypted storage and logs

## 📝 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Design inspiration from [akhilkakar.com](https://akhilkakar.com)
- AWS SDK and Boto3 documentation
- React and TypeScript communities

---
