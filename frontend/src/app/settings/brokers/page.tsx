'use client';

import { useState } from 'react';
import { Link2, Check, AlertCircle, ExternalLink, RefreshCw } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface BrokerConfig {
  id: string;
  name: string;
  logo: string;
  description: string;
  features: string[];
  status: 'connected' | 'disconnected' | 'error';
  lastSync?: string;
  accountId?: string;
}

const brokers: BrokerConfig[] = [
  {
    id: 'zerodha',
    name: 'Zerodha',
    logo: 'Z',
    description: 'Connect via Kite Connect API for real-time trading',
    features: ['Real-time portfolio sync', 'Direct order placement', 'Historical data access'],
    status: 'disconnected',
  },
  {
    id: 'groww',
    name: 'Groww',
    logo: 'G',
    description: 'Import holdings from your Groww account',
    features: ['Portfolio import', 'Holdings sync', 'Manual refresh'],
    status: 'disconnected',
  },
  {
    id: 'upstox',
    name: 'Upstox',
    logo: 'U',
    description: 'Connect via Upstox API for trading',
    features: ['Real-time portfolio sync', 'Direct order placement', 'Market data'],
    status: 'disconnected',
  },
  {
    id: 'angelone',
    name: 'Angel One',
    logo: 'A',
    description: 'Connect via SmartAPI for trading',
    features: ['Portfolio sync', 'Order placement', 'Historical data'],
    status: 'disconnected',
  },
];

export default function BrokersPage() {
  const [brokerList, setBrokerList] = useState(brokers);
  const [connecting, setConnecting] = useState<string | null>(null);

  const handleConnect = async (brokerId: string) => {
    setConnecting(brokerId);

    // Simulate connection process
    await new Promise(resolve => setTimeout(resolve, 2000));

    setBrokerList(prev =>
      prev.map(b =>
        b.id === brokerId
          ? {
              ...b,
              status: 'connected' as const,
              lastSync: new Date().toISOString(),
              accountId: 'DEMO' + Math.random().toString(36).substring(2, 8).toUpperCase(),
            }
          : b
      )
    );
    setConnecting(null);
  };

  const handleDisconnect = (brokerId: string) => {
    setBrokerList(prev =>
      prev.map(b =>
        b.id === brokerId
          ? { ...b, status: 'disconnected' as const, lastSync: undefined, accountId: undefined }
          : b
      )
    );
  };

  const handleSync = async (brokerId: string) => {
    setConnecting(brokerId);
    await new Promise(resolve => setTimeout(resolve, 1500));
    setBrokerList(prev =>
      prev.map(b =>
        b.id === brokerId ? { ...b, lastSync: new Date().toISOString() } : b
      )
    );
    setConnecting(null);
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
                  {broker.status === 'connected' ? (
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

      {/* Manual Import */}
      <Card>
        <CardHeader>
          <CardTitle>Manual Import</CardTitle>
          <CardDescription>
            Don't see your broker? Import holdings manually via CSV
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="border-2 border-dashed rounded-lg p-8 text-center">
            <input
              type="file"
              accept=".csv,.xlsx"
              className="hidden"
              id="file-upload"
            />
            <label
              htmlFor="file-upload"
              className="cursor-pointer"
            >
              <div className="text-muted-foreground">
                <p>Drag and drop your CSV/Excel file here, or click to browse</p>
                <p className="text-xs mt-2">
                  Supported formats: Zerodha Console export, Groww export, Generic CSV
                </p>
              </div>
              <Button variant="outline" className="mt-4">
                Upload File
              </Button>
            </label>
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
