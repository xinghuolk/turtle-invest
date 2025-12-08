# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

"龟龟投资" (Turtle Investment) - A stock screening and value investment analysis system focused on **penetrating yield** (穿透回报率) and multi-dimensional financial health scoring.

Architecture: Three-tier system with Vue 3 frontend, Node.js/Express backend, Python/Flask data service, PostgreSQL database, and Redis cache.

## Core Concepts

### Penetrating Yield Model
The system's core metric that measures true shareholder returns more accurately than traditional dividend yield:
- Formula: `(净利润 + 折旧 - 资本支出) / 总市值`
- Considers cash-generating ability after accounting for capital expenditures
- Different industries have different conservative factors (utilities: 0.8, cyclicals: 0.65)

### 5-Dimensional Health Scoring
Financial health is evaluated across five dimensions (0-100 each):
1. **Profitability**: ROE, gross margin stability, profit quality
2. **Solvency**: Debt ratio, interest coverage, current ratio
3. **Growth**: Revenue and profit CAGR
4. **Operations**: Asset turnover, inventory turnover, receivables turnover
5. **Cash Flow**: FCF yield, operating cash flow quality

Total health score is weighted average used for stock screening.

### Cash Health Assessment
Two critical metrics for dividend safety:
- **Coverage Multiple**: Free Cash Flow / Dividend Amount
- **Buffer Months**: Cash Reserves / Monthly Dividend Amount

## Database Architecture

### Core Tables
- `stocks` - Basic stock information (code, name, market, industry, listing date)
- `financial_statements` - Income statement, balance sheet, cash flow data
- `dividend_records` - Historical dividend records and payout ratios
- `daily_quotes` - Daily price data with market cap, PE, PB
- `calculated_indicators` - **CRITICAL TABLE** storing all computed metrics (penetrating yield, health scores, cash health)

### Performance Optimization
- `latest_indicators_view` - Materialized view joining latest indicators + quotes + stock info
- Function `refresh_latest_indicators()` - Call after data updates
- 44 indexes including composite indexes and GIN indexes for array operations

### Data Flow
```
AKShare API → data_import.py → Raw tables → calculate_indicators.py → calculated_indicators → Materialized view → Backend API → Frontend
```

## Common Commands

### Frontend (Vue 3 + Vite)
```bash
cd frontend
npm install
npm run dev                # Development server at http://0.0.0.0:3010
npm run build             # Production build (updates Bulma colors + builds client)
npm run start             # Production server at port 5000
npm run test:tsc          # TypeScript type checking
```

### Backend (Node.js + Express)
```bash
cd backend
npm install
npm run dev               # Development with nodemon at http://localhost:3500
npm run start             # Production server
npm run test              # Run vitest tests
```

### Python Data Service (Flask + AKShare)
```bash
cd python-service
source venv/bin/activate  # Or create venv: python -m venv venv
pip install -r requirements.txt
python app.py             # Flask API server at http://localhost:5000
python data_import.py     # Import stock data from AKShare (22 A-shares + 8 HK stocks)
python calculate_indicators.py  # Compute all indicators and health scores
```

### Docker
```bash
docker-compose up -d      # Start postgres(5435), redis(6382), python-service(5000)
docker-compose logs -f python-data-service  # View service logs
docker-compose down       # Stop all services
```

### Database Operations
```bash
# Connect to PostgreSQL
PGPASSWORD=dev_password_2025 psql -h localhost -p 5435 -U postgres -d stock_screening

# Refresh materialized view after data updates
SELECT refresh_latest_indicators();
```

## Key API Endpoints

### Stock Screening
```
POST /api/screen
Body: {
  market?: 'SH' | 'SZ',
  industry_l1?: string,
  min_penetrating_yield?: number,
  min_dividend_yield?: number,
  min_health_score?: number,
  health_flags?: string[],  // e.g., ['high_roe', 'stable_dividend']
  sort_by?: string,         // e.g., 'penetrating_yield'
  sort_order?: 'ASC' | 'DESC',
  page?: number,
  page_size?: number
}
```

### Stock Analysis
```
GET /api/analysis/:stockCode  # Full analysis for single stock
POST /api/analysis/:code/valuation  # Recalculate valuation with custom parameters
  Body: { targetYield: 0.05, growthFactor: 0.8 }
```

