/**
 * 股票详情分析服务层
 * 提供单股深度分析数据
 */
const { sequelize } = require('../config/database');
const { QueryTypes } = require('sequelize');
const IndicatorCalculationService = require('./IndicatorCalculationService');

/**
 * 获取支付率 - 直接从数据库的calculated_indicators表读取
 * 数据在calculate_indicators.py脚本中已经计算并存储
 *
 * @param {object} detail - 股票详情对象（包含payout_ratio字段）
 * @returns {number} 支付率（0-1之间）
 */
function getPayoutRatio(detail) {
  // 从calculated_indicators表中读取预先计算好的支付率
  // 该值在数据导入时已通过Python脚本计算：
  // - A股：优先使用同花顺官方数据（最近3年平均）
  // - 港股：从历史数据计算
  // - 无分红：返回0

  if (detail && detail.payout_ratio != null && detail.payout_ratio > 0) {
    return parseFloat(detail.payout_ratio);
  }

  // 如果没有数据，返回0（不使用默认值）
  return 0;
}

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
      ci.pe_ex_cash,
      ci.net_cash,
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
 * 获取净利润趋势（近5年，含回购数据）
 */
async function getProfitTrend(stockCode) {
  const sql = `
    SELECT
      report_year,
      revenue,
      net_profit,
      operating_cash_flow,
      free_cash_flow,
      roe,
      buyback_amount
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
 * @param {number} buybackAmount - 注销式回购金额（亿），MVP阶段默认为0
 */
function calculateAcceptablePrice(netProfit, payoutRatio, totalShares, targetYield = 0.05, growthFactor = 0.8, buybackAmount = 0) {
  if (!netProfit || !totalShares || totalShares === 0) {
    return null;
  }

  // 1. 保守净利润 = 净利润 × 增长系数
  const conservativeProfit = netProfit * growthFactor;

  // 2. 预计分红 = 保守净利润 × 支付率
  const expectedDividend = conservativeProfit * (payoutRatio || 0.5);

  // 3. 总现金回报 = 预计分红 + 注销式回购
  const totalReturn = expectedDividend + (buybackAmount || 0);

  // 4. 每股回报 = 总现金回报 / 总股本
  const dividendPerShare = totalReturn / totalShares;

  // 5. 可接受价格 = 每股回报 / 目标股息率
  const acceptablePrice = dividendPerShare / targetYield;

  return {
    conservativeProfit,
    expectedDividend,
    buybackAmount: buybackAmount || 0,
    totalReturn,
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

  // 获取最新年度回购金额（亿）
  const latestBuyback = profitTrend.length > 0 && profitTrend[profitTrend.length - 1].buyback_amount
    ? parseFloat(profitTrend[profitTrend.length - 1].buyback_amount) / 100000000
    : 0;

  // 从数据库获取预先计算好的支付率
  // 该值在calculate_indicators.py中已经计算并保存
  const smartPayoutRatio = getPayoutRatio(detail);

  // 计算默认可接受价格（自动使用回购数据）
  const valuation = calculateAcceptablePrice(
    latestProfit,
    smartPayoutRatio,
    totalShares,
    0.05,  // 默认5%目标股息率
    0.8,   // 默认0.8增长系数
    latestBuyback  // 自动使用最新年度回购金额
  );

  // 计算市盈率（如果数据库没有）
  let peTtm = detail.pe_ttm ? parseFloat(detail.pe_ttm) : null;
  if (!peTtm && profitTrend.length > 0 && detail.total_market_cap) {
    const latestNetProfit = parseFloat(profitTrend[profitTrend.length - 1].net_profit);
    if (latestNetProfit > 0) {
      peTtm = parseFloat(detail.total_market_cap) / latestNetProfit;
    }
  }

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
      peTtm,
      pb: detail.pb ? parseFloat(detail.pb) : null,
      quoteDate: detail.quote_date
    },
    // 核心指标
    coreIndicators: {
      penetratingYield: detail.penetrating_yield ? parseFloat(detail.penetrating_yield) : null,
      dividendYield: detail.dividend_yield ? parseFloat(detail.dividend_yield) : null,
      dividendYieldAvg3y: detail.dividend_yield_avg_3y ? parseFloat(detail.dividend_yield_avg_3y) : null,
      payoutRatio: smartPayoutRatio,  // 使用智能计算的支付率
      consecutiveDividendYears: detail.consecutive_dividend_years,
      roeAvg3y: detail.roe_avg_3y ? parseFloat(detail.roe_avg_3y) : null,
      debtRatio: detail.debt_ratio ? parseFloat(detail.debt_ratio) : null,
      profitQuality: detail.profit_quality ? parseFloat(detail.profit_quality) : null,
      fcfYield: detail.fcf_yield ? parseFloat(detail.fcf_yield) : null,
      revenueGrowth3y: detail.revenue_growth_3y ? parseFloat(detail.revenue_growth_3y) : null,
      profitGrowth3y: detail.profit_growth_3y ? parseFloat(detail.profit_growth_3y) : null,
      peExCash: detail.pe_ex_cash ? parseFloat(detail.pe_ex_cash) : null,
      netCash: detail.net_cash ? parseFloat(detail.net_cash) : null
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
        buybackAmount: valuation.buybackAmount,
        totalReturn: valuation.totalReturn,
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
        roe: p.roe ? parseFloat(p.roe) : null,
        buybackAmount: p.buyback_amount ? parseFloat(p.buyback_amount) : null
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

  // 获取最新年度回购金额（亿）
  const latestBuyback = profitTrend.length > 0 && profitTrend[profitTrend.length - 1].buyback_amount
    ? parseFloat(profitTrend[profitTrend.length - 1].buyback_amount) / 100000000
    : 0;

  const valuation = calculateAcceptablePrice(
    latestProfit,
    detail.payout_ratio ? parseFloat(detail.payout_ratio) : 0.5,
    totalShares,
    targetYield,
    growthFactor,
    latestBuyback  // 自动使用最新年度回购金额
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
      buybackAmount: valuation.buybackAmount,
      totalReturn: valuation.totalReturn,
      dividendPerShare: valuation.dividendPerShare
    } : null
  };
}

/**
 * 获取指定年份的财务数据
 */
async function getYearFinancials(stockCode, year) {
  const sql = `
    SELECT
      report_year,
      net_profit,
      buyback_amount
    FROM financial_statements
    WHERE stock_code = :stockCode
      AND report_type = 'annual'
      AND report_year = :year
    LIMIT 1
  `;

  const result = await sequelize.query(sql, {
    replacements: { stockCode, year },
    type: QueryTypes.SELECT
  });

  return result[0] || null;
}

/**
 * 获取指定年份年末的行情数据
 */
async function getYearEndQuote(stockCode, year) {
  const sql = `
    SELECT
      close_price,
      total_market_cap,
      trade_date
    FROM daily_quotes
    WHERE stock_code = :stockCode
      AND EXTRACT(YEAR FROM trade_date) = :year
    ORDER BY trade_date DESC
    LIMIT 1
  `;

  const result = await sequelize.query(sql, {
    replacements: { stockCode, year },
    type: QueryTypes.SELECT
  });

  return result[0] || null;
}

/**
 * 历史年份回测估值
 * @param {string} stockCode - 股票代码
 * @param {number} year - 回测年份
 * @param {number} targetYield - 目标股息率
 * @param {number} growthFactor - 增长系数
 */
async function backtestValuation(stockCode, year, targetYield = 0.05, growthFactor = 0.8) {
  const [detail, financials, yearEndQuote] = await Promise.all([
    getStockDetail(stockCode),
    getYearFinancials(stockCode, year),
    getYearEndQuote(stockCode, year)
  ]);

  if (!detail) {
    return null;
  }

  if (!financials) {
    return {
      stockCode,
      year,
      error: `未找到${year}年的财务数据`
    };
  }

  // 使用该年份年末的行情数据
  const closePrice = yearEndQuote?.close_price ? parseFloat(yearEndQuote.close_price) : null;
  let totalMarketCap = yearEndQuote?.total_market_cap ? parseFloat(yearEndQuote.total_market_cap) : null;

  // 计算总股本（如果历史数据没有市值，使用当前股本）
  let totalShares;
  if (totalMarketCap && closePrice) {
    totalShares = totalMarketCap / closePrice / 100000000;
  } else if (detail.total_market_cap && detail.close_price) {
    // 使用当前股本作为近似值
    totalShares = parseFloat(detail.total_market_cap) / parseFloat(detail.close_price) / 100000000;
  } else {
    totalShares = null;
  }

  // 获取该年度净利润和回购金额（亿）
  const netProfit = financials.net_profit
    ? parseFloat(financials.net_profit) / 100000000
    : null;
  const buybackAmount = financials.buyback_amount
    ? parseFloat(financials.buyback_amount) / 100000000
    : 0;

  // 获取当年的支付率（从calculated_indicators）
  const payoutSql = `
    SELECT payout_ratio FROM calculated_indicators
    WHERE stock_code = :stockCode
      AND EXTRACT(YEAR FROM calc_date) = :year
    ORDER BY calc_date DESC LIMIT 1
  `;
  const payoutResult = await sequelize.query(payoutSql, {
    replacements: { stockCode, year },
    type: QueryTypes.SELECT
  });
  const payoutRatio = payoutResult[0]?.payout_ratio
    ? parseFloat(payoutResult[0].payout_ratio)
    : (detail.payout_ratio ? parseFloat(detail.payout_ratio) : 0.5);

  const valuation = calculateAcceptablePrice(
    netProfit,
    payoutRatio,
    totalShares,
    targetYield,
    growthFactor,
    buybackAmount
  );

  return {
    stockCode,
    stockName: detail.stock_name,
    year,
    tradeDate: yearEndQuote?.trade_date || null,
    currentPrice: closePrice,
    acceptablePrice: valuation?.acceptablePrice || null,
    priceDiff: valuation?.acceptablePrice && closePrice
      ? closePrice - valuation.acceptablePrice
      : null,
    isOvervalued: valuation?.acceptablePrice && closePrice
      ? closePrice > valuation.acceptablePrice
      : null,
    params: valuation ? {
      targetYield: valuation.targetYield,
      growthFactor: valuation.growthFactor,
      netProfit,
      payoutRatio,
      conservativeProfit: valuation.conservativeProfit,
      expectedDividend: valuation.expectedDividend,
      buybackAmount: valuation.buybackAmount,
      totalReturn: valuation.totalReturn,
      totalShares,
      dividendPerShare: valuation.dividendPerShare
    } : null
  };
}

/**
 * 批量回测多个年份
 */
async function backtestMultipleYears(stockCode, years, targetYield = 0.05, growthFactor = 0.8) {
  const results = await Promise.all(
    years.map(year => backtestValuation(stockCode, year, targetYield, growthFactor))
  );
  return results.filter(r => r !== null);
}

/**
 * 敏感性分析：生成目标价矩阵
 * @param {string} stockCode - 股票代码
 * @param {number} targetYield - 目标股息率（默认5%）
 * @param {number} baseGrowthFactor - 基准增长系数（默认0.8）
 */
async function sensitivityAnalysis(stockCode, targetYield = 0.05, baseGrowthFactor = 0.8) {
  // 获取基础数据
  const detail = await getStockDetail(stockCode);
  const profitTrend = await getProfitTrend(stockCode);

  if (!detail || profitTrend.length === 0) {
    return null;
  }

  // 计算总股本
  const totalShares = detail.total_market_cap && detail.close_price
    ? detail.total_market_cap / detail.close_price / 100000000
    : null;

  // 获取最新年度净利润和回购金额
  const latestProfit = parseFloat(profitTrend[profitTrend.length - 1].net_profit) / 100000000;
  const latestBuyback = profitTrend[profitTrend.length - 1].buyback_amount
    ? parseFloat(profitTrend[profitTrend.length - 1].buyback_amount) / 100000000
    : 0;

  const payoutRatio = detail.payout_ratio ? parseFloat(detail.payout_ratio) : 0.5;

  // 定义变化范围
  const profitVariations = [-20, -10, 0, 10, 20]; // 利润变化百分比
  const payoutVariations = [-10, -5, 0, 5, 10];   // 派息率变化百分点

  // 生成目标价矩阵
  const targetPriceMatrix = [];

  profitVariations.forEach(profitChange => {
    const row = [];

    payoutVariations.forEach(payoutChange => {
      // 调整后的净利润
      const adjustedProfit = latestProfit * (1 + profitChange / 100);

      // 调整后的派息率（注意：这里是百分点变化，不是百分比变化）
      const adjustedPayoutRatio = Math.max(0, Math.min(1, payoutRatio + payoutChange / 100));

      // 计算目标价格
      const valuation = calculateAcceptablePrice(
        adjustedProfit,
        adjustedPayoutRatio,
        totalShares,
        targetYield,
        baseGrowthFactor,
        latestBuyback
      );

      row.push(valuation ? valuation.acceptablePrice : null);
    });

    targetPriceMatrix.push(row);
  });

  // 计算基准价格（无变化时）
  const baseValuation = calculateAcceptablePrice(
    latestProfit,
    payoutRatio,
    totalShares,
    targetYield,
    baseGrowthFactor,
    latestBuyback
  );

  return {
    stockCode,
    stockName: detail.stock_name,
    currentPrice: detail.close_price ? parseFloat(detail.close_price) : null,
    basePrice: baseValuation ? baseValuation.acceptablePrice : null,
    profitVariations,
    payoutVariations,
    targetPriceMatrix,
    params: {
      latestProfit,
      payoutRatio,
      targetYield,
      growthFactor: baseGrowthFactor,
      totalShares,
      buybackAmount: latestBuyback
    }
  };
}

/**
 * 实时计算股票指标（不依赖预计算数据）
 * @param {string} stockCode - 股票代码
 * @returns {object|null} 实时计算结果
 */
async function calculateRealtimeIndicators(stockCode) {
  return IndicatorCalculationService.calculateRealtime(stockCode);
}

/**
 * 获取完整股票分析（支持实时计算模式）
 * @param {string} stockCode - 股票代码
 * @param {boolean} useRealtime - 是否使用实时计算
 */
async function getFullAnalysisWithRealtime(stockCode, useRealtime = false) {
  if (useRealtime) {
    // 实时计算模式
    const realtimeResult = await calculateRealtimeIndicators(stockCode);
    if (!realtimeResult) {
      return null;
    }

    // 获取历史数据
    const [profitTrend, dividendHistory] = await Promise.all([
      getProfitTrend(stockCode),
      getDividendHistory(stockCode)
    ]);

    // 格式化实时计算结果
    return formatRealtimeResponse(realtimeResult, profitTrend, dividendHistory);
  }

  // 使用预计算数据（默认）
  return getFullAnalysis(stockCode);
}

/**
 * 格式化实时计算响应
 */
function formatRealtimeResponse(indicators, profitTrend, dividendHistory) {
  // 获取基础股票信息
  const totalShares = indicators.totalMarketCap && indicators.closePrice
    ? indicators.totalMarketCap / indicators.closePrice / 100000000
    : null;

  return {
    basicInfo: {
      stockCode: indicators.stockCode,
      stockName: null, // 需要从其他来源获取
      market: null,
      industryL1: null,
      industryL2: null,
      listDate: null
    },
    quote: {
      closePrice: indicators.closePrice,
      totalMarketCap: indicators.totalMarketCap,
      totalShares,
      peTtm: null,
      pb: null,
      quoteDate: null
    },
    coreIndicators: {
      penetratingYield: indicators.penetratingYield,
      dividendYield: indicators.dividendYield,
      buybackYield: indicators.buybackYield,
      payoutRatio: indicators.payoutRatio,
      payoutRatioSource: indicators.payoutRatioSource,
      consecutiveDividendYears: null,
      roeAvg3y: indicators.roeAvg3y,
      debtRatio: indicators.debtRatio,
      profitQuality: indicators.profitQuality,
      fcfYield: indicators.fcfYield,
      revenueGrowth3y: null,
      profitGrowth3y: null
    },
    healthScores: {
      profitability: indicators.healthScoreProfitability,
      solvency: indicators.healthScoreSolvency,
      growth: indicators.healthScoreGrowth,
      operation: indicators.healthScoreOperation,
      cashflow: indicators.healthScoreCashflow,
      total: indicators.healthScoreTotal
    },
    healthFlags: indicators.healthFlags || [],
    cashHealth: {
      rcf: indicators.rcf,
      cashReserve: indicators.cashReserve,
      covDiv: indicators.covDiv,
      bufferMonths: indicators.bufferMonths,
      flag: indicators.cashHealthFlag
    },
    valuation: null, // 实时模式暂不计算估值
    historicalData: {
      profitTrend: profitTrend.map(p => ({
        year: p.report_year,
        revenue: p.revenue ? parseFloat(p.revenue) : null,
        netProfit: p.net_profit ? parseFloat(p.net_profit) : null,
        operatingCashFlow: p.operating_cash_flow ? parseFloat(p.operating_cash_flow) : null,
        freeCashFlow: p.free_cash_flow ? parseFloat(p.free_cash_flow) : null,
        roe: p.roe ? parseFloat(p.roe) : null,
        buybackAmount: p.buyback_amount ? parseFloat(p.buyback_amount) : null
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
    calcDate: indicators.calcDate,
    calculationMode: 'realtime'
  };
}

module.exports = {
  getStockDetail,
  getProfitTrend,
  getDividendHistory,
  getFullAnalysis,
  getFullAnalysisWithRealtime,
  calculateRealtimeIndicators,
  recalculateValuation,
  calculateAcceptablePrice,
  backtestValuation,
  backtestMultipleYears,
  sensitivityAnalysis
};
