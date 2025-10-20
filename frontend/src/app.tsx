import { useState, useEffect } from 'react';
import { Calculator, AlertCircle, TrendingUp, DollarSign } from 'lucide-react';

const AWS_REGIONS = [
  { value: 'US East (Ohio)', label: 'US East (Ohio)' },
  { value: 'US East (N. Virginia)', label: 'US East (N. Virginia)' },
  { value: 'US West (N. California)', label: 'US West (N. California)' },
  { value: 'US West (Oregon)', label: 'US West (Oregon)' },
  { value: 'Africa (Cape Town)', label: 'Africa (Cape Town)' },
  { value: 'Asia Pacific (Hong Kong)', label: 'Asia Pacific (Hong Kong)' },
  { value: 'Asia Pacific (Mumbai)', label: 'Asia Pacific (Mumbai)' },
  { value: 'Asia Pacific (Osaka)', label: 'Asia Pacific (Osaka)' },
  { value: 'Asia Pacific (Seoul)', label: 'Asia Pacific (Seoul)' },
  { value: 'Asia Pacific (Singapore)', label: 'Asia Pacific (Singapore)' },
  { value: 'Asia Pacific (Sydney)', label: 'Asia Pacific (Sydney)' },
  { value: 'Asia Pacific (Tokyo)', label: 'Asia Pacific (Tokyo)' },
  { value: 'Asia Pacific (Melbourne)', label: 'Asia Pacific (Melbourne)' },
  { value: 'Canada (Central)', label: 'Canada (Central)' },
  { value: 'Europe (Frankfurt)', label: 'Europe (Frankfurt)' },
  { value: 'Europe (Ireland)', label: 'Europe (Ireland)' },
  { value: 'Europe (London)', label: 'Europe (London)' },
  { value: 'Europe (Milan)', label: 'Europe (Milan)' },
  { value: 'Europe (Paris)', label: 'Europe (Paris)' },
  { value: 'Europe (Stockholm)', label: 'Europe (Stockholm)' },
  { value: 'Middle East (Bahrain)', label: 'Middle East (Bahrain)' },
  { value: 'South America (São Paulo)', label: 'South America (São Paulo)' }
];

interface CalculationResult {
  provisioned: {
    totalMonthlyCostUSD: number;
    readCost: number;
    writeCost: number;
    usagetypes: {
      read: string;
      write: string;
    };
  };
  ondemand: {
    totalMonthlyCostUSD: number;
    readCost: number;
    writeCost: number;
    usagetypes: {
      read: string;
      write: string;
    };
  };
  percentageDifference: number;
  region: string;
}