### Python Data Service
```
GET /health                          # Service health check
GET /api/stock/list                  # All stocks in database
GET /api/financial/:code             # Financial statements (income/balance/cashflow)
GET /api/dividend/:code              # Dividend history
GET /api/daily/:code?period=daily    # OHLC data (daily/weekly/monthly)
POST /api/batch/financial            # Batch financial data retrieval
```

## Architecture Details

### Frontend Routing (File-based)
Uses `unplugin-vue-router` for automatic route generation from `/src/pages`:
- `/app/screen.vue` - Stock screening interface
- `/app/stock/[code].vue` - Stock detail page with charts and analysis
- Auto-imports: Vue composables, stores (Pinia), utils via `unplugin-auto-import`

### Backend Service Layer
- `stockScreenService.js` - Multi-criteria filtering with SQL injection protection (whitelist sort fields)
- `analysisService.js` - Stock analysis logic, valuation calculations with automatic PE fallback when database value is null

### Data Import Process
`data_import.py` contains:
- Sample stock list (22 A-shares + 8 HK stocks) - modify this list to add more stocks
- Batch import functions for financial statements, dividends, daily quotes
- Different APIs for A-shares vs HK stocks:
  - A-shares: `stock_zh_a_spot_em()` for PE/PB, `stock_financial_report_sina()` for financials
  - HK stocks: `stock_hk_financial_indicator_em()` for financial indicators

### Indicator Calculation Engine
`calculate_indicators.py` contains three core calculators:
1. `ConservativeNetProfitCalculator` - Single/multi-period conservative profit with industry-specific factors
2. `EffectivePayoutRatioCalculator` - Prioritizes policy floor > historical median×0.8 > industry reference (30%)
3. `CashHealthCalculator` - Computes coverage multiples and buffer months

## Important Implementation Notes

### PE/PB Data Collection
**Critical**: For A-shares, use field name "市盈率" (not "市盈率-动态") from `stock_zh_a_spot_em()` API.
See `data_import.py:446` for the correct implementation.

### Frontend External Access
Vite config at `frontend/vite.config.ts` sets `host: '0.0.0.0'` to allow access from external IPs (e.g., 192.168.10.250).

### SQL Injection Prevention
Backend uses:
- Sequelize parameterized queries
- Whitelist validation for `sort_by` fields
- Type checking for numeric parameters

### Stock Code Format
- A-shares: 6-digit code (e.g., '600519')
- HK stocks: 5-digit code (e.g., '01113')
- Database stores with market suffix: '600519.SH', '01113.HK'

## Testing Strategy

### Sample Stocks for Testing
- **A-share**: 贵州茅台 (600519.SH) - High-quality dividend stock
- **HK stock**: 领展房产基金 (00823.HK) - REIT with stable dividends
- **API test**: `/api/analysis/600519.SH` should return comprehensive data including auto-calculated PE

### Expected Behavior
- Detail page should show: 当前股价, 总市值, 总股本, 去年净利润, 股息支付率, 注销式回购, 增长系数, 市盈率(PE), 综合收益率
- PE auto-calculation fallback: `totalMarketCap / latestNetProfit` when database PE is null
- Buyback amount displayed from `financial_statements.buyback_amount` field

## Development Workflow

1. **Adding New Stocks**: Edit `data_import.py` sample stock list, run import script
2. **Data Updates**: Run `data_import.py` then `calculate_indicators.py`, then refresh materialized view
3. **API Changes**: Backend changes require restart (`npm run dev` with nodemon watches automatically)
4. **Frontend Changes**: Vite HMR updates automatically
5. **Schema Changes**: Add new migration SQL file in `database/migrations/`, run manually via psql

## Environment Configuration

Required `.env` file at project root:
```bash
DB_PASSWORD=dev_password_2025
POSTGRES_DB=stock_screening
POSTGRES_USER=postgres
NODE_ENV=development
```

## Critical Files

- `python-service/calculate_indicators.py` - Indicator calculation logic (modify here for new metrics)
- `backend/src/services/stockScreenService.js` - Screening logic and SQL query builder
- `frontend/src/pages/app/screen.vue` - Main screening interface
- `frontend/src/pages/app/stock/[code].vue` - Stock detail page
- `database/migrations/005_create_calculated_indicators.sql` - Core metrics table schema
