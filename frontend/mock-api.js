import express from 'express';
import cors from 'cors';

const app = express();
const PORT = 3000;

// Middleware
app.use(cors());
app.use(express.json());

// Mock pricing data for different regions
const mockPricingData = {
  'Asia Pacific (Sydney)': {
    provisioned: { read: 0.00013, write: 0.00065 },
    ondemand: { read: 0.00025, write: 0.00125 }
  },
  'US East (N. Virginia)': {
    provisioned: { read: 0.00013, write: 0.00065 },
    ondemand: { read: 0.00025, write: 0.00125 }
  },
  'US West (Oregon)': {
    provisioned: { read: 0.00013, write: 0.00065 },
    ondemand: { read: 0.00025, write: 0.00125 }
  }
};

// Calculate costs
function calculateCosts(region, reads, writes) {
  const pricing = mockPricingData[region] || mockPricingData['US East (N. Virginia)'];

  // Calculate monthly costs (assuming 30 days, 24 hours, 3600 seconds)
  const hoursPerMonth = 30 * 24;
  const secondsPerMonth = hoursPerMonth * 3600;

  // Provisioned costs (per hour)
  const provisionedReadCost = reads * pricing.provisioned.read * hoursPerMonth;
  const provisionedWriteCost = writes * pricing.provisioned.write * hoursPerMonth;
  const provisionedTotal = provisionedReadCost + provisionedWriteCost;

  // On-demand costs (per request)
  const ondemandReadCost = reads * pricing.ondemand.read * secondsPerMonth;
  const ondemandWriteCost = writes * pricing.ondemand.write * secondsPerMonth;
  const ondemandTotal = ondemandReadCost + ondemandWriteCost;

  // Calculate percentage difference
  const percentageDifference = ((ondemandTotal - provisionedTotal) / provisionedTotal) * 100;

  return {
    provisioned: {
      totalMonthlyCostUSD: provisionedTotal,
      readCost: provisionedReadCost,
      writeCost: provisionedWriteCost,
      usagetypes: {
        read: 'DynamoDB-ReadCapacityUnit-HRS',
        write: 'DynamoDB-WriteCapacityUnit-HRS'
      }
    },
    ondemand: {
      totalMonthlyCostUSD: ondemandTotal,
      readCost: ondemandReadCost,
      writeCost: ondemandWriteCost,
      usagetypes: {
        read: 'DynamoDB-ReadRequestUnits',
        write: 'DynamoDB-WriteRequestUnits'
      }
    },
    percentageDifference: percentageDifference,
    region: region
  };
}

// API endpoint
app.post('/api/calculate', (req, res) => {
  try {
    const { region, reads, writes, recaptchaToken } = req.body;

    console.log('Received request:', { region, reads, writes });

    // Basic validation
    if (!region || reads === undefined || writes === undefined) {
      return res.status(400).json({ error: 'Missing required fields' });
    }

    if (reads < 0 || writes < 0) {
      return res.status(400).json({ error: 'Reads and writes must be non-negative' });
    }

    // Calculate costs
    const result = calculateCosts(region, reads, writes);

    // Add a small delay to simulate real API
    setTimeout(() => {
      res.json(result);
    }, 500);

  } catch (error) {
    console.error('Error calculating costs:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Health check endpoint
app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', message: 'Mock API server is running' });
});

app.listen(PORT, () => {
  console.log(`🚀 Mock API server running at http://localhost:${PORT}`);
  console.log(`📊 Health check: http://localhost:${PORT}/api/health`);
  console.log(`💰 Calculate endpoint: http://localhost:${PORT}/api/calculate`);
});
