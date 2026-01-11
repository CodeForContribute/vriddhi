# Tensor Network Portfolio Optimization Platform

A production-grade portfolio optimization platform for Indian retail investors using tensor network methods (Matrix Product States) as the core mathematical engine.

## Features

- **Tensor Network Optimization**: Advanced portfolio optimization using Matrix Product States (MPS)
- **Tax-Aware Rebalancing**: STCG/LTCG optimization with grandfathering rules
- **Indian Market Focus**: NSE/BSE stocks, mutual funds, ETFs with SEBI compliance
- **Risk Analytics**: Factor models, regime detection, stress testing
- **Multi-Broker Support**: Integration with Zerodha, Upstox, Groww

## Quick Start

```bash
# Backend
cd tensor-portfolio
python -m venv venv
source venv/bin/activate
pip install -e .
uvicorn tensor_portfolio.api.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## License

MIT
# tensor-portfolio
