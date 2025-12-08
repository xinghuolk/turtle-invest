/**
 * 股票筛选服务层
 * 封装数据访问逻辑，使用物化视图提高查询性能
 */
const { sequelize } = require('../config/database');
const { QueryTypes } = require('sequelize');

// 允许的排序字段（白名单，防止SQL注入）
const ALLOWED_SORT_FIELDS = [
  'penetrating_yield', 'dividend_yield', 'health_score_total',
  'roe_avg_3y', 'close_price', 'total_market_cap', 'stock_code',
  'cash_health_flag', 'rcf', 'cash_reserve', 'cov_div', 'buffer_months'
];

/**
 * 构建筛选条件
 */
function buildWhereClause(filters) {
  const conditions = [];
  const params = {};

  if (filters.market) {
    conditions.push('market = :market');
    params.market = filters.market;
  }

  if (filters.industry_l1) {
    conditions.push('industry_l1 = :industry_l1');
    params.industry_l1 = filters.industry_l1;
  }

  if (filters.min_penetrating_yield != null) {
    conditions.push('penetrating_yield >= :min_penetrating_yield');
    params.min_penetrating_yield = filters.min_penetrating_yield;
  }

  if (filters.min_dividend_yield != null) {
    conditions.push('dividend_yield >= :min_dividend_yield');
    params.min_dividend_yield = filters.min_dividend_yield;
  }

  if (filters.min_health_score != null) {
    conditions.push('health_score_total >= :min_health_score');
    params.min_health_score = filters.min_health_score;
  }

  if (filters.health_flags && filters.health_flags.length > 0) {
    conditions.push('health_flags && :health_flags');
    params.health_flags = filters.health_flags;
  }

  // 现金健康度筛选
  if (filters.cash_health_flag) {
    conditions.push('cash_health_flag = :cash_health_flag');
    params.cash_health_flag = filters.cash_health_flag;
  }

  if (filters.min_cov_div != null) {
    conditions.push('cov_div >= :min_cov_div');
    params.min_cov_div = filters.min_cov_div;
  }

  if (filters.min_buffer_months != null) {
    conditions.push('buffer_months >= :min_buffer_months');
    params.min_buffer_months = filters.min_buffer_months;
  }

  return {
    whereClause: conditions.length > 0 ? `WHERE ${conditions.join(' AND ')}` : '',
    params
  };
}

/**
 * 验证并获取排序字段
 */
function getSortField(sortBy) {
  return ALLOWED_SORT_FIELDS.includes(sortBy) ? sortBy : 'dividend_yield';
}

/**
 * 筛选股票
 */
async function screenStocks(filters, pagination, sorting) {
  const { whereClause, params } = buildWhereClause(filters);
  const sortField = getSortField(sorting.sort_by);
  const sortDirection = sorting.sort_order === 'ASC' ? 'ASC' : 'DESC';
  const offset = (pagination.page - 1) * pagination.page_size;

  // 使用物化视图查询（已包含最新行情数据）
  const countSql = `
    SELECT COUNT(*) as total
    FROM latest_indicators_view
    ${whereClause}
  `;

  const dataSql = `
    SELECT
      stock_code,
      stock_name,
      market,
      industry_l1,
      industry_l2,
      close_price,
      total_market_cap,
      pe_ttm,
      pb,
      penetrating_yield,
      dividend_yield,
      dividend_yield_avg_3y,
      consecutive_dividend_years,
      roe_avg_3y,
      debt_ratio,
      profit_quality,
      fcf_yield,
      health_score_profitability,
      health_score_solvency,
      health_score_growth,
      health_score_operation,
      health_score_cashflow,
      health_score_total,
      health_flags,
      calc_date
    FROM latest_indicators_view
    ${whereClause}
    ORDER BY ${sortField} ${sortDirection} NULLS LAST
    LIMIT :limit OFFSET :offset
  `;

  params.limit = pagination.page_size;
  params.offset = offset;

  const [countResult, stocks] = await Promise.all([
    sequelize.query(countSql, { replacements: params, type: QueryTypes.SELECT }),
    sequelize.query(dataSql, { replacements: params, type: QueryTypes.SELECT })
  ]);

  return {
    total: parseInt(countResult[0].total),
    stocks
  };
}

/**
 * 获取筛选选项（市场、行业列表）
 */
async function getScreenOptions() {
  const [markets, industries] = await Promise.all([
    sequelize.query(
      `SELECT DISTINCT market FROM latest_indicators_view
       WHERE market IS NOT NULL ORDER BY market`,
      { type: QueryTypes.SELECT }
    ),
    sequelize.query(
      `SELECT DISTINCT industry_l1 FROM latest_indicators_view
       WHERE industry_l1 IS NOT NULL ORDER BY industry_l1`,
      { type: QueryTypes.SELECT }
    )
  ]);

  return {
    markets: markets.map(m => m.market),
    industries: industries.map(i => i.industry_l1)
  };
}

/**
 * 格式化股票数据为API响应格式
 */
function formatStockResponse(stock) {
  return {
    stockCode: stock.stock_code,
    stockName: stock.stock_name,
    market: stock.market,
    industryL1: stock.industry_l1,
    industryL2: stock.industry_l2,
    closePrice: stock.close_price ? parseFloat(stock.close_price) : null,
    totalMarketCap: stock.total_market_cap ? parseFloat(stock.total_market_cap) : null,
    peTtm: stock.pe_ttm ? parseFloat(stock.pe_ttm) : null,
    pb: stock.pb ? parseFloat(stock.pb) : null,
    penetratingYield: stock.penetrating_yield ? parseFloat(stock.penetrating_yield) : null,
    dividendYield: stock.dividend_yield ? parseFloat(stock.dividend_yield) : null,
    dividendYieldAvg3y: stock.dividend_yield_avg_3y ? parseFloat(stock.dividend_yield_avg_3y) : null,
    consecutiveDividendYears: stock.consecutive_dividend_years,
    roeAvg3y: stock.roe_avg_3y ? parseFloat(stock.roe_avg_3y) : null,
    debtRatio: stock.debt_ratio ? parseFloat(stock.debt_ratio) : null,
    profitQuality: stock.profit_quality ? parseFloat(stock.profit_quality) : null,
    fcfYield: stock.fcf_yield ? parseFloat(stock.fcf_yield) : null,
    healthScores: {
      profitability: stock.health_score_profitability,
      solvency: stock.health_score_solvency,
      growth: stock.health_score_growth,
      operation: stock.health_score_operation,
      cashflow: stock.health_score_cashflow,
      total: stock.health_score_total
    },
    healthFlags: stock.health_flags || [],
    calcDate: stock.calc_date
  };
}

module.exports = {
  screenStocks,
  getScreenOptions,
  formatStockResponse,
  ALLOWED_SORT_FIELDS
};
