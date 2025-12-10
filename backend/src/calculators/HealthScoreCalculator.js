/**
 * 健康评分计算器
 *
 * 5维度评分 (0-100):
 * 1. 盈利能力: ROE, 利润质量
 * 2. 偿债能力: 资产负债率, 流动比率
 * 3. 成长能力: 营收增长, 利润增长
 * 4. 运营能力: 资产周转率
 * 5. 现金流能力: 穿透回报率, FCF收益率
 */

const BaseCalculator = require('./BaseCalculator');

class HealthScoreCalculator extends BaseCalculator {
  /**
   * 计算财务健康5维度评分
   * @param {object} indicators - 已计算的指标
   * @param {object[]} financials - 财务报表数据
   * @param {object} industryConfig - 行业配置
   * @returns {object} 健康评分
   */
  calculate(indicators, financials, industryConfig = {}) {
    const scores = {
      profitability: 50,
      solvency: 50,
      growth: 50,
      operation: 50,
      cashflow: 50
    };

    // ===== 1. 盈利能力评分 =====
    const roe = indicators.roeAvg3y || indicators.roe_avg_3y;
    const profitQuality = indicators.profitQuality || indicators.profit_quality;

    let roeScore = 50;
    if (roe) {
      if (roe >= 20) roeScore = 100;
      else if (roe >= 15) roeScore = 80;
      else if (roe >= 10) roeScore = 60;
      else if (roe >= 5) roeScore = 40;
      else roeScore = 20;
    }

    let qualityScore = 50;
    if (profitQuality) {
      if (profitQuality >= 1.0) qualityScore = 100;
      else if (profitQuality >= 0.8) qualityScore = 80;
      else if (profitQuality >= 0.6) qualityScore = 60;
      else if (profitQuality >= 0.4) qualityScore = 40;
      else qualityScore = 20;
    }

    scores.profitability = Math.round(roeScore * 0.6 + qualityScore * 0.4);

    // ===== 2. 偿债能力评分 =====
    let debtRatio = null;
    let currentRatio = null;

    if (financials && financials.length > 0) {
      const latest = financials[0];
      debtRatio = latest.asset_liability_ratio || latest.assetLiabilityRatio;
      currentRatio = latest.current_ratio || latest.currentRatio;
    }

    let debtScore = 50;
    if (debtRatio !== null && debtRatio !== undefined) {
      const drPct = parseFloat(debtRatio) < 1 ? parseFloat(debtRatio) * 100 : parseFloat(debtRatio);
      if (drPct <= 30) debtScore = 100;
      else if (drPct <= 40) debtScore = 80;
      else if (drPct <= 50) debtScore = 60;
      else if (drPct <= 60) debtScore = 40;
      else debtScore = 20;
    }

    let liquidityScore = 50;
    if (currentRatio !== null && currentRatio !== undefined) {
      const cr = parseFloat(currentRatio);
      if (cr >= 2.0) liquidityScore = 100;
      else if (cr >= 1.5) liquidityScore = 80;
      else if (cr >= 1.0) liquidityScore = 60;
      else if (cr >= 0.8) liquidityScore = 40;
      else liquidityScore = 20;
    }

    scores.solvency = Math.round(debtScore * 0.6 + liquidityScore * 0.4);

    // ===== 3. 成长能力评分 =====
    let revenueGrowth = indicators.revenueGrowth3y || indicators.revenue_growth_3y;
    let profitGrowth = indicators.profitGrowth3y || indicators.profit_growth_3y;

    // 从财务数据计算增长率
    if (revenueGrowth === null && financials && financials.length >= 3) {
      const revenues = financials.slice(0, 3)
        .map(f => f.revenue ? parseFloat(f.revenue) : null)
        .filter(r => r !== null);
      if (revenues.length >= 2 && revenues[revenues.length - 1] > 0) {
        revenueGrowth = this.calculateCAGR(
          revenues[revenues.length - 1],
          revenues[0],
          revenues.length - 1
        );
      }
    }

    if (profitGrowth === null && financials && financials.length >= 3) {
      const profits = financials.slice(0, 3)
        .map(f => f.net_profit ? parseFloat(f.net_profit) : null)
        .filter(p => p !== null && p > 0);
      if (profits.length >= 2 && profits[profits.length - 1] > 0) {
        profitGrowth = this.calculateCAGR(
          profits[profits.length - 1],
          profits[0],
          profits.length - 1
        );
      }
    }

    let revGrowthScore = 50;
    if (revenueGrowth !== null) {
      const rg = parseFloat(revenueGrowth) * 100;
      if (rg >= 20) revGrowthScore = 100;
      else if (rg >= 10) revGrowthScore = 80;
      else if (rg >= 5) revGrowthScore = 60;
      else if (rg >= 0) revGrowthScore = 40;
      else revGrowthScore = 20;
    }

    let profitGrowthScore = 50;
    if (profitGrowth !== null) {
      const pg = parseFloat(profitGrowth) * 100;
      if (pg >= 20) profitGrowthScore = 100;
      else if (pg >= 10) profitGrowthScore = 80;
      else if (pg >= 5) profitGrowthScore = 60;
      else if (pg >= 0) profitGrowthScore = 40;
      else profitGrowthScore = 20;
    }

    scores.growth = Math.round(revGrowthScore * 0.4 + profitGrowthScore * 0.6);

    // ===== 4. 运营能力评分 =====
    let assetTurnover = indicators.assetTurnover || indicators.asset_turnover;

    // 从财务数据估算
    if (assetTurnover === null && financials && financials.length > 0) {
      const latest = financials[0];
      const revenue = latest.revenue;
      const totalAssets = latest.total_assets || latest.totalAssets;
      if (revenue && totalAssets && parseFloat(totalAssets) > 0) {
        assetTurnover = parseFloat(revenue) / parseFloat(totalAssets);
      }
    }

    let turnoverScore = 50;
    if (assetTurnover !== null) {
      const at = parseFloat(assetTurnover);
      if (at >= 1.0) turnoverScore = 100;
      else if (at >= 0.7) turnoverScore = 80;
      else if (at >= 0.5) turnoverScore = 60;
      else if (at >= 0.3) turnoverScore = 40;
      else turnoverScore = 30;
    }

    scores.operation = turnoverScore;

    // ===== 5. 现金流能力评分 =====
    const py = indicators.penetratingYield || indicators.penetrating_yield;
    const fcfYield = indicators.fcfYield || indicators.fcf_yield;

    let pyScore = 50;
    if (py) {
      const pyPct = parseFloat(py);
      if (pyPct >= 10) pyScore = 100;
      else if (pyPct >= 7) pyScore = 80;
      else if (pyPct >= 5) pyScore = 60;
      else if (pyPct >= 3) pyScore = 40;
      else pyScore = 20;
    }

    let fcfScore = 50;
    if (fcfYield !== null && fcfYield !== undefined) {
      const fy = parseFloat(fcfYield) * 100;
      if (fy >= 8) fcfScore = 100;
      else if (fy >= 5) fcfScore = 80;
      else if (fy >= 3) fcfScore = 60;
      else if (fy >= 0) fcfScore = 40;
      else fcfScore = 20;
    }

    scores.cashflow = Math.round(pyScore * 0.6 + fcfScore * 0.4);

    // 计算综合得分 (加权平均)
    const weights = industryConfig.healthWeights || {
      profitability: 0.25,
      solvency: 0.20,
      growth: 0.20,
      operation: 0.15,
      cashflow: 0.20
    };

    const total = Math.round(
      scores.profitability * weights.profitability +
      scores.solvency * weights.solvency +
      scores.growth * weights.growth +
      scores.operation * weights.operation +
      scores.cashflow * weights.cashflow
    );

    return {
      healthScoreProfitability: scores.profitability,
      healthScoreSolvency: scores.solvency,
      healthScoreGrowth: scores.growth,
      healthScoreOperation: scores.operation,
      healthScoreCashflow: scores.cashflow,
      healthScoreTotal: total
    };
  }

