import { TourStep } from '@/components/ui/product-tour';

// Dashboard tour for new users
export const DASHBOARD_TOUR_ID = 'dashboard-tour-v1';

export const dashboardTourSteps: TourStep[] = [
  {
    target: '[data-tour="portfolio-value"]',
    title: 'Portfolio Value',
    content:
      'This shows your total portfolio value and today\'s change. Track your wealth at a glance.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="total-pnl"]',
    title: 'Total Profit & Loss',
    content:
      'See your overall returns - both absolute amount and percentage. Green means profit!',
    placement: 'bottom',
  },
  {
    target: '[data-tour="stcg-ltcg"]',
    title: 'Tax Planning',
    content:
      'Track your Short-Term (STCG) and Long-Term (LTCG) capital gains. Helps you plan tax-efficient exits.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="regime-indicator"]',
    title: 'Market Regime',
    content:
      'Our AI detects the current market regime (Bull, Bear, or Sideways) to help you make better decisions.',
    placement: 'left',
  },
  {
    target: '[data-tour="performance-chart"]',
    title: 'Performance Chart',
    content:
      'Visualize your portfolio performance over time. Compare against benchmarks like Nifty 50.',
    placement: 'top',
  },
  {
    target: '[data-tour="allocation-chart"]',
    title: 'Asset Allocation',
    content:
      'See how your investments are distributed across different stocks and sectors.',
    placement: 'left',
  },
  {
    target: '[data-tour="holdings-table"]',
    title: 'Your Holdings',
    content:
      'Detailed view of all your stock holdings with real-time prices and P&L.',
    placement: 'top',
  },
  {
    target: '[data-tour="sidebar-portfolio"]',
    title: 'Portfolio Management',
    content:
      'Manage your portfolios, sync with brokers, and run AI-powered optimizations.',
    placement: 'right',
  },
  {
    target: '[data-tour="sidebar-markets"]',
    title: 'Market Data',
    content:
      'Explore stocks, mutual funds, and track market indices. Create watchlists for stocks you\'re interested in.',
    placement: 'right',
  },
  {
    target: '[data-tour="sidebar-settings"]',
    title: 'Connect Your Broker',
    content:
      'Link your Groww, Zerodha, or other broker account to automatically sync your holdings.',
    placement: 'right',
  },
];

// Portfolio page tour
export const PORTFOLIO_TOUR_ID = 'portfolio-tour-v1';

export const portfolioTourSteps: TourStep[] = [
  {
    target: '[data-tour="portfolio-summary"]',
    title: 'Portfolio Summary',
    content:
      'Track your total invested amount, current value, unrealized P&L, and realized gains for the year.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="performance-chart"]',
    title: 'Performance Chart',
    content:
      'Visualize your portfolio performance over different time periods - from 1 month to all time.',
    placement: 'top',
  },
  {
    target: '[data-tour="sector-allocation"]',
    title: 'Sector Allocation',
    content:
      'See how your investments are distributed across different sectors. Helps identify concentration risks.',
    placement: 'left',
  },
  {
    target: '[data-tour="holdings-table"]',
    title: 'Your Holdings',
    content:
      'Detailed view of all your stock holdings with real-time prices, P&L, and tax status.',
    placement: 'top',
  },
  {
    target: '[data-tour="holdings-filter"]',
    title: 'Filter Holdings',
    content:
      'Filter your holdings by tax status (LTCG/STCG) or P&L status (profit/loss) to focus on specific positions.',
    placement: 'bottom',
  },
];

// Markets page tour
export const MARKETS_TOUR_ID = 'markets-tour-v1';

export const marketsTourSteps: TourStep[] = [
  {
    target: '[data-tour="market-overview"]',
    title: 'Market Overview',
    content:
      'See real-time data for major Indian indices - Nifty 50, Sensex, Bank Nifty, and more.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="stock-browser"]',
    title: 'Browse Stocks',
    content:
      'Browse stocks from major indices like Nifty 50, Nifty 100, and more. Filter by sector to find specific stocks.',
    placement: 'top',
  },
  {
    target: '[data-tour="stock-search"]',
    title: 'Search Stocks',
    content:
      'Search for any stock by name or symbol. Get detailed information, charts, and fundamentals.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="watchlist"]',
    title: 'Your Watchlist',
    content:
      'Track stocks you\'re interested in. Create multiple watchlists to organize your investments.',
    placement: 'left',
  },
  {
    target: '[data-tour="top-movers"]',
    title: 'Top Movers',
    content:
      'See which stocks are moving the most today - both gainers and losers.',
    placement: 'left',
  },
];