export default function App() {
  const [region, setRegion] = useState('Asia Pacific (Sydney)');
  const [reads, setReads] = useState('100');
  const [writes, setWrites] = useState('50');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<CalculationResult | null>(null);
  const [error, setError] = useState('');
  const [showDisclaimer, setShowDisclaimer] = useState(true);

  useEffect(() => {
    // Skip reCAPTCHA loading in development mode
    if (import.meta.env.DEV) {
      return;
    }

    // Load reCAPTCHA script dynamically for production
    const siteKey = import.meta.env.VITE_RECAPTCHA_SITE_KEY;
    if (siteKey && !window.grecaptcha) {
      try {
        const script = document.createElement('script');
        script.src = `https://www.google.com/recaptcha/api.js?render=${siteKey}`;
        script.async = true;
        script.defer = true;
        script.onerror = () => {
          console.warn('Failed to load reCAPTCHA script - continuing without reCAPTCHA');
          // Set a flag to indicate reCAPTCHA failed to load
          window.recaptchaFailed = true;
        };
        document.head.appendChild(script);
      } catch (error) {
        console.warn('Error loading reCAPTCHA script:', error);
        window.recaptchaFailed = true;
      }
    }
  }, []);

  const handleCalculate = async () => {
    setError('');
    setResults(null);

    if (!reads || !writes || parseFloat(reads) < 0 || parseFloat(writes) < 0) {
      setError('Please enter valid positive numbers for reads and writes');
      return;
    }

    setLoading(true);

    try {
      // Get reCAPTCHA token
      const recaptchaToken = await getRecaptchaToken();

      const apiUrl = import.meta.env.VITE_API_URL || '/api/calculate';

      const response = await fetch(apiUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          region,
          reads: parseFloat(reads),
          writes: parseFloat(writes),
          recaptchaToken
        }),
      });

      if (!response.ok) {
        // Check if response is HTML (error page) instead of JSON
        const contentType = response.headers.get('content-type');
        if (contentType && contentType.includes('text/html')) {
          throw new Error('API server is not running. Please start the mock API server with: npm run mock-api');
        }

        try {
          const errorData = await response.json();
          throw new Error(errorData.error || 'Failed to calculate costs');
        } catch (parseError) {
          throw new Error('Failed to parse error response from server');
        }
      }

      const data = await response.json();
      setResults(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  const getRecaptchaToken = async (): Promise<string> => {
    return new Promise((resolve) => {
      // Skip reCAPTCHA in development mode
      if (import.meta.env.DEV) {
        resolve('development-token');
        return;
      }

      // Check if reCAPTCHA failed to load
      if (window.recaptchaFailed) {
        console.warn('reCAPTCHA failed to load, using fallback token');
        resolve('fallback-token');
        return;
      }

      // In production, use actual reCAPTCHA
      if (window.grecaptcha && window.grecaptcha.ready) {
        window.grecaptcha.ready(() => {
          window.grecaptcha.execute(import.meta.env.VITE_RECAPTCHA_SITE_KEY, { action: 'calculate' })
            .then((token: string) => resolve(token))
            .catch((error: any) => {
              console.warn('reCAPTCHA execution failed:', error);
              resolve('fallback-token');
            });
        });
      } else {
        // Fallback for development or if reCAPTCHA not loaded
        console.warn('reCAPTCHA not available, using fallback token');
        resolve('fallback-token');
      }
    });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-slate-100 py-12 px-4">
      <div className="max-w-5xl mx-auto">
        <div className="text-center mb-12">
          <div className="flex items-center justify-center mb-4">
            <Calculator className="w-12 h-12 text-blue-600" />
          </div>
          <h1 className="text-4xl font-bold text-slate-900 mb-3">
            DynamoDB Cost Comparator
          </h1>
          <p className="text-lg text-slate-600">
            Compare Provisioned vs On-Demand monthly costs across AWS regions
          </p>
        </div>

        {showDisclaimer && (
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-6 mb-8 shadow-sm">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-amber-600 mt-0.5 flex-shrink-0" />
              <div className="flex-1">
                <h3 className="font-semibold text-amber-900 mb-2">Important Disclaimers</h3>
                <ul className="text-sm text-amber-800 space-y-1.5">
                  <li>• Storage costs excluded (assumed equal in both modes, omitted for simplicity)</li>
                  <li>• Other factors not included: peak read/write patterns, reserved capacity, strong consistency nuances</li>
                  <li>• For detailed estimates, use the <a href="https://calculator.aws/#/createCalculator/DynamoDB" target="_blank" rel="noopener noreferrer" className="underline hover:text-amber-900 font-medium">AWS Pricing Calculator</a></li>
                </ul>
                <button
                  onClick={() => setShowDisclaimer(false)}
                  className="mt-3 text-xs text-amber-700 hover:text-amber-900 font-medium"
                >
                  Dismiss
                </button>
              </div>
            </div>
          </div>
        )}

        <div className="bg-white rounded-2xl shadow-lg p-8 mb-8">
          <h2 className="text-2xl font-semibold text-slate-900 mb-6">Calculate Costs</h2>

          <div className="space-y-6">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-2">
                AWS Region
              </label>
              <select
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                className="w-full px-4 py-3 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all"
              >
                {AWS_REGIONS.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid md:grid-cols-2 gap-6">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-2">
                  Reads per second
                </label>
                <input
                  type="number"
                  value={reads}
                  onChange={(e) => setReads(e.target.value)}
                  min="0"
                  step="1"
                  className="w-full px-4 py-3 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all"
                  placeholder="e.g., 100"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-slate-700 mb-2">
                  Writes per second
                </label>
                <input
                  type="number"
                  value={writes}
                  onChange={(e) => setWrites(e.target.value)}
                  min="0"
                  step="1"
                  className="w-full px-4 py-3 border border-slate-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all"
                  placeholder="e.g., 50"
                />
              </div>
            </div>

            {error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
                {error}
              </div>
            )}

            <button
              onClick={handleCalculate}
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-slate-400 text-white font-semibold py-3 px-6 rounded-lg transition-all duration-200 shadow-md hover:shadow-lg disabled:cursor-not-allowed flex items-center justify-center gap-2"
            >
              {loading ? (
                <>
                  <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                  Calculating...
                </>
              ) : (
                <>
                  <Calculator className="w-5 h-5" />
                  Calculate Costs
                </>
              )}
            </button>
          </div>
        </div>

        {results && (
          <div className="space-y-6">
            <div className="grid md:grid-cols-2 gap-6">
              <div className="bg-white rounded-2xl shadow-lg p-6 border-2 border-blue-100">
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center">
                    <DollarSign className="w-6 h-6 text-blue-600" />
                  </div>
                  <h3 className="text-xl font-semibold text-slate-900">Provisioned</h3>
                </div>
                <div className="space-y-3">
                  <div className="text-3xl font-bold text-blue-600">
                    ${results.provisioned.totalMonthlyCostUSD.toFixed(2)}
                    <span className="text-sm font-normal text-slate-500 ml-2">/month</span>
                  </div>
                  <div className="pt-3 border-t border-slate-200 space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-slate-600">Read costs:</span>
                      <span className="font-medium text-slate-900">${results.provisioned.readCost.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-600">Write costs:</span>
                      <span className="font-medium text-slate-900">${results.provisioned.writeCost.toFixed(2)}</span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="bg-white rounded-2xl shadow-lg p-6 border-2 border-emerald-100">
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-12 h-12 bg-emerald-100 rounded-lg flex items-center justify-center">
                    <DollarSign className="w-6 h-6 text-emerald-600" />
                  </div>
                  <h3 className="text-xl font-semibold text-slate-900">On-Demand</h3>
                </div>
                <div className="space-y-3">
                  <div className="text-3xl font-bold text-emerald-600">
                    ${results.ondemand.totalMonthlyCostUSD.toFixed(2)}
                    <span className="text-sm font-normal text-slate-500 ml-2">/month</span>
                  </div>
                  <div className="pt-3 border-t border-slate-200 space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-slate-600">Read costs:</span>
                      <span className="font-medium text-slate-900">${results.ondemand.readCost.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-600">Write costs:</span>
                      <span className="font-medium text-slate-900">${results.ondemand.writeCost.toFixed(2)}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="bg-white rounded-2xl shadow-lg p-6">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center">
                  <TrendingUp className="w-6 h-6 text-purple-600" />
                </div>
                <h3 className="text-xl font-semibold text-slate-900">Cost Comparison</h3>
              </div>

              <div className="space-y-4">
                <div>
                  <div className="flex justify-between items-baseline mb-2">
                    <span className="text-sm font-medium text-slate-700">Price Difference</span>
                    <span className={`text-2xl font-bold ${results.percentageDifference > 0 ? 'text-red-600' : 'text-green-600'}`}>
                      {results.percentageDifference > 0 ? '+' : ''}{results.percentageDifference}%
                    </span>
                  </div>
                  <div className="h-3 bg-slate-200 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-500 ${results.percentageDifference > 0 ? 'bg-red-500' : 'bg-green-500'}`}
                      style={{ width: `${Math.min(Math.abs(results.percentageDifference), 100)}%` }}
                    />
                  </div>
                </div>

                <p className="text-sm text-slate-600 bg-slate-50 p-4 rounded-lg">
                  {results.percentageDifference > 0 ? (
                    <>On-Demand is <strong>{results.percentageDifference}% more expensive</strong> than Provisioned for your usage pattern in {results.region}.</>
                  ) : (
                    <>On-Demand is <strong>{Math.abs(results.percentageDifference)}% cheaper</strong> than Provisioned for your usage pattern in {results.region}.</>
                  )}
                </p>
              </div>
            </div>
          </div>
        )}

        <div className="mt-8 text-center">
          <div className="bg-slate-800 rounded-xl p-6 text-white shadow-lg">
            <p className="text-sm mb-3">
              This is the production-ready application with reCAPTCHA protection,
              real-time AWS pricing discovery, and comprehensive security features.
            </p>
            <a
              href="https://github.com/akhilkakar/dynamodb-cost-comparator"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 bg-white text-slate-900 font-semibold px-6 py-2.5 rounded-lg hover:bg-slate-100 transition-all duration-200 shadow-md hover:shadow-lg"
            >
              <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                <path fillRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.531 1.032 1.531 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" clipRule="evenodd"/>
              </svg>
              View Complete Implementation on GitHub
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}

declare global {
  interface Window {
    grecaptcha: any;
    recaptchaFailed?: boolean;
  }
}
