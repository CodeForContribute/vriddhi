'use client';

import { useState, useEffect, useCallback } from 'react';
import { CheckCircle, Loader2, AlertCircle, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { api } from '@/lib/api';

interface Broker {
  key: string;
  name: string;
}

interface SmallcaseConfig {
  gateway: string;
  sdk_url: string;
  supported_brokers: Record<string, string>;
  callback_url: string;
}

interface ConnectedBroker {
  broker: string;
  broker_user_id: string;
  is_active: boolean;
}

declare global {
  interface Window {
    scDK: any;
  }
}

export function SmallcaseConnect() {
  const [config, setConfig] = useState<SmallcaseConfig | null>(null);
  const [connectedBrokers, setConnectedBrokers] = useState<ConnectedBroker[]>([]);
  const [loading, setLoading] = useState(true);
  const [connecting, setConnecting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sdkLoaded, setSdkLoaded] = useState(false);
  const [gatewayInstance, setGatewayInstance] = useState<any>(null);

  // Load SDK config
  useEffect(() => {
    const loadConfig = async () => {
      try {
        const response = await api.get('/brokers/smallcase/config');
        setConfig(response.data);

        // Also fetch current connections
        const connections = await api.get('/brokers/');
        setConnectedBrokers(
          connections.data
            .filter((c: any) => c.is_connected)
            .map((c: any) => ({
              broker: c.broker_type,
              broker_user_id: c.broker_user_id,
              is_active: c.is_connected,
            }))
        );
      } catch (err: any) {
        if (err.response?.status === 503) {
          setError('Smallcase Gateway is not configured. Please use manual broker connection.');
        } else {
          setError('Failed to load broker configuration');
        }
      } finally {
        setLoading(false);
      }
    };

    loadConfig();
  }, []);

  // Load Smallcase SDK
  useEffect(() => {
    if (!config?.sdk_url) return;

    // Check if already loaded
    if (window.scDK) {
      setSdkLoaded(true);
      return;
    }

    const script = document.createElement('script');
    script.src = config.sdk_url;
    script.async = true;
    script.onload = () => setSdkLoaded(true);
    script.onerror = () => setError('Failed to load Smallcase SDK');
    document.body.appendChild(script);

    return () => {
      document.body.removeChild(script);
    };
  }, [config?.sdk_url]);

  // Initialize Gateway instance
  useEffect(() => {
    if (!sdkLoaded || !config || gatewayInstance) return;

    try {
      const instance = new window.scDK({
        gateway: config.gateway,
        smallcaseAuthToken: null, // Will be set per-transaction
        config: {
          amo: true,
        },
      });
      setGatewayInstance(instance);
    } catch (err) {
      console.error('Failed to initialize Smallcase SDK:', err);
      setError('Failed to initialize broker connection SDK');
    }
  }, [sdkLoaded, config, gatewayInstance]);

  const handleConnect = useCallback(
    async (brokerKey: string) => {
      if (!gatewayInstance) {
        setError('SDK not initialized');
        return;
      }

      setConnecting(brokerKey);
      setError(null);

      try {
        // Step 1: Create transaction on backend
        const txnResponse = await api.post('/brokers/smallcase/connect', null, {
          params: { broker: brokerKey },
        });
        const { transaction_id } = txnResponse.data;

        // Step 2: Trigger SDK transaction
        const result = await gatewayInstance.triggerTransaction({
          transactionId: transaction_id,
        });

        // Step 3: Send callback to backend
        await api.post('/brokers/smallcase/callback', {
          smallcase_auth_token: result.smallcaseAuthToken,
          smallcase_auth_id: result.smallcaseAuthId,
          broker: result.broker || brokerKey,
        });

        // Update connected brokers list
        setConnectedBrokers((prev) => [
          ...prev.filter((b) => b.broker !== brokerKey),
          {
            broker: result.broker || brokerKey,
            broker_user_id: result.smallcaseAuthId,
            is_active: true,
          },
        ]);
      } catch (err: any) {
        console.error('Connection failed:', err);
        if (err.message?.includes('cancelled') || err.message?.includes('closed')) {
          // User cancelled - not an error
        } else {
          setError(err.response?.data?.detail || err.message || 'Connection failed');
        }
      } finally {
        setConnecting(null);
      }
    },
    [gatewayInstance]
  );

  const handleImportHoldings = useCallback(
    async (brokerKey: string) => {
      if (!gatewayInstance) {
        setError('SDK not initialized');
        return;
      }

      setConnecting(brokerKey);
      setError(null);

      try {
        // Create holdings import transaction
        const txnResponse = await api.post('/brokers/smallcase/holdings-import', null, {
          params: { broker: brokerKey },
        });
        const { transaction_id } = txnResponse.data;

        // Trigger SDK
        await gatewayInstance.triggerTransaction({
          transactionId: transaction_id,
        });

        // Fetch holdings
        const holdings = await api.get(`/brokers/smallcase/${brokerKey}/holdings`);
        console.log('Holdings imported:', holdings.data);

        // Show success (could trigger a toast/notification here)
        alert(`Imported ${holdings.data.securities?.length || 0} holdings from ${brokerKey}`);
      } catch (err: any) {
        console.error('Import failed:', err);
        setError(err.response?.data?.detail || err.message || 'Import failed');
      } finally {
        setConnecting(null);
      }
    },
    [gatewayInstance]
  );

  const isConnected = (brokerKey: string) => {
    return connectedBrokers.some((b) => b.broker === brokerKey && b.is_active);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (error && !config) {
    return (
      <Card className="border-destructive/50">
        <CardContent className="pt-6">
          <div className="flex items-center gap-2 text-destructive">
            <AlertCircle className="h-5 w-5" />
            <p>{error}</p>
          </div>
        </CardContent>
      </Card>
    );
  }

  const brokers = config?.supported_brokers
    ? Object.entries(config.supported_brokers).map(([key, name]) => ({ key, name }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold">Connect Your Broker</h2>
        <p className="text-sm text-muted-foreground">
          Securely connect your broker account to automatically sync your portfolio holdings.
        </p>
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 rounded-lg bg-destructive/10 text-destructive text-sm">
          <AlertCircle className="h-4 w-4" />
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {brokers.map((broker) => {
          const connected = isConnected(broker.key);
          const isConnecting = connecting === broker.key;

          return (
            <Card
              key={broker.key}
              className={connected ? 'border-green-500/50 bg-green-500/5' : ''}
            >
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">{broker.name}</CardTitle>
                  {connected && <CheckCircle className="h-5 w-5 text-green-500" />}
                </div>
                <CardDescription className="text-xs">
                  {connected ? 'Connected' : 'Not connected'}
                </CardDescription>
              </CardHeader>
              <CardContent>
                {connected ? (
                  <div className="space-y-2">
                    <Button
                      variant="outline"
                      size="sm"
                      className="w-full"
                      onClick={() => handleImportHoldings(broker.key)}
                      disabled={isConnecting}
                    >
                      {isConnecting ? (
                        <>
                          <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                          Importing...
                        </>
                      ) : (
                        'Sync Holdings'
                      )}
                    </Button>
                  </div>
                ) : (
                  <Button
                    size="sm"
                    className="w-full"
                    onClick={() => handleConnect(broker.key)}
                    disabled={isConnecting || !sdkLoaded}
                  >
                    {isConnecting ? (
                      <>
                        <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        Connecting...
                      </>
                    ) : (
                      <>
                        <ExternalLink className="h-4 w-4 mr-2" />
                        Connect
                      </>
                    )}
                  </Button>
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>

      {!sdkLoaded && config && (
        <p className="text-xs text-muted-foreground text-center">
          Loading broker connection SDK...
        </p>
      )}

      <div className="text-xs text-muted-foreground">
        <p>
          Powered by{' '}
          <a
            href="https://gateway.smallcase.com"
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary hover:underline"
          >
            Smallcase Gateway
          </a>
          . Your credentials are never stored on our servers.
        </p>
      </div>
    </div>
  );
}
