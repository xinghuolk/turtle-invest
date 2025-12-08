/**
 * 股票详情分析服务层
 * 提供单股深度分析数据
 */
const { sequelize } = require('../config/database');
const { QueryTypes } = require('sequelize');

/**
 * 获取股票基础信息和最新指标
 */
async function getStockDetail(stockCode) {
  const sql = `
    SELECT
      s.stock_code,
      s.stock_name,
      s.market,
      s.industry_l1,
      s.industry_l2,
      s.list_date,
      dq.close_price,
      dq.total_market_cap,
      dq.pe_ttm,
      dq.pb,
      dq.trade_date as quote_date,
      ci.penetrating_yield,
      ci.dividend_yield,
      ci.dividend_yield_avg_3y,
      ci.payout_ratio,
      ci.consecutive_dividend_years,
      ci.roe_avg_3y,
      ci.debt_ratio,
      ci.profit_quality,
      ci.fcf_yield,
      ci.revenue_growth_3y,
      ci.profit_growth_3y,
      ci.health_score_profitability,
      ci.health_score_solvency,
      ci.health_score_growth,
      ci.health_score_operation,
      ci.health_score_cashflow,
      ci.health_score_total,
      ci.health_flags,
      ci.rcf,
      ci.cash_reserve,
      ci.cov_div,
      ci.buffer_months,
      ci.cash_health_flag,
      ci.calc_date
    FROM stocks s
    LEFT JOIN (
      SELECT * FROM daily_quotes
      WHERE stock_code = :stockCode
      ORDER BY trade_date DESC LIMIT 1
    ) dq ON s.stock_code = dq.stock_code
    LEFT JOIN (
      SELECT * FROM calculated_indicators
      WHERE stock_code = :stockCode
      ORDER BY calc_date DESC LIMIT 1
    ) ci ON s.stock_code = ci.stock_code
    WHERE s.stock_code = :stockCode
  `;

  const result = await sequelize.query(sql, {
    replacements: { stockCode },
    type: QueryTypes.SELECT
  });

  return result[0] || null;
}

/**
 * 获取净利润趋势（近5年）
 */
async function getProfitTrend(stockCode) {
  const sql = `
    SELECT
      report_year,
      revenue,
      net_profit,
      operating_cash_flow,
      free_cash_flow,
      roe
    FROM financial_statements
    WHERE stock_code = :stockCode
      AND report_type = 'annual'
    ORDER BY report_year DESC
    LIMIT 5
  `;

  const result = await sequelize.query(sql, {
    replacements: { stockCode },
    type: QueryTypes.SELECT
  });

  // 按年份升序返回
  return result.reverse();
}

/**
 * 获取分红历史
 */
async function getDividendHistory(stockCode) {
  const sql = `
    SELECT
      dividend_year,
      cash_dividend,
      stock_dividend,
      total_dividend_amount,
      dividend_ratio,
      ex_dividend_date,
      payment_date
    FROM dividend_records
    WHERE stock_code = :stockCode
    ORDER BY dividend_year DESC
    LIMIT 10
  `;

  const result = await sequelize.query(sql, {
    replacements: { stockCode },
    type: QueryTypes.SELECT
  });

  return result;
}

/**
 * 计算可接受价格（估值）
 * @param {number} netProfit - 净利润（亿）
 * @param {number} payoutRatio - 股息支付率
 * @param {number} totalShares - 总股本（亿股）
 * @param {number} targetYield - 目标股息率
 * @param {number} growthFactor - 增长系数
 */
function calculateAcceptablePrice(netProfit, payoutRatio, totalShares, targetYield = 0.05, growthFactor = 0.8) {
  if (!netProfit || !totalShares || totalShares === 0) {
    return null;
  }

  // 保守净利润 = 净利润 × 增长系数
  const conservativeProfit = netProfit * growthFactor;

  // 预计分红 = 保守净利润 × 支付率
  const expectedDividend = conservativeProfit * (payoutRatio || 0.5);

  // 每股分红
  const dividendPerShare = expectedDividend / totalShares;

  // 可接受价格 = 每股分红 / 目标股息率
  const acceptablePrice = dividendPerShare / targetYield;

  return {
    conservativeProfit,
    expectedDividend,
    dividendPerShare,
    acceptablePrice,
    targetYield,
    growthFactor
  };
}

