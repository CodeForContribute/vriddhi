'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { X, Search, Loader2, AlertCircle, CheckCircle, Info, Calendar } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn, formatCurrency } from '@/lib/utils';
import { apiClient } from '@/lib/api-client';

interface Security {
  symbol: string;
  name: string;
  isin?: string;
  exchange: string;
  sector?: string;
}

interface TransactionCharges {
  trade_value: string;
  brokerage: string;
  stt: string;
  stamp_duty: string;
  exchange_fees: string;
  sebi_fees: string;
  gst: string;
  total_charges: string;
  cost_basis: string;
  cost_per_unit: string;
}

interface AddHoldingModalProps {
  isOpen: boolean;
  onClose: () => void;
  portfolioId: string;
}

export function AddHoldingModal({ isOpen, onClose, portfolioId }: AddHoldingModalProps) {
  const queryClient = useQueryClient();
  const searchRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Form state
  const [symbol, setSymbol] = useState('');
  const [selectedSecurity, setSelectedSecurity] = useState<Security | null>(null);
  const [quantity, setQuantity] = useState('');
  const [purchasePrice, setPurchasePrice] = useState('');
  const [purchaseDate, setPurchaseDate] = useState('');
  const [exchange, setExchange] = useState<'NSE' | 'BSE'>('NSE');

  // Optional fields
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [brokerage, setBrokerage] = useState('');
  const [stt, setStt] = useState('');
  const [stampDuty, setStampDuty] = useState('');
  const [otherCharges, setOtherCharges] = useState('');
  const [fmvJan2018, setFmvJan2018] = useState('');
  const [notes, setNotes] = useState('');

  // Search state
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Security[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);

  // Charges calculation
  const [charges, setCharges] = useState<TransactionCharges | null>(null);
  const [isCalculating, setIsCalculating] = useState(false);

  // Validation
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Check if purchase date is before Jan 31, 2018
  const isPreGrandfathering = purchaseDate && new Date(purchaseDate) < new Date('2018-01-31');

  // Debounced search
  useEffect(() => {
    if (searchQuery.length < 1) {
      setSearchResults([]);
      setShowDropdown(false);
      return;
    }

    const timer = setTimeout(async () => {
      setIsSearching(true);
      try {
        const { data } = await apiClient.get<Security[]>(
          `portfolio/securities/search?query=${encodeURIComponent(searchQuery)}&limit=10`
        );
        setSearchResults(data || []);
        setShowDropdown(true);
      } catch (error) {
        console.error('Search error:', error);
        setSearchResults([]);
      } finally {
        setIsSearching(false);
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [searchQuery]);

  // Calculate charges when quantity and price change
  const calculateCharges = useCallback(async () => {
    if (!quantity || !purchasePrice || parseFloat(quantity) <= 0 || parseFloat(purchasePrice) <= 0) {
      setCharges(null);
      return;
    }

    setIsCalculating(true);
    try {
      const { data } = await apiClient.post<TransactionCharges>('portfolio/calculate-charges', {
        quantity: quantity,
        price: purchasePrice,
        exchange: exchange,
      });
      setCharges(data);
    } catch (error) {
      console.error('Error calculating charges:', error);
    } finally {
      setIsCalculating(false);
    }
  }, [quantity, purchasePrice, exchange]);

  useEffect(() => {
    const timer = setTimeout(calculateCharges, 500);
    return () => clearTimeout(timer);
  }, [calculateCharges]);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Reset form on close
  const resetForm = () => {
    setSymbol('');
    setSelectedSecurity(null);
    setQuantity('');
    setPurchasePrice('');
    setPurchaseDate('');
    setExchange('NSE');
    setShowAdvanced(false);
    setBrokerage('');
    setStt('');
    setStampDuty('');
    setOtherCharges('');
    setFmvJan2018('');
    setNotes('');
    setSearchQuery('');
    setSearchResults([]);
    setCharges(null);
    setErrors({});
  };

  // Add holding mutation
  const addHoldingMutation = useMutation({
    mutationFn: async (data: any) => {
      const { data: result, error } = await apiClient.post(
        `portfolio/${portfolioId}/holdings/add`,
        data
      );
      if (error) throw new Error(error.message);
      return result;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portfolio', portfolioId] });
      queryClient.invalidateQueries({ queryKey: ['tax-lots', portfolioId] });
      resetForm();
      onClose();
    },
  });

  // Validate form
  const validateForm = (): boolean => {
    const newErrors: Record<string, string> = {};

    if (!selectedSecurity) {
      newErrors.symbol = 'Please select a valid security';
    }

    if (!quantity || parseFloat(quantity) <= 0) {
      newErrors.quantity = 'Quantity must be greater than 0';
    }

    if (!purchasePrice || parseFloat(purchasePrice) <= 0) {
      newErrors.purchasePrice = 'Purchase price must be greater than 0';
    }

    if (!purchaseDate) {
      newErrors.purchaseDate = 'Purchase date is required';
    } else if (new Date(purchaseDate) > new Date()) {
      newErrors.purchaseDate = 'Purchase date cannot be in the future';
    }

    if (fmvJan2018 && !isPreGrandfathering) {
      newErrors.fmvJan2018 = 'FMV is only applicable for purchases before Jan 31, 2018';
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Handle form submission
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    if (!validateForm()) return;

    const data: any = {
      symbol: selectedSecurity!.symbol,
      quantity: quantity,
      purchase_price: purchasePrice,
      purchase_date: purchaseDate,
      exchange: exchange,
    };

    if (showAdvanced) {
      if (brokerage) data.brokerage = brokerage;
      if (stt) data.stt = stt;
      if (stampDuty) data.stamp_duty = stampDuty;
      if (otherCharges) data.other_charges = otherCharges;
    }

    if (fmvJan2018 && isPreGrandfathering) {
      data.fmv_jan31_2018 = fmvJan2018;
    }

    if (notes) {
      data.notes = notes;
    }

    addHoldingMutation.mutate(data);
  };

  // Select security from search
  const handleSelectSecurity = (security: Security) => {
    setSelectedSecurity(security);
    setSymbol(security.symbol);
    setSearchQuery(security.symbol);
    setShowDropdown(false);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black/50" onClick={onClose} />
      <div className="relative bg-card rounded-lg shadow-lg border w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b sticky top-0 bg-card z-10">
          <h2 className="text-lg font-semibold">Add New Holding</h2>
          <button
            onClick={onClose}
            className="text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          {/* Symbol Search */}
          <div className="space-y-2">
            <label className="text-sm font-medium">Symbol *</label>
            <div className="relative" ref={dropdownRef}>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <input
                  ref={searchRef}
                  type="text"
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    if (selectedSecurity && e.target.value !== selectedSecurity.symbol) {
                      setSelectedSecurity(null);
                    }
                  }}
                  placeholder="Search for a stock (e.g., RELIANCE, TCS)"
                  className={cn(
                    'w-full pl-10 pr-10 py-2 border rounded-lg bg-background',
                    'focus:outline-none focus:ring-2 focus:ring-primary/50',
                    errors.symbol && 'border-red-500'
                  )}
                />
                {isSearching && (
                  <Loader2 className="absolute right-3 top-1/2 -translate-y-1/2 h-4 w-4 animate-spin text-muted-foreground" />
                )}
                {selectedSecurity && !isSearching && (
                  <CheckCircle className="absolute right-3 top-1/2 -translate-y-1/2 h-4 w-4 text-green-500" />
                )}
              </div>

              {/* Search Dropdown */}
              {showDropdown && searchResults.length > 0 && (
                <div className="absolute z-20 w-full mt-1 bg-card border rounded-lg shadow-lg max-h-60 overflow-y-auto">
                  {searchResults.map((security) => (
                    <button
                      key={security.symbol}
                      type="button"
                      onClick={() => handleSelectSecurity(security)}
                      className="w-full px-4 py-2 text-left hover:bg-muted transition-colors flex items-center justify-between"
                    >
                      <div>
                        <p className="font-medium">{security.symbol}</p>
                        <p className="text-sm text-muted-foreground truncate">{security.name}</p>
                      </div>
                      {security.sector && (
                        <span className="text-xs bg-muted px-2 py-1 rounded">{security.sector}</span>
                      )}
                    </button>
                  ))}
                </div>
              )}

              {showDropdown && searchQuery.length >= 1 && searchResults.length === 0 && !isSearching && (
                <div className="absolute z-20 w-full mt-1 bg-card border rounded-lg shadow-lg p-4 text-center text-muted-foreground">
                  No securities found matching "{searchQuery}"
                </div>
              )}
            </div>
            {selectedSecurity && (
              <p className="text-sm text-muted-foreground">
                {selectedSecurity.name} ({selectedSecurity.exchange})
              </p>
            )}
            {errors.symbol && <p className="text-sm text-red-500">{errors.symbol}</p>}
          </div>

          {/* Quantity and Price Row */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Quantity *</label>
              <input
                type="number"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                placeholder="100"
                min="1"
                step="1"
                className={cn(
                  'w-full px-3 py-2 border rounded-lg bg-background',
                  'focus:outline-none focus:ring-2 focus:ring-primary/50',
                  errors.quantity && 'border-red-500'
                )}
              />
              {errors.quantity && <p className="text-sm text-red-500">{errors.quantity}</p>}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">Purchase Price *</label>
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">Rs</span>
                <input
                  type="number"
                  value={purchasePrice}
                  onChange={(e) => setPurchasePrice(e.target.value)}
                  placeholder="2500.00"
                  min="0.01"
                  step="0.01"
                  className={cn(
                    'w-full pl-10 pr-3 py-2 border rounded-lg bg-background',
                    'focus:outline-none focus:ring-2 focus:ring-primary/50',
                    errors.purchasePrice && 'border-red-500'
                  )}
                />
              </div>
              {errors.purchasePrice && <p className="text-sm text-red-500">{errors.purchasePrice}</p>}
            </div>
          </div>

          {/* Purchase Date and Exchange Row */}
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Purchase Date *</label>
              <div className="relative">
                <Calendar className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <input
                  type="date"
                  value={purchaseDate}
                  onChange={(e) => setPurchaseDate(e.target.value)}
                  max={new Date().toISOString().split('T')[0]}
                  className={cn(
                    'w-full pl-10 pr-3 py-2 border rounded-lg bg-background',
                    'focus:outline-none focus:ring-2 focus:ring-primary/50',
                    errors.purchaseDate && 'border-red-500'
                  )}
                />
              </div>
              {errors.purchaseDate && <p className="text-sm text-red-500">{errors.purchaseDate}</p>}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">Exchange</label>
              <select
                value={exchange}
                onChange={(e) => setExchange(e.target.value as 'NSE' | 'BSE')}
                className="w-full px-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50"
              >
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
              </select>
            </div>
          </div>

          {/* Grandfathering Notice */}
          {isPreGrandfathering && (
            <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg p-3 flex items-start gap-2">
              <Info className="h-5 w-5 text-blue-500 shrink-0 mt-0.5" />
              <div className="text-sm">
                <p className="font-medium text-blue-800 dark:text-blue-300">Pre-2018 Purchase</p>
                <p className="text-blue-700 dark:text-blue-400">
                  You can enter the Fair Market Value as of Jan 31, 2018 for grandfathering benefits on LTCG.
                </p>
              </div>
            </div>
          )}

          {/* FMV for Pre-2018 purchases */}
          {isPreGrandfathering && (
            <div className="space-y-2">
              <label className="text-sm font-medium">FMV on Jan 31, 2018 (Optional)</label>
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground">Rs</span>
                <input
                  type="number"
                  value={fmvJan2018}
                  onChange={(e) => setFmvJan2018(e.target.value)}
                  placeholder="Enter FMV for grandfathering"
                  min="0"
                  step="0.01"
                  className="w-full pl-10 pr-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50"
                />
              </div>
              <p className="text-xs text-muted-foreground">
                The highest traded price on NSE on Jan 31, 2018
              </p>
            </div>
          )}

          {/* Transaction Charges Preview */}
          {charges && (
            <div className="bg-muted/50 rounded-lg p-4 space-y-2">
              <h4 className="text-sm font-medium flex items-center gap-2">
                Transaction Summary
                {isCalculating && <Loader2 className="h-3 w-3 animate-spin" />}
              </h4>
              <div className="space-y-1 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Trade Value</span>
                  <span>{formatCurrency(parseFloat(charges.trade_value))}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Total Charges</span>
                  <span>{formatCurrency(parseFloat(charges.total_charges))}</span>
                </div>
                <div className="flex justify-between font-medium pt-1 border-t">
                  <span>Total Cost Basis</span>
                  <span>{formatCurrency(parseFloat(charges.cost_basis))}</span>
                </div>
                <div className="flex justify-between text-xs text-muted-foreground">
                  <span>Cost per Share</span>
                  <span>{formatCurrency(parseFloat(charges.cost_per_unit))}</span>
                </div>
              </div>
            </div>
          )}

          {/* Advanced Options Toggle */}
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="text-sm text-primary hover:underline"
          >
            {showAdvanced ? 'Hide' : 'Show'} advanced options
          </button>

          {/* Advanced Options */}
          {showAdvanced && (
            <div className="space-y-4 border-t pt-4">
              <p className="text-sm text-muted-foreground">
                Override auto-calculated transaction charges if you have exact values.
              </p>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Brokerage</label>
                  <input
                    type="number"
                    value={brokerage}
                    onChange={(e) => setBrokerage(e.target.value)}
                    placeholder={charges?.brokerage || 'Auto'}
                    min="0"
                    step="0.01"
                    className="w-full px-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50"
                  />
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium">STT</label>
                  <input
                    type="number"
                    value={stt}
                    onChange={(e) => setStt(e.target.value)}
                    placeholder={charges?.stt || 'Auto'}
                    min="0"
                    step="0.01"
                    className="w-full px-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50"
                  />
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium">Stamp Duty</label>
                  <input
                    type="number"
                    value={stampDuty}
                    onChange={(e) => setStampDuty(e.target.value)}
                    placeholder={charges?.stamp_duty || 'Auto'}
                    min="0"
                    step="0.01"
                    className="w-full px-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50"
                  />
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium">Other Charges</label>
                  <input
                    type="number"
                    value={otherCharges}
                    onChange={(e) => setOtherCharges(e.target.value)}
                    placeholder="0"
                    min="0"
                    step="0.01"
                    className="w-full px-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <label className="text-sm font-medium">Notes (Optional)</label>
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Add any notes about this purchase..."
                  rows={2}
                  maxLength={500}
                  className="w-full px-3 py-2 border rounded-lg bg-background focus:outline-none focus:ring-2 focus:ring-primary/50 resize-none"
                />
              </div>
            </div>
          )}

          {/* Error Message */}
          {addHoldingMutation.isError && (
            <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-3 flex items-center gap-2">
              <AlertCircle className="h-5 w-5 text-red-500" />
              <p className="text-sm text-red-700 dark:text-red-400">
                {addHoldingMutation.error instanceof Error
                  ? addHoldingMutation.error.message
                  : 'Failed to add holding. Please try again.'}
              </p>
            </div>
          )}

          {/* Actions */}
          <div className="flex justify-end gap-3 pt-4 border-t">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={addHoldingMutation.isPending || !selectedSecurity}
            >
              {addHoldingMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                  Adding...
                </>
              ) : (
                'Add Holding'
              )}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