// Tax Center page tour
export const TAX_TOUR_ID = 'tax-tour-v1';

export const taxTourSteps: TourStep[] = [
  {
    target: '[data-tour="tax-summary"]',
    title: 'Tax Summary Cards',
    content:
      'Track your unrealized and realized capital gains at a glance. See both short-term (STCG) and long-term (LTCG) gains.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="ltcg-exemption"]',
    title: 'LTCG Exemption Tracker',
    content:
      'Monitor your Rs 1.25 lakh annual LTCG exemption usage. Plan your exits to maximize tax-free gains.',
    placement: 'top',
  },
  {
    target: '[data-tour="tax-loss-harvesting"]',
    title: 'Tax Loss Harvesting',
    content:
      'Identify opportunities to reduce taxes by selling losing positions. The system suggests similar replacement securities.',
    placement: 'top',
  },
  {
    target: '[data-tour="near-ltcg"]',
    title: 'Approaching LTCG',
    content:
      'See positions that are close to becoming LTCG eligible. Waiting a few more days can save you taxes!',
    placement: 'top',
  },
  {
    target: '[data-tour="tax-lots"]',
    title: 'Tax Lots',
    content:
      'View individual purchase lots with holding periods. Use FIFO or specific lot identification for tax planning.',
    placement: 'top',
  },
];

// Optimize page tour
export const OPTIMIZE_TOUR_ID = 'optimize-tour-v1';

export const optimizeTourSteps: TourStep[] = [
  {
    target: '[data-tour="optimization-method"]',
    title: 'Choose Your Method',
    content:
      'Select from advanced optimization algorithms. Tensor Network (MPS) uses AI to capture complex market correlations.',
    placement: 'right',
  },
  {
    target: '[data-tour="risk-profile"]',
    title: 'Risk Profile',
    content:
      'Set your risk tolerance level. Conservative minimizes risk, while Aggressive aims for higher returns.',
    placement: 'right',
  },
  {
    target: '[data-tour="advanced-settings"]',
    title: 'Advanced Settings',
    content:
      'Fine-tune constraints like maximum position size, minimum positions, and enable tax-aware optimization.',
    placement: 'right',
  },
  {
    target: '[data-tour="run-optimization"]',
    title: 'Run Optimization',
    content:
      'Click here to start the AI optimization. It will analyze your portfolio and suggest optimal weights.',
    placement: 'top',
  },
  {
    target: '[data-tour="efficient-frontier"]',
    title: 'Efficient Frontier',
    content:
      'Visualize the risk-return tradeoff. See where your current and optimized portfolios lie on the curve.',
    placement: 'left',
  },
];

// Risk Analytics page tour
export const RISK_TOUR_ID = 'risk-tour-v1';

export const riskTourSteps: TourStep[] = [
  {
    target: '[data-tour="risk-metrics"]',
    title: 'Risk Metrics',
    content:
      'Key risk indicators at a glance - volatility, beta, Value at Risk (VaR), and maximum drawdown.',
    placement: 'bottom',
  },
  {
    target: '[data-tour="factor-exposures"]',
    title: 'Factor Exposures',
    content:
      'See how your portfolio is exposed to Indian market factors like momentum, value, FII ownership, and more.',
    placement: 'right',
  },
  {
    target: '[data-tour="correlation-matrix"]',
    title: 'Correlation Matrix',
    content:
      'Understand how your holdings move together. Lower correlation means better diversification.',
    placement: 'left',
  },
  {
    target: '[data-tour="risk-statistics"]',
    title: 'Risk Statistics',
    content:
      'Detailed risk metrics including Sharpe ratio, Sortino ratio, and distribution statistics.',
    placement: 'top',
  },
  {
    target: '[data-tour="stress-tests"]',
    title: 'Stress Tests',
    content:
      'See how your portfolio would perform under historical crisis scenarios like 2008 crash or COVID-19.',
    placement: 'top',
  },
];