/**
 * 格式化股票详情响应
 */
function formatDetailResponse(detail, profitTrend, dividendHistory) {
  if (!detail) {
    return null;
  }

  // 计算总股本（亿股）
  const totalShares = detail.total_market_cap && detail.close_price
    ? detail.total_market_cap / detail.close_price / 100000000
    : null;

  // 获取最新年度净利润（亿）
  const latestProfit = profitTrend.length > 0
    ? parseFloat(profitTrend[profitTrend.length - 1].net_profit) / 100000000
    : null;

  // 计算默认可接受价格
  const valuation = calculateAcceptablePrice(
    latestProfit,
    detail.payout_ratio ? parseFloat(detail.payout_ratio) : 0.5,
    totalShares,
    0.05,  // 默认5%目标股息率
    0.8    // 默认0.8增长系数
  );

  return {
    // 基础信息
    basicInfo: {
      stockCode: detail.stock_code,
      stockName: detail.stock_name,
      market: detail.market,
      industryL1: detail.industry_l1,
      industryL2: detail.industry_l2,
      listDate: detail.list_date
    },
    // 行情数据
    quote: {
      closePrice: detail.close_price ? parseFloat(detail.close_price) : null,
      totalMarketCap: detail.total_market_cap ? parseFloat(detail.total_market_cap) : null,
      totalShares: totalShares,
      peTtm: detail.pe_ttm ? parseFloat(detail.pe_ttm) : null,
      pb: detail.pb ? parseFloat(detail.pb) : null,
      quoteDate: detail.quote_date
    },
    // 核心指标
    coreIndicators: {
      penetratingYield: detail.penetrating_yield ? parseFloat(detail.penetrating_yield) : null,
      dividendYield: detail.dividend_yield ? parseFloat(detail.dividend_yield) : null,
      dividendYieldAvg3y: detail.dividend_yield_avg_3y ? parseFloat(detail.dividend_yield_avg_3y) : null,
      payoutRatio: detail.payout_ratio ? parseFloat(detail.payout_ratio) : null,
      consecutiveDividendYears: detail.consecutive_dividend_years,
      roeAvg3y: detail.roe_avg_3y ? parseFloat(detail.roe_avg_3y) : null,
      debtRatio: detail.debt_ratio ? parseFloat(detail.debt_ratio) : null,
      profitQuality: detail.profit_quality ? parseFloat(detail.profit_quality) : null,
      fcfYield: detail.fcf_yield ? parseFloat(detail.fcf_yield) : null,
      revenueGrowth3y: detail.revenue_growth_3y ? parseFloat(detail.revenue_growth_3y) : null,
      profitGrowth3y: detail.profit_growth_3y ? parseFloat(detail.profit_growth_3y) : null
    },
    // 健康评分
    healthScores: {
      profitability: detail.health_score_profitability,
      solvency: detail.health_score_solvency,
      growth: detail.health_score_growth,
      operation: detail.health_score_operation,
      cashflow: detail.health_score_cashflow,
      total: detail.health_score_total
    },
    healthFlags: detail.health_flags || [],
    // 现金健康度
    cashHealth: {
      rcf: detail.rcf ? parseFloat(detail.rcf) : null,
      cashReserve: detail.cash_reserve ? parseFloat(detail.cash_reserve) : null,
      covDiv: detail.cov_div ? parseFloat(detail.cov_div) : null,
      bufferMonths: detail.buffer_months ? parseFloat(detail.buffer_months) : null,
      flag: detail.cash_health_flag
    },
    // 估值计算
    valuation: valuation ? {
      acceptablePrice: valuation.acceptablePrice,
      currentPrice: detail.close_price ? parseFloat(detail.close_price) : null,
      priceDiff: valuation.acceptablePrice && detail.close_price
        ? parseFloat(detail.close_price) - valuation.acceptablePrice
        : null,
      isOvervalued: valuation.acceptablePrice && detail.close_price
        ? parseFloat(detail.close_price) > valuation.acceptablePrice
        : null,
      params: {
        targetYield: valuation.targetYield,
        growthFactor: valuation.growthFactor,
        conservativeProfit: valuation.conservativeProfit,
        expectedDividend: valuation.expectedDividend,
        dividendPerShare: valuation.dividendPerShare
      }
    } : null,
    // 历史数据
    historicalData: {
      profitTrend: profitTrend.map(p => ({
        year: p.report_year,
        revenue: p.revenue ? parseFloat(p.revenue) : null,
        netProfit: p.net_profit ? parseFloat(p.net_profit) : null,
        operatingCashFlow: p.operating_cash_flow ? parseFloat(p.operating_cash_flow) : null,
        freeCashFlow: p.free_cash_flow ? parseFloat(p.free_cash_flow) : null,
        roe: p.roe ? parseFloat(p.roe) : null
      })),
      dividendHistory: dividendHistory.map(d => ({
        year: d.dividend_year,
        cashDividend: d.cash_dividend ? parseFloat(d.cash_dividend) : null,
        stockDividend: d.stock_dividend ? parseFloat(d.stock_dividend) : null,
        totalAmount: d.total_dividend_amount ? parseFloat(d.total_dividend_amount) : null,
        dividendRatio: d.dividend_ratio ? parseFloat(d.dividend_ratio) : null,
        exDividendDate: d.ex_dividend_date,
        paymentDate: d.payment_date
      }))
    },
    // 计算日期
    calcDate: detail.calc_date
  };
}