  /**
   * 生成健康标志数组
   * @param {object} indicators - 指标数据
   * @param {object} cashHealth - 现金健康度数据
   * @returns {string[]} 健康标志数组
   */
  generateHealthFlags(indicators, cashHealth) {
    const flags = [];

    // 高ROE
    const roe = indicators.roeAvg3y || indicators.roe_avg_3y;
    if (roe && roe >= 15) {
      flags.push('high_roe');
    }

    // 稳定分红
    const consecutiveYears = indicators.consecutiveDividendYears || indicators.consecutive_dividend_years || 0;
    if (consecutiveYears && consecutiveYears >= 5) {
      flags.push('stable_dividend');
    }

    // 低负债
    const debtRatio = indicators.debtRatio || indicators.debt_ratio;
    if (debtRatio !== null && debtRatio !== undefined && debtRatio < 0.5) {
      flags.push('low_debt');
    }

    // 正向FCF
    const fcfYield = indicators.fcfYield || indicators.fcf_yield;
    if (fcfYield !== null && fcfYield !== undefined && fcfYield > 0) {
      flags.push('positive_fcf');
    }

    // 利润质量
    const profitQuality = indicators.profitQuality || indicators.profit_quality;
    if (profitQuality && profitQuality >= 0.8) {
      flags.push('profit_quality');
    }

    // 高穿透回报率
    const py = indicators.penetratingYield || indicators.penetrating_yield;
    if (py && py >= 5) {
      flags.push('high_penetrating_yield');
    }

    // 高股息率
    const dividendYield = indicators.dividendYield || indicators.dividend_yield;
    if (dividendYield && dividendYield >= 3) {
      flags.push('high_dividend_yield');
    }

    // 现金健康
    if (cashHealth && ['稳健', '健康'].includes(cashHealth.healthFlag || cashHealth.health_flag)) {
      flags.push('cash_healthy');
    }

    return flags;
  }
}

module.exports = HealthScoreCalculator;
