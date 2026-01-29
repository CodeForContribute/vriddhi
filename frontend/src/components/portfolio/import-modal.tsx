'use client';

import { useState, useRef, useCallback } from 'react';
import { useMutation } from '@tanstack/react-query';
import {
  Upload,
  FileSpreadsheet,
  AlertCircle,
  CheckCircle,
  X,
  Loader2,
  AlertTriangle,
  Download,
  ChevronRight,
  ChevronLeft,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { cn, formatCurrency } from '@/lib/utils';
import { api } from '@/lib/api';

// Types
interface ImportedHolding {
  symbol: string;
  quantity: string;
  average_price: string;
  isin?: string;
  exchange: string;
  name?: string;
  purchase_date?: string;
  current_price?: string;
  row_number: number;
  status: 'valid' | 'duplicate' | 'invalid' | 'warning';
  errors: string[];
  warnings: string[];
  hash_key: string;
}

interface ImportPreviewResponse {
  broker_format: string;
  total_rows: number;
  valid_count: number;
  duplicate_count: number;
  invalid_count: number;
  warning_count: number;
  has_errors: boolean;
  has_warnings: boolean;
  errors: string[];
  holdings: ImportedHolding[];
}

interface ImportConfirmResponse {
  portfolio_id: string;
  total_imported: number;
  total_updated: number;
  total_skipped: number;
  total_errors: number;
  results: Array<{
    symbol: string;
    status: string;
    holding_id?: string;
    tax_lot_id?: string;
    message?: string;
  }>;
  errors: string[];
}

interface BrokerFormat {
  id: string;
  name: string;
  description: string;
  file_types: string[];
  sample_columns: string[];
}

const BROKER_FORMATS: BrokerFormat[] = [
  {
    id: 'auto_detect',
    name: 'Auto Detect',
    description: 'Automatically detect broker format',
    file_types: ['.csv', '.xlsx'],
    sample_columns: [],
  },
  {
    id: 'zerodha',
    name: 'Zerodha',
    description: 'Zerodha Console holdings export',
    file_types: ['.csv'],
    sample_columns: ['Instrument', 'Qty.', 'Avg. cost', 'LTP'],
  },
  {
    id: 'groww',
    name: 'Groww',
    description: 'Groww holdings export',
    file_types: ['.csv'],
    sample_columns: ['Stock Symbol', 'Quantity', 'Avg Price', 'Current Price'],
  },
  {
    id: 'upstox',
    name: 'Upstox',
    description: 'Upstox holdings export',
    file_types: ['.csv'],
    sample_columns: ['Trading Symbol', 'Quantity', 'Average Price', 'Last Price'],
  },
  {
    id: 'angel_one',
    name: 'Angel One',
    description: 'Angel One holdings export',
    file_types: ['.csv'],
    sample_columns: ['Symbol', 'Qty', 'Avg Price', 'CMP'],
  },
  {
    id: 'icici_direct',
    name: 'ICICI Direct',
    description: 'ICICI Direct holdings export',
    file_types: ['.csv', '.xlsx'],
    sample_columns: ['Stock Name', 'Qty', 'Avg Buy Price', 'Current Price'],
  },
  {
    id: 'generic',
    name: 'Generic CSV',
    description: 'Standard format with symbol, quantity, price',
    file_types: ['.csv', '.xlsx'],
    sample_columns: ['symbol', 'quantity', 'average_price'],
  },
];

type ImportStep = 'select' | 'preview' | 'result';

interface ImportModalProps {
  isOpen: boolean;
  onClose: () => void;
  portfolioId: string;
  onImportComplete?: () => void;
}

export function ImportModal({ isOpen, onClose, portfolioId, onImportComplete }: ImportModalProps) {
  const [step, setStep] = useState<ImportStep>('select');
  const [selectedFormat, setSelectedFormat] = useState<string>('auto_detect');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [previewData, setPreviewData] = useState<ImportPreviewResponse | null>(null);
  const [importResult, setImportResult] = useState<ImportConfirmResponse | null>(null);
  const [selectedHoldings, setSelectedHoldings] = useState<Set<string>>(new Set());
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Preview mutation
  const previewMutation = useMutation({
    mutationFn: async (file: File) => {
      const formData = new FormData();
      formData.append('file', file);
      return api.previewImport(portfolioId, formData, selectedFormat);
    },
    onSuccess: (data) => {
      setPreviewData(data);
      // Select all valid holdings by default
      const validKeys = new Set<string>(
        data.holdings
          .filter((h: ImportedHolding) => h.status === 'valid' || h.status === 'warning')
          .map((h: ImportedHolding) => h.hash_key)
      );
      setSelectedHoldings(validKeys);
      setStep('preview');
    },
  });

  // Import mutation
  const importMutation = useMutation({
    mutationFn: async (holdings: ImportedHolding[]) => {
      return api.confirmImport(portfolioId, {
        holdings: holdings.map(h => ({
          symbol: h.symbol,
          quantity: parseFloat(h.quantity),
          average_price: parseFloat(h.average_price),
          isin: h.isin,
          exchange: h.exchange,
          name: h.name,
          purchase_date: h.purchase_date,
          hash_key: h.hash_key,
        })),
        replace_existing: false,
        create_tax_lots: true,
      });
    },
    onSuccess: (data) => {
      setImportResult(data);
      setStep('result');
      onImportComplete?.();
    },
  });

  const handleFileSelect = useCallback((file: File) => {
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!['.csv', '.xlsx', '.xls'].includes(ext)) {
      alert('Please upload a CSV or Excel file');
      return;
    }
    setSelectedFile(file);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFileSelect(file);
  }, [handleFileSelect]);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleBrowseClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFileSelect(file);
  };

  const handlePreview = () => {
    if (selectedFile) {
      previewMutation.mutate(selectedFile);
    }
  };

  const handleImport = () => {
    if (previewData) {
      const holdingsToImport = previewData.holdings.filter(
        h => selectedHoldings.has(h.hash_key)
      );
      importMutation.mutate(holdingsToImport);
    }
  };

  const toggleHoldingSelection = (hashKey: string) => {
    setSelectedHoldings(prev => {
      const next = new Set(prev);
      if (next.has(hashKey)) {
        next.delete(hashKey);
      } else {
        next.add(hashKey);
      }
      return next;
    });
  };

  const toggleAllHoldings = () => {
    if (previewData) {
      const validHoldings = previewData.holdings.filter(
        h => h.status === 'valid' || h.status === 'warning'
      );
      if (selectedHoldings.size === validHoldings.length) {
        setSelectedHoldings(new Set());
      } else {
        setSelectedHoldings(new Set(validHoldings.map(h => h.hash_key)));
      }
    }
  };

  const resetModal = () => {
    setStep('select');
    setSelectedFile(null);
    setPreviewData(null);
    setImportResult(null);
    setSelectedHoldings(new Set());
    previewMutation.reset();
    importMutation.reset();
  };

  const handleClose = () => {
    resetModal();
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/50" onClick={handleClose} />
      <div className="relative bg-card rounded-lg shadow-lg border w-full max-w-3xl mx-4 max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b">
          <div className="flex items-center gap-2">
            <Upload className="h-5 w-5" />
            <h2 className="text-lg font-semibold">Import Holdings</h2>
          </div>
          <button onClick={handleClose} className="text-muted-foreground hover:text-foreground">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Steps indicator */}
        <div className="px-6 py-3 border-b bg-muted/30">
          <div className="flex items-center gap-2 text-sm">
            <span className={cn(
              "flex items-center gap-1",
              step === 'select' ? 'text-primary font-medium' : 'text-muted-foreground'
            )}>
              <span className={cn(
                "w-6 h-6 rounded-full flex items-center justify-center text-xs",
                step === 'select' ? 'bg-primary text-primary-foreground' : 'bg-muted'
              )}>1</span>
              Select File
            </span>
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
            <span className={cn(
              "flex items-center gap-1",
              step === 'preview' ? 'text-primary font-medium' : 'text-muted-foreground'
            )}>
              <span className={cn(
                "w-6 h-6 rounded-full flex items-center justify-center text-xs",
                step === 'preview' ? 'bg-primary text-primary-foreground' : 'bg-muted'
              )}>2</span>
              Preview
            </span>
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
            <span className={cn(
              "flex items-center gap-1",
              step === 'result' ? 'text-primary font-medium' : 'text-muted-foreground'
            )}>
              <span className={cn(
                "w-6 h-6 rounded-full flex items-center justify-center text-xs",
                step === 'result' ? 'bg-primary text-primary-foreground' : 'bg-muted'
              )}>3</span>
              Result
            </span>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          {step === 'select' && (
            <div className="space-y-6">
              {/* Broker format selection */}
              <div>
                <label className="block text-sm font-medium mb-2">Broker Format</label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {BROKER_FORMATS.map((format) => (
                    <button
                      key={format.id}
                      onClick={() => setSelectedFormat(format.id)}
                      className={cn(
                        "p-3 rounded-lg border text-left transition-colors",
                        selectedFormat === format.id
                          ? "border-primary bg-primary/5"
                          : "hover:bg-muted"
                      )}
                    >
                      <p className="font-medium text-sm">{format.name}</p>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        {format.file_types.join(', ')}
                      </p>
                    </button>
                  ))}
                </div>
              </div>

              {/* File upload */}
              <div>
                <label className="block text-sm font-medium mb-2">Upload File</label>
                <div
                  onDrop={handleDrop}
                  onDragOver={handleDragOver}
                  onDragLeave={handleDragLeave}
                  className={cn(
                    "border-2 border-dashed rounded-lg p-8 text-center transition-colors",
                    isDragging && "border-primary bg-primary/5",
                    selectedFile && "border-green-500 bg-green-500/5"
                  )}
                >
                  <input
                    type="file"
                    ref={fileInputRef}
                    onChange={handleFileInputChange}
                    accept=".csv,.xlsx,.xls"
                    className="hidden"
                  />

                  {selectedFile ? (
                    <div className="flex items-center justify-center gap-3">
                      <FileSpreadsheet className="h-10 w-10 text-green-600" />
                      <div className="text-left">
                        <p className="font-medium">{selectedFile.name}</p>
                        <p className="text-sm text-muted-foreground">
                          {(selectedFile.size / 1024).toFixed(1)} KB
                        </p>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedFile(null);
                        }}
                      >
                        <X className="h-4 w-4" />
                      </Button>
                    </div>
                  ) : (
                    <>
                      <Upload className="h-10 w-10 mx-auto text-muted-foreground mb-3" />
                      <p className="text-muted-foreground mb-2">
                        Drag and drop your file here, or{' '}
                        <button
                          onClick={handleBrowseClick}
                          className="text-primary hover:underline"
                        >
                          browse
                        </button>
                      </p>
                      <p className="text-xs text-muted-foreground">
                        Supports CSV and Excel files up to 10MB
                      </p>
                    </>
                  )}
                </div>
              </div>

              {/* Instructions */}
              <Card>
                <CardContent className="pt-4">
                  <h4 className="font-medium mb-2">How to export from your broker:</h4>
                  <ul className="text-sm text-muted-foreground space-y-1">
                    <li><strong>Zerodha:</strong> Console &gt; Holdings &gt; Download CSV</li>
                    <li><strong>Groww:</strong> Stocks &gt; Holdings &gt; Export</li>
                    <li><strong>Upstox:</strong> Portfolio &gt; Holdings &gt; Download</li>
                    <li><strong>Generic:</strong> CSV with columns: symbol, quantity, average_price</li>
                  </ul>
                </CardContent>
              </Card>

              {previewMutation.isError && (
                <div className="p-3 rounded-lg bg-destructive/10 text-destructive flex items-center gap-2">
                  <AlertCircle className="h-4 w-4" />
                  <span className="text-sm">
                    {(previewMutation.error as Error)?.message || 'Failed to parse file'}
                  </span>
                </div>
              )}
            </div>
          )}

          {step === 'preview' && previewData && (
            <div className="space-y-4">
              {/* Summary */}
              <div className="grid grid-cols-4 gap-4">
                <div className="text-center p-3 rounded-lg bg-muted">
                  <p className="text-2xl font-bold">{previewData.total_rows}</p>
                  <p className="text-xs text-muted-foreground">Total Rows</p>
                </div>
                <div className="text-center p-3 rounded-lg bg-green-500/10">
                  <p className="text-2xl font-bold text-green-600">{previewData.valid_count}</p>
                  <p className="text-xs text-muted-foreground">Valid</p>
                </div>
                <div className="text-center p-3 rounded-lg bg-yellow-500/10">
                  <p className="text-2xl font-bold text-yellow-600">
                    {previewData.duplicate_count + previewData.warning_count}
                  </p>
                  <p className="text-xs text-muted-foreground">Warnings</p>
                </div>
                <div className="text-center p-3 rounded-lg bg-red-500/10">
                  <p className="text-2xl font-bold text-red-600">{previewData.invalid_count}</p>
                  <p className="text-xs text-muted-foreground">Invalid</p>
                </div>
              </div>

              {/* Format detected */}
              <p className="text-sm text-muted-foreground">
                Detected format: <span className="font-medium capitalize">{previewData.broker_format.replace('_', ' ')}</span>
              </p>

              {/* Global errors */}
              {previewData.errors.length > 0 && (
                <div className="p-3 rounded-lg bg-destructive/10 text-destructive">
                  <p className="font-medium mb-1">Errors:</p>
                  <ul className="text-sm list-disc list-inside">
                    {previewData.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Holdings table */}
              <div className="border rounded-lg overflow-hidden">
                <div className="max-h-[300px] overflow-y-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-muted sticky top-0">
                      <tr>
                        <th className="p-2 text-left">
                          <input
                            type="checkbox"
                            checked={
                              selectedHoldings.size === previewData.holdings.filter(
                                h => h.status === 'valid' || h.status === 'warning'
                              ).length && selectedHoldings.size > 0
                            }
                            onChange={toggleAllHoldings}
                            className="rounded"
                          />
                        </th>
                        <th className="p-2 text-left">Symbol</th>
                        <th className="p-2 text-right">Quantity</th>
                        <th className="p-2 text-right">Avg Price</th>
                        <th className="p-2 text-right">Value</th>
                        <th className="p-2 text-center">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {previewData.holdings.map((holding, idx) => (
                        <tr
                          key={`${holding.hash_key}-${idx}`}
                          className={cn(
                            "border-t",
                            holding.status === 'invalid' && "bg-red-500/5",
                            holding.status === 'duplicate' && "bg-yellow-500/5"
                          )}
                        >
                          <td className="p-2">
                            <input
                              type="checkbox"
                              checked={selectedHoldings.has(holding.hash_key)}
                              onChange={() => toggleHoldingSelection(holding.hash_key)}
                              disabled={holding.status === 'invalid'}
                              className="rounded"
                            />
                          </td>
                          <td className="p-2">
                            <div>
                              <p className="font-medium">{holding.symbol}</p>
                              {holding.name && (
                                <p className="text-xs text-muted-foreground truncate max-w-[150px]">
                                  {holding.name}
                                </p>
                              )}
                            </div>
                          </td>
                          <td className="p-2 text-right tabular-nums">{holding.quantity}</td>
                          <td className="p-2 text-right tabular-nums">
                            {formatCurrency(parseFloat(holding.average_price))}
                          </td>
                          <td className="p-2 text-right tabular-nums">
                            {formatCurrency(parseFloat(holding.quantity) * parseFloat(holding.average_price))}
                          </td>
                          <td className="p-2 text-center">
                            {holding.status === 'valid' && (
                              <span className="inline-flex items-center gap-1 text-green-600">
                                <CheckCircle className="h-3 w-3" />
                              </span>
                            )}
                            {holding.status === 'warning' && (
                              <span className="inline-flex items-center gap-1 text-yellow-600" title={holding.warnings.join(', ')}>
                                <AlertTriangle className="h-3 w-3" />
                              </span>
                            )}
                            {holding.status === 'duplicate' && (
                              <span className="inline-flex items-center gap-1 text-yellow-600" title="Duplicate">
                                <AlertTriangle className="h-3 w-3" />
                              </span>
                            )}
                            {holding.status === 'invalid' && (
                              <span className="inline-flex items-center gap-1 text-red-600" title={holding.errors.join(', ')}>
                                <AlertCircle className="h-3 w-3" />
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <p className="text-sm text-muted-foreground">
                {selectedHoldings.size} of {previewData.holdings.filter(h => h.status !== 'invalid').length} holdings selected for import
              </p>
            </div>
          )}

          {step === 'result' && importResult && (
            <div className="space-y-6">
              {/* Result summary */}
              <div className="text-center py-6">
                {importResult.total_errors === 0 ? (
                  <>
                    <CheckCircle className="h-16 w-16 mx-auto text-green-600 mb-4" />
                    <h3 className="text-xl font-semibold mb-2">Import Successful!</h3>
                  </>
                ) : (
                  <>
                    <AlertTriangle className="h-16 w-16 mx-auto text-yellow-600 mb-4" />
                    <h3 className="text-xl font-semibold mb-2">Import Completed with Errors</h3>
                  </>
                )}
                <p className="text-muted-foreground">
                  {importResult.total_imported} holdings imported
                  {importResult.total_updated > 0 && `, ${importResult.total_updated} updated`}
                  {importResult.total_skipped > 0 && `, ${importResult.total_skipped} skipped`}
                  {importResult.total_errors > 0 && `, ${importResult.total_errors} failed`}
                </p>
              </div>

              {/* Results list */}
              <div className="border rounded-lg overflow-hidden">
                <div className="max-h-[250px] overflow-y-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-muted sticky top-0">
                      <tr>
                        <th className="p-2 text-left">Symbol</th>
                        <th className="p-2 text-left">Status</th>
                        <th className="p-2 text-left">Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {importResult.results.map((result, idx) => (
                        <tr key={idx} className="border-t">
                          <td className="p-2 font-medium">{result.symbol}</td>
                          <td className="p-2">
                            <span className={cn(
                              "px-2 py-0.5 rounded-full text-xs font-medium",
                              result.status === 'created' && "bg-green-100 text-green-800",
                              result.status === 'updated' && "bg-blue-100 text-blue-800",
                              result.status === 'skipped' && "bg-yellow-100 text-yellow-800",
                              result.status === 'error' && "bg-red-100 text-red-800"
                            )}>
                              {result.status}
                            </span>
                          </td>
                          <td className="p-2 text-muted-foreground text-xs">
                            {result.message || '-'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {importResult.errors.length > 0 && (
                <div className="p-3 rounded-lg bg-destructive/10 text-destructive">
                  <p className="font-medium mb-1">Errors:</p>
                  <ul className="text-sm list-disc list-inside">
                    {importResult.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-6 border-t bg-muted/30">
          <div>
            {step !== 'select' && step !== 'result' && (
              <Button
                variant="outline"
                onClick={() => {
                  if (step === 'preview') {
                    setStep('select');
                    setPreviewData(null);
                  }
                }}
              >
                <ChevronLeft className="h-4 w-4 mr-2" />
                Back
              </Button>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button variant="outline" onClick={handleClose}>
              {step === 'result' ? 'Close' : 'Cancel'}
            </Button>

            {step === 'select' && (
              <Button
                onClick={handlePreview}
                disabled={!selectedFile || previewMutation.isPending}
              >
                {previewMutation.isPending ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Parsing...
                  </>
                ) : (
                  <>
                    Preview
                    <ChevronRight className="h-4 w-4 ml-2" />
                  </>
                )}
              </Button>
            )}

            {step === 'preview' && (
              <Button
                onClick={handleImport}
                disabled={selectedHoldings.size === 0 || importMutation.isPending}
              >
                {importMutation.isPending ? (
                  <>
                    <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                    Importing...
                  </>
                ) : (
                  <>
                    Import {selectedHoldings.size} Holdings
                  </>
                )}
              </Button>
            )}

            {step === 'result' && (
              <Button onClick={resetModal}>
                Import More
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
