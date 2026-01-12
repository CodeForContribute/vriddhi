# Tensor Portfolio - User Guide

Welcome to Tensor Portfolio, an advanced portfolio optimization platform designed for Indian investors. This guide will help you get started and make the most of the platform.

## Table of Contents

1. [Getting Started](#getting-started)
2. [Dashboard Overview](#dashboard-overview)
3. [Portfolio Management](#portfolio-management)
4. [Optimization](#optimization)
5. [Tax Management](#tax-management)
6. [Analytics](#analytics)
7. [Broker Integration](#broker-integration)
8. [Account Settings](#account-settings)
9. [Frequently Asked Questions](#frequently-asked-questions)

---

## Getting Started

### Creating an Account

1. Visit [tensor-portfolio.com](https://tensor-portfolio.com)
2. Click **Sign Up**
3. Enter your email address and create a password
4. Verify your email address
5. Complete your profile (name, PAN if desired for tax tracking)

### First-Time Setup

After signing up, follow these steps:

1. **Create a Portfolio**: Click "New Portfolio" and give it a name
2. **Add Holdings**: Manually add or import from broker
3. **Set Goals**: Define your risk tolerance and investment horizon
4. **Run Optimization**: Get your first portfolio optimization

---

## Dashboard Overview

The dashboard provides a quick overview of your portfolio:

```
┌─────────────────────────────────────────────────────────────┐
│                    Portfolio Summary                         │
├─────────────────────────────────────────────────────────────┤
│  Total Value        ₹24,56,789                              │
│  Today's Change     +₹12,345 (+0.51%)                       │
│  Total Returns      +₹4,56,789 (+22.8%)                     │
│  XIRR               18.5% p.a.                              │
└─────────────────────────────────────────────────────────────┘
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ Holdings     │  │ Allocation   │  │ Performance  │      │
│  │    25        │  │  [Pie Chart] │  │  [Line Graph]│      │
│  │ Securities   │  │              │  │              │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
```

### Key Metrics

| Metric | Description |
|--------|-------------|
| Total Value | Current market value of all holdings |
| Today's Change | Day's gain/loss in absolute and percentage |
| Total Returns | Overall profit/loss since inception |
| XIRR | Extended Internal Rate of Return (annualized) |

---

## Portfolio Management

### Adding Holdings

#### Manual Entry

1. Go to **Portfolio → Holdings**
2. Click **Add Holding**
3. Search for the security by name or symbol
4. Enter quantity and purchase details:
   - Purchase date
   - Purchase price
   - Broker (optional)
5. Click **Save**

#### Import from Broker

1. Go to **Portfolio → Import**
2. Select your broker (Zerodha, Upstox, etc.)
3. Follow the authorization flow
4. Select which holdings to import
5. Review and confirm

#### CSV Import

1. Download the CSV template
2. Fill in your holdings data
3. Upload the file
4. Review and confirm mappings

**CSV Format:**
```csv
symbol,quantity,purchase_date,purchase_price,broker
RELIANCE.NS,10,2023-01-15,2450.50,Zerodha
TCS.NS,5,2023-02-20,3200.00,Zerodha
INFY.NS,15,2023-03-10,1450.00,Zerodha
```

### Editing Holdings

1. Find the holding in your list
2. Click the **Edit** (pencil) icon
3. Modify the details
4. Save changes

### Recording Trades

When you buy or sell:

1. Go to **Portfolio → Trades**
2. Click **Record Trade**
3. Select the security
4. Choose Buy or Sell
5. Enter trade details
6. The system automatically updates your holdings and tax lots

---

## Optimization

### Understanding Tensor Network Optimization

Tensor Portfolio uses advanced mathematical techniques (tensor networks) to optimize your portfolio. This approach:

- Handles complex constraints efficiently
- Considers tax implications
- Adapts to market regimes
- Finds optimal allocations across many securities

### Running an Optimization

1. Go to **Optimization**
2. Configure parameters:

   | Parameter | Description |
   |-----------|-------------|
   | Risk Tolerance | Conservative / Moderate / Aggressive |
   | Investment Horizon | 1 year / 3 years / 5 years / 10+ years |
   | Tax Awareness | Consider tax impact of trades |
   | Rebalance Threshold | Minimum drift to trigger rebalance (e.g., 5%) |

3. Set Constraints:
   - Maximum position size (e.g., 15%)
   - Sector limits (e.g., max 30% in IT)
   - Excluded securities (if any)

4. Click **Run Optimization**

### Understanding Results

The optimization produces:

```
┌─────────────────────────────────────────────────────────────┐
│                 Optimization Results                         │
├─────────────────────────────────────────────────────────────┤
│  Expected Return:     14.2% p.a.                            │
│  Expected Volatility: 18.5%                                 │
│  Sharpe Ratio:        0.77                                  │
│  Tax Cost:            ₹12,500 (estimated)                   │
├─────────────────────────────────────────────────────────────┤
│                  Recommended Trades                          │
│                                                              │
│  SELL: TCS.NS         5 shares    @ ₹3,500   = ₹17,500     │
│  BUY:  HDFCBANK.NS   10 shares    @ ₹1,600   = ₹16,000     │
│  BUY:  ICICIBANK.NS   3 shares    @ ₹950     = ₹2,850      │
└─────────────────────────────────────────────────────────────┘
```

### Executing Recommendations

You can:
1. **Execute All**: Send all trades to your broker
2. **Execute Selective**: Choose which trades to execute
3. **Export**: Download trade list for manual execution
4. **Save for Later**: Review the recommendations later

---

## Tax Management

### Tax Lot Tracking

Every purchase creates a "tax lot" - a record of when and at what price you bought securities. This is crucial for calculating:

- Short-term vs long-term gains
- Cost basis for sales
- Tax loss harvesting opportunities

### Viewing Tax Lots

1. Go to **Tax → Tax Lots**
2. Filter by:
   - Security
   - Holding period (short-term / long-term)
   - Unrealized gain/loss

### Tax Loss Harvesting

The system identifies opportunities to sell positions at a loss to offset gains:

1. Go to **Tax → Harvest Opportunities**
2. Review suggested trades
3. See estimated tax savings
4. Execute if desired

**Example:**
```
Harvest Opportunity
──────────────────────────────────────
Security:     ADANIENT.NS
Quantity:     10 shares
Cost Basis:   ₹25,000
Market Value: ₹18,000
Loss:         ₹7,000

Tax Savings:  ₹2,100 (at 30% slab)
Holding:      Short-term (8 months)
──────────────────────────────────────
```

### Capital Gains Report

Generate tax reports for ITR filing:

1. Go to **Tax → Reports**
2. Select financial year
3. Choose report type:
   - Capital Gains Summary
   - Detailed Tax Lots
   - Form CG Schedule
4. Download PDF or Excel

### India-Specific Tax Rules

| Type | Holding Period | Tax Rate |
|------|----------------|----------|
| Equity STCG | < 12 months | 15% |
| Equity LTCG | >= 12 months | 10% (above ₹1 lakh) |
| Debt Fund | Any | As per slab |

**Grandfathering**: For equity held before Feb 1, 2018, the cost basis is the higher of:
- Actual purchase price
- Fair Market Value on Jan 31, 2018

---

## Analytics

### Performance Analytics

Track how your portfolio is performing:

- **Absolute Returns**: Total gain/loss in rupees
- **Percentage Returns**: Gain/loss as percentage
- **XIRR**: Time-weighted returns (accounts for cash flows)
- **Benchmark Comparison**: Compare to Nifty 50, Sensex

### Risk Analytics

Understand your portfolio's risk:

| Metric | Description |
|--------|-------------|
| Volatility | Standard deviation of returns |
| Beta | Sensitivity to market movements |
| Sharpe Ratio | Risk-adjusted returns |
| Max Drawdown | Largest peak-to-trough decline |
| VaR (95%) | Maximum expected daily loss (95% confidence) |

### Factor Analysis

See your exposure to different factors:

- **Market**: Overall market exposure (beta)
- **Size**: Large cap vs small cap tilt
- **Value**: Value vs growth orientation
- **Momentum**: Trending stocks exposure
- **Quality**: High-quality companies exposure

### Sector Allocation

View portfolio breakdown by sector:

```
Sector Allocation
─────────────────────────────────────
IT Services       ████████████  28%
Banking           █████████     22%
Energy            ██████        15%
FMCG              █████         12%
Pharma            ████          10%
Others            █████         13%
─────────────────────────────────────
```

---

## Broker Integration

### Supported Brokers

| Broker | Status | Features |
|--------|--------|----------|
| Zerodha | Supported | Import, Execute |
| Upstox | Supported | Import, Execute |
| Groww | Coming Soon | - |
| Angel One | Coming Soon | - |

### Connecting a Broker

1. Go to **Settings → Broker Connections**
2. Click **Add Broker**
3. Select your broker
4. Click **Authorize**
5. Log in to your broker account
6. Grant permissions
7. Connection complete!

### Permissions Required

| Permission | Purpose |
|------------|---------|
| Read Holdings | Import your current positions |
| Read Orders | Track trade executions |
| Place Orders | Execute optimization trades |

### Data Sync

- Holdings sync automatically every 6 hours
- Manual sync available anytime
- Trade history syncs daily

---

## Account Settings

### Profile Settings

Update your profile:
- Name
- Email (requires verification)
- PAN (encrypted, for tax calculations)
- Phone number

### Security Settings

- **Change Password**: Update your password
- **Two-Factor Auth**: Enable 2FA for extra security
- **Sessions**: View and revoke active sessions
- **API Keys**: Manage API access (for developers)

### Notification Preferences

Configure alerts:
- Email notifications
- Browser push notifications
- Daily portfolio summary
- Optimization recommendations
- Tax harvesting opportunities

### Data Export

Download your data:
- Portfolio holdings (CSV/Excel)
- Trade history
- Tax reports
- Performance data

### Account Deletion

To delete your account:
1. Go to **Settings → Account**
2. Click **Delete Account**
3. Confirm by entering your password
4. Account will be deleted within 30 days

---

## Frequently Asked Questions

### General

**Q: Is my data secure?**
A: Yes. We use bank-level encryption (AES-256) for sensitive data. Your broker tokens are encrypted and we never store your broker passwords.

**Q: What brokers do you support?**
A: Currently Zerodha and Upstox. More brokers coming soon.

**Q: How much does it cost?**
A: Basic features are free. Premium features (advanced optimization, tax harvesting) require a subscription.

### Portfolio

**Q: Can I track multiple portfolios?**
A: Yes, you can create and manage multiple portfolios.

**Q: How do I add mutual funds?**
A: Add them like any other security. Search by scheme name or AMFI code.

**Q: What if my broker isn't supported?**
A: Use CSV import or manual entry for now. Request your broker via feedback.

### Optimization

**Q: How often should I run optimization?**
A: We recommend quarterly, or when your allocation drifts significantly from targets.

**Q: Why are some recommendations to sell winners?**
A: Rebalancing requires selling overweight positions. The optimizer considers total portfolio risk, not individual positions.

**Q: Does optimization consider transaction costs?**
A: Yes, brokerage and taxes are factored into recommendations.

### Tax

**Q: Is this sufficient for tax filing?**
A: Our reports provide data for ITR filing, but we recommend consulting a tax professional for complex situations.

**Q: How is LTCG calculated for pre-2018 holdings?**
A: We apply the grandfathering rule using FMV as of Jan 31, 2018.

**Q: Can I specify which tax lots to sell?**
A: Yes, you can use specific identification instead of FIFO.

### Technical

**Q: Why is my portfolio value different from broker?**
A: Prices update every 5 minutes during market hours. Small differences may occur.

**Q: Can I access via API?**
A: Yes, developers can use our REST API. See API documentation.

**Q: What browsers are supported?**
A: Chrome, Firefox, Safari, Edge (latest versions).

---

## Getting Help

### Support Channels

- **Email**: support@tensor-portfolio.com
- **Help Center**: help.tensor-portfolio.com
- **In-app Chat**: Click the chat icon (bottom right)

### Response Times

| Priority | Response |
|----------|----------|
| Critical (can't access account) | 4 hours |
| High (feature broken) | 24 hours |
| Normal (questions) | 48 hours |

### Feedback

We love hearing from users! Submit feedback:
- In-app: Click **Feedback** in menu
- Email: feedback@tensor-portfolio.com

---

*Last Updated: January 2024*
*Version: 1.0*
