'use client';

import { useState, useRef, useCallback, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Link2, Check, AlertCircle, ExternalLink, RefreshCw, Upload, FileText, X, CheckCircle } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { SmallcaseConnect } from '@/components/brokers/smallcase-connect';
import { cn } from '@/lib/utils';
import { api } from '@/lib/api';

interface BrokerConfig {
  id: string;
  name: string;
  logo: string;
  description: string;
  features: string[];
  status: 'connected' | 'disconnected' | 'expired' | 'error';
  lastSync?: string;
  accountId?: string;
}

const defaultBrokers: BrokerConfig[] = [
  {
    id: 'zerodha',
    name: 'Zerodha',
    logo: 'Z',
    description: 'Sign in with Kite to sync your stocks and mutual funds',
    features: ['Stocks and mutual funds', 'Holdings sync', 'Daily sign-in'],
    status: 'disconnected',
  },
  {
    id: 'groww',
    name: 'Groww',
    logo: 'G',
    description: 'Connect via Groww API to sync your portfolio automatically',
    features: ['Portfolio sync', 'Holdings import', 'Real-time updates'],
    status: 'disconnected',
  },
];

export default function BrokersPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [connecting, setConnecting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'processing' | 'success' | 'error'>('idle');
  const [uploadMessage, setUploadMessage] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Fetch broker connections from API
  const { data: connections, isLoading } = useQuery({
    queryKey: ['broker-connections'],
    queryFn: async () => {
      const response = await api.brokers.list();
      return response.data;
    },
  });

  // Kite finishes the sign-in on its own site and sends the user back here
  // with a one-time request_token to exchange for a session.
  useEffect(() => {
    const requestToken = new URLSearchParams(window.location.search).get('request_token');
    if (!requestToken) return;

    (async () => {
      setConnecting('zerodha');
      try {
        await api.brokers.callback('zerodha', requestToken, '');
        queryClient.invalidateQueries({ queryKey: ['broker-connections'] });
        setError(null);
      } catch (err: any) {
        setError(
          err.response?.data?.detail || 'Could not finish connecting to Zerodha. Try again.'
        );
      } finally {
        setConnecting(null);
        // The token is single use; keep it out of the address bar and history.
        window.history.replaceState({}, '', window.location.pathname);
      }
    })();
  }, [queryClient]);

  // Build broker list with real connection status
  const brokerList = defaultBrokers.map(broker => {
    const connection = connections?.find((c: any) => c.broker_type === broker.id);
    if (connection?.is_connected) {
      // Zerodha sessions end at 6 AM IST every day and cannot be refreshed,
      // so an expired connection needs the user to sign in again.
      const expired =
        !!connection.expires_at && new Date(connection.expires_at).getTime() <= Date.now();
      return {
        ...broker,
        status: expired ? ('expired' as const) : ('connected' as const),
        accountId: connection.broker_user_id,
        lastSync: connection.connected_at,
      };
    }
    return broker;
  });

  // Connect mutation
  const connectMutation = useMutation({
    mutationFn: async (brokerId: string) => {
      if (brokerId === 'groww') {
        const response = await api.brokers.connect('groww');
        return response.data;
      }
      if (brokerId === 'zerodha') {
        const response = await api.brokers.connect(
          'zerodha',
          `${window.location.origin}/settings/brokers`
        );
        // Kite completes the sign-in on its own site and redirects back here
        // with a request_token, which the effect below exchanges for a session.
        window.location.href = response.data.auth_url;
        return response.data;
      }
      throw new Error('Unsupported broker');
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['broker-connections'] });
      setError(null);
    },
    onError: (err: any) => {
      setError(err.response?.data?.detail || err.message || 'Connection failed');
    },
  });

  // Disconnect mutation
  const disconnectMutation = useMutation({
    mutationFn: async (brokerId: string) => {
      await api.brokers.disconnect(brokerId);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['broker-connections'] });
      setError(null);
    },
    onError: (err: any) => {
      setError(err.response?.data?.detail || err.message || 'Disconnect failed');
    },
  });

  const handleConnect = async (brokerId: string) => {
    setConnecting(brokerId);
    setError(null);
    try {
      await connectMutation.mutateAsync(brokerId);
    } finally {
      setConnecting(null);
    }
  };

  const handleDisconnect = async (brokerId: string) => {
    setConnecting(brokerId);
    setError(null);
    try {
      await disconnectMutation.mutateAsync(brokerId);
    } finally {
      setConnecting(null);
    }
  };

  const handleSync = async (brokerId: string) => {
    setConnecting(brokerId);
    setError(null);
    try {
      // Get user's portfolio first
      const portfoliosResponse = await api.portfolios.list();
      const portfolios = portfoliosResponse.data;
      if (portfolios.length === 0) {
        setError('No portfolio found. Please create a portfolio first.');
        return;
      }
      // Sync to first portfolio
      await api.brokers.syncHoldings(brokerId, portfolios[0].id);
      queryClient.invalidateQueries({ queryKey: ['broker-connections'] });
      queryClient.invalidateQueries({ queryKey: ['portfolios'] });
      queryClient.invalidateQueries({ queryKey: ['portfolio-holdings'] });
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || 'Sync failed');
    } finally {
      setConnecting(null);
    }
  };

  // File upload handlers
  const parseCSV = (text: string) => {
    const lines = text.trim().split('\n');
    const headers = lines[0].split(',').map(h => h.trim().toLowerCase().replace(/['"]/g, ''));

    const holdings = [];
    for (let i = 1; i < lines.length; i++) {
      const values = lines[i].split(',').map(v => v.trim().replace(/['"]/g, ''));
      if (values.length < 2) continue;

      const row: Record<string, string> = {};
      headers.forEach((header, idx) => {
        row[header] = values[idx] || '';
      });

      // Map common CSV formats to our holding structure
      const symbol = row['symbol'] || row['trading symbol'] || row['scrip'] || row['stock symbol'] || values[0];
      const quantity = parseFloat(row['quantity'] || row['qty'] || row['shares'] || values[1]) || 0;
      const avgPrice = parseFloat(row['average price'] || row['avg price'] || row['avg. price'] || row['buy avg'] || row['average'] || values[2]) || 0;
      const currentPrice = parseFloat(row['current price'] || row['ltp'] || row['last price'] || row['market price'] || values[3]) || avgPrice * 1.1;

      if (symbol && quantity > 0) {
        const investedValue = quantity * avgPrice;
        const currentValue = quantity * currentPrice;
        holdings.push({
          id: `imported_${i}`,
          symbol: symbol.toUpperCase(),
          name: row['name'] || row['company name'] || row['scrip name'] || symbol,
          quantity,
          average_price: avgPrice,
          current_price: currentPrice,
          invested_value: investedValue,
          current_value: currentValue,
          unrealized_pnl: currentValue - investedValue,
          unrealized_pnl_percent: investedValue > 0 ? ((currentValue - investedValue) / investedValue) * 100 : 0,
          weight: 0.05, // Will be recalculated
          day_change: 0,
          day_change_percent: 0,
          is_ltcg_eligible: true,
          holding_days: 365,
        });
      }
    }
    return holdings;
  };

  const processFile = async (file: File) => {
    setUploadedFile(file);
    setUploadStatus('processing');
    setUploadMessage('Processing file...');

    try {
      const text = await file.text();
      const holdings = parseCSV(text);

      if (holdings.length === 0) {
        setUploadStatus('error');
        setUploadMessage('No valid holdings found in the file. Please check the format.');
        return;
      }

      // Calculate weights
      const totalValue = holdings.reduce((sum, h) => sum + h.current_value, 0);
      holdings.forEach(h => {
        h.weight = totalValue > 0 ? h.current_value / totalValue : 0;
      });

      // Save to localStorage
      localStorage.setItem('portfolio_holdings', JSON.stringify(holdings));
      localStorage.setItem('trades_executed', 'true');
      localStorage.setItem('last_execution_date', new Date().toISOString());

      setUploadStatus('success');
      setUploadMessage(`Successfully imported ${holdings.length} holdings!`);

      // Redirect to portfolio after 2 seconds
      setTimeout(() => {
        router.push('/portfolio');
      }, 2000);
    } catch (error) {
      setUploadStatus('error');
      setUploadMessage('Error processing file. Please ensure it is a valid CSV.');
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      processFile(file);
    }
  };

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file && (file.name.endsWith('.csv') || file.name.endsWith('.xlsx'))) {
      processFile(file);
    } else {
      setUploadStatus('error');
      setUploadMessage('Please upload a CSV or Excel file.');
    }
  }, []);

  const resetUpload = () => {
    setUploadedFile(null);
    setUploadStatus('idle');
    setUploadMessage('');
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <div className="space-y-6 animate-fade-in max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold">Broker Connections</h1>
        <p className="text-muted-foreground">
          Connect your brokerage accounts to sync portfolios and place trades
        </p>
      </div>

      {/* Info Banner */}
      <Card className="bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800">
        <CardContent className="p-4 flex items-start gap-3">
          <AlertCircle className="h-5 w-5 text-blue-500 flex-shrink-0 mt-0.5" />
          <div className="text-sm">
            <p className="font-medium text-blue-900 dark:text-blue-100">
              Secure Connection
            </p>
            <p className="text-blue-700 dark:text-blue-300">
              We use OAuth 2.0 for secure authentication. Your credentials are never stored
              on our servers. You can revoke access at any time from your broker's settings.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Error Display */}
      {error && (
        <Card className="bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800">
          <CardContent className="p-4 flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-500 flex-shrink-0 mt-0.5" />
            <div className="text-sm flex-1">
              <p className="font-medium text-red-900 dark:text-red-100">
                Connection Error
              </p>
              <p className="text-red-700 dark:text-red-300">{error}</p>
            </div>
            <button onClick={() => setError(null)} className="text-red-500 hover:text-red-700">
              <X className="h-4 w-4" />
            </button>
          </CardContent>
        </Card>
      )}

      {/* Broker List */}
      <div className="grid gap-4">
        {brokerList.map((broker) => (
          <Card key={broker.id}>
            <CardContent className="p-6">
              <div className="flex items-start gap-4">
                {/* Logo */}
                <div className="h-12 w-12 rounded-lg bg-primary/10 flex items-center justify-center flex-shrink-0">
                  <span className="text-xl font-bold text-primary">{broker.logo}</span>
                </div>

                {/* Info */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h3 className="font-semibold">{broker.name}</h3>
                    {broker.status === 'connected' && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400">
                        <Check className="h-3 w-3 mr-1" />
                        Connected
                      </span>
                    )}
                    {broker.status === 'expired' && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-400">
                        Session expired
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground mt-1">
                    {broker.description}
                  </p>
                  <div className="flex flex-wrap gap-2 mt-2">
                    {broker.features.map((feature) => (
                      <span
                        key={feature}
                        className="text-xs px-2 py-1 rounded bg-muted"
                      >
                        {feature}
                      </span>
                    ))}
                  </div>

                  {broker.status === 'connected' && (
                    <div className="mt-3 text-xs text-muted-foreground">
                      <p>Account ID: {broker.accountId}</p>
                      {broker.lastSync && (
                        <p>
                          Last synced:{' '}
                          {new Date(broker.lastSync).toLocaleString()}
                        </p>
                      )}
                    </div>
                  )}
                </div>

                {/* Actions */}
                <div className="flex flex-col gap-2">
                  {broker.status === 'expired' ? (
                    <Button
                      onClick={() => handleConnect(broker.id)}
                      disabled={connecting === broker.id}
                    >
                      Reconnect
                    </Button>
                  ) : broker.status === 'connected' ? (
                    <>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleSync(broker.id)}
                        disabled={connecting === broker.id}
                      >
                        <RefreshCw
                          className={cn(
                            'h-4 w-4 mr-2',
                            connecting === broker.id && 'animate-spin'
                          )}
                        />
                        Sync
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => handleDisconnect(broker.id)}
                        className="text-red-500 hover:text-red-600"
                      >
                        Disconnect
                      </Button>
                    </>
                  ) : (
                    <Button
                      onClick={() => handleConnect(broker.id)}
                      disabled={connecting === broker.id}
                    >
                      {connecting === broker.id ? (
                        <>
                          <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                          Connecting...
                        </>
                      ) : (
                        <>
                          <Link2 className="h-4 w-4 mr-2" />
                          Connect
                        </>
                      )}
                    </Button>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Smallcase Gateway - Multi-Broker OAuth */}
      <Card>
        <CardHeader>
          <CardTitle>Connect via Smallcase Gateway</CardTitle>
          <CardDescription>
            Securely connect any of 17+ supported Indian brokers with one click
          </CardDescription>
        </CardHeader>
        <CardContent>
          <SmallcaseConnect />
        </CardContent>
      </Card>

      {/* Manual Import */}
      <Card>
        <CardHeader>
          <CardTitle>Manual Import</CardTitle>
          <CardDescription>
            Don't see your broker? Import holdings manually via CSV
          </CardDescription>
        </CardHeader>
        <CardContent>
          {uploadStatus === 'success' ? (
            <div className="border-2 border-green-500 bg-green-50 dark:bg-green-900/20 rounded-lg p-8 text-center">
              <CheckCircle className="h-12 w-12 mx-auto text-green-500 mb-4" />
              <p className="font-medium text-green-800 dark:text-green-400">{uploadMessage}</p>
              <p className="text-sm text-muted-foreground mt-2">Redirecting to portfolio...</p>
            </div>
          ) : uploadStatus === 'processing' ? (
            <div className="border-2 border-dashed rounded-lg p-8 text-center">
              <RefreshCw className="h-12 w-12 mx-auto text-primary animate-spin mb-4" />
              <p className="font-medium">{uploadMessage}</p>
            </div>
          ) : uploadedFile && uploadStatus === 'error' ? (
            <div className="border-2 border-red-500 bg-red-50 dark:bg-red-900/20 rounded-lg p-8 text-center">
              <AlertCircle className="h-12 w-12 mx-auto text-red-500 mb-4" />
              <p className="font-medium text-red-800 dark:text-red-400">{uploadMessage}</p>
              <Button variant="outline" className="mt-4" onClick={resetUpload}>
                Try Again
              </Button>
            </div>
          ) : (
            <div
              className={cn(
                "border-2 border-dashed rounded-lg p-8 text-center transition-colors cursor-pointer",
                isDragging ? "border-primary bg-primary/5" : "hover:border-muted-foreground/50"
              )}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.xlsx"
                className="hidden"
                onChange={handleFileSelect}
              />
              <Upload className={cn(
                "h-12 w-12 mx-auto mb-4",
                isDragging ? "text-primary" : "text-muted-foreground"
              )} />
              <div className="text-muted-foreground">
                <p className={isDragging ? "text-primary font-medium" : ""}>
                  {isDragging ? "Drop your file here" : "Drag and drop your CSV/Excel file here, or click to browse"}
                </p>
                <p className="text-xs mt-2">
                  Supported formats: Zerodha Console export, Groww export, Generic CSV
                </p>
              </div>
              <Button variant="outline" className="mt-4" type="button">
                <FileText className="h-4 w-4 mr-2" />
                Select File
              </Button>
            </div>
          )}

          {/* CSV Format Help */}
          <div className="mt-4 p-4 bg-muted/50 rounded-lg">
            <p className="text-sm font-medium mb-2">Expected CSV Format:</p>
            <code className="text-xs block bg-background p-2 rounded border">
              Symbol,Quantity,Average Price,Current Price<br />
              RELIANCE,50,2400,2875<br />
              TCS,30,3200,3950
            </code>
          </div>
        </CardContent>
      </Card>

      {/* API Documentation Link */}
      <Card>
        <CardContent className="p-4">
          <a
            href="/docs/api"
            className="flex items-center justify-between text-sm hover:text-primary"
          >
            <div>
              <p className="font-medium">Developer API</p>
              <p className="text-muted-foreground">
                Build custom integrations with our API
              </p>
            </div>
            <ExternalLink className="h-4 w-4" />
          </a>
        </CardContent>
      </Card>
    </div>
  );
}