/**
 * 获取完整股票分析
 */
async function getFullAnalysis(stockCode) {
  const [detail, profitTrend, dividendHistory] = await Promise.all([
    getStockDetail(stockCode),
    getProfitTrend(stockCode),
    getDividendHistory(stockCode)
  ]);

  if (!detail) {
    return null;
  }

  return formatDetailResponse(detail, profitTrend, dividendHistory);
}

/**
 * 重新计算估值（参数调整）
 */
async function recalculateValuation(stockCode, targetYield, growthFactor) {
  const detail = await getStockDetail(stockCode);
  const profitTrend = await getProfitTrend(stockCode);

  if (!detail) {
    return null;
  }

  const totalShares = detail.total_market_cap && detail.close_price
    ? detail.total_market_cap / detail.close_price / 100000000
    : null;

  const latestProfit = profitTrend.length > 0
    ? parseFloat(profitTrend[profitTrend.length - 1].net_profit) / 100000000
    : null;

  const valuation = calculateAcceptablePrice(
    latestProfit,
    detail.payout_ratio ? parseFloat(detail.payout_ratio) : 0.5,
    totalShares,
    targetYield,
    growthFactor
  );

  return {
    stockCode,
    currentPrice: detail.close_price ? parseFloat(detail.close_price) : null,
    acceptablePrice: valuation?.acceptablePrice || null,
    priceDiff: valuation?.acceptablePrice && detail.close_price
      ? parseFloat(detail.close_price) - valuation.acceptablePrice
      : null,
    isOvervalued: valuation?.acceptablePrice && detail.close_price
      ? parseFloat(detail.close_price) > valuation.acceptablePrice
      : null,
    params: valuation ? {
      targetYield: valuation.targetYield,
      growthFactor: valuation.growthFactor,
      conservativeProfit: valuation.conservativeProfit,
      expectedDividend: valuation.expectedDividend,
      dividendPerShare: valuation.dividendPerShare
    } : null
  };
}

module.exports = {
  getStockDetail,
  getProfitTrend,
  getDividendHistory,
  getFullAnalysis,
  recalculateValuation,
  calculateAcceptablePrice
};
