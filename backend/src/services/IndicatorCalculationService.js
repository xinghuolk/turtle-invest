/**
 * 指标计算服务
 * 整合所有计算器，提供统一的计算接口
 */

const { sequelize } = require('../config/database');
const IndustryConfigService = require('./IndustryConfigService');
const {
  PenetratingYieldCalculator,
  CashHealthCalculator,
  HealthScoreCalculator
} = require('../calculators');

class IndicatorCalculationService {
  constructor() {
    this.penetratingYieldCalculator = new PenetratingYieldCalculator();
    this.cashHealthCalculator = new CashHealthCalculator();
    this.healthScoreCalculator = new HealthScoreCalculator();
  }

  /**
   * 计算单只股票的所有指标
   * @param {string} stockCode - 股票代码 (支持 600519 或 600519.SH 格式)
   * @returns {object|null} 计算结果
   */
  async calculateStock(stockCode) {
    // 标准化股票代码 (支持带后缀和不带后缀两种格式)
    const baseCode = stockCode.split('.')[0];

    // 1. 获取股票基础信息 (支持两种格式匹配)
    const [stock] = await sequelize.query(`
      SELECT stock_code, stock_name, industry_l1, market, total_shares
      FROM stocks WHERE stock_code = :stockCode OR stock_code = :baseCode
    `, {
      replacements: { stockCode, baseCode },
      type: sequelize.QueryTypes.SELECT
    });

    if (!stock) {
      return null;
    }

    // 使用实际的股票代码
    const actualStockCode = stock.stock_code;

    const industry = stock.industry_l1 || 'default';

    // 2. 获取行业配置
    const industryConfig = await IndustryConfigService.getConfigByIndustryName(industry);

    // 3. 获取最新行情
    const [quote] = await sequelize.query(`
      SELECT close_price, total_market_cap, trade_date
      FROM daily_quotes
      WHERE stock_code = :actualStockCode
      ORDER BY trade_date DESC
      LIMIT 1
    `, {
      replacements: { actualStockCode },
      type: sequelize.QueryTypes.SELECT
    });

    if (!quote || !quote.total_market_cap) {
      return null;
    }

    // 4. 获取近5年财务数据
    const financials = await sequelize.query(`
      SELECT report_year, net_profit, net_profit_deducted, operating_cash_flow,
             free_cash_flow, roe, revenue, total_assets, total_liabilities,
             asset_liability_ratio, current_ratio,
             cash_and_equivalents, short_term_debt, long_term_debt,
             bonds_payable, current_portion_of_long_term_debt, interest_expense,
             buyback_amount
      FROM financial_statements
      WHERE stock_code = :actualStockCode AND report_type = 'annual'
      ORDER BY report_year DESC
      LIMIT 5
    `, {
      replacements: { actualStockCode },
      type: sequelize.QueryTypes.SELECT
    });

    if (!financials || financials.length === 0) {
      return null;
    }

    // 5. 获取分红数据
    const dividends = await sequelize.query(`
      SELECT
        d.dividend_year,
        d.cash_dividend,
        d.dividend_ratio,
        f.net_profit
      FROM dividend_records d
      LEFT JOIN financial_statements f ON d.stock_code = f.stock_code
          AND d.dividend_year = f.report_year AND f.report_type = 'annual'
      WHERE d.stock_code = :actualStockCode
      ORDER BY d.dividend_year DESC
    `, {
      replacements: { actualStockCode },
      type: sequelize.QueryTypes.SELECT
    });

    // 5.1 尝试从预计算数据获取支付率（作为fallback）
    let preCalculatedPayoutRatio = null;
    const [preCalc] = await sequelize.query(`
      SELECT payout_ratio FROM calculated_indicators
      WHERE stock_code = :actualStockCode
      ORDER BY calc_date DESC LIMIT 1
    `, {
      replacements: { actualStockCode },
      type: sequelize.QueryTypes.SELECT
    });
    if (preCalc && preCalc.payout_ratio) {
      preCalculatedPayoutRatio = parseFloat(preCalc.payout_ratio);
    }

    // 6. 计算穿透回报率
    const pyResult = this.penetratingYieldCalculator.calculateFromData(
      stock,
      financials,
      dividends,
      quote,
      industryConfig,
      { preCalculatedPayoutRatio }  // 传入预计算的支付率作为fallback
    );

    if (!pyResult) {
      return null;
    }

    // 7. 计算现金健康度
    const cashHealth = this.cashHealthCalculator.calculateFromFinancial(
      financials[0],
      pyResult.expectedDividend,
      industryConfig
    );

    // 8. 准备指标数据
    const indicators = {
      penetratingYield: pyResult.penetratingYield,
      dividendYield: pyResult.dividendYield,
      buybackYield: pyResult.buybackYield,
      rEff: pyResult.rEff,
      rEffSource: pyResult.rEffSource,
      ...this.calculateAdditionalIndicators(financials, quote)
    };

    // 9. 计算健康评分
    const healthScores = this.healthScoreCalculator.calculate(
      indicators,
      financials,
      industryConfig
    );

    // 10. 生成健康标志
    const healthFlags = this.healthScoreCalculator.generateHealthFlags(
      indicators,
      cashHealth
    );

    // 11. 组合结果
    return {
      stockCode: actualStockCode,
      calcDate: new Date().toISOString().split('T')[0],
      closePrice: parseFloat(quote.close_price) || null,
      totalMarketCap: parseFloat(quote.total_market_cap),

      // 穿透回报率相关
      penetratingYield: pyResult.penetratingYield,
      dividendYield: pyResult.dividendYield,
      buybackYield: pyResult.buybackYield,
      nCons: pyResult.nCons,
      nConsMethod: pyResult.nConsMethod,
      payoutRatio: pyResult.rEff,
      payoutRatioSource: pyResult.rEffSource,

      // 现金健康度
      rcf: cashHealth.rcf,
      cashReserve: cashHealth.cashReserve,
      covDiv: cashHealth.covDiv,
      bufferMonths: cashHealth.bufferMonths,
      cashHealthFlag: cashHealth.healthFlag,

      // 其他指标
      ...indicators,

      // 健康评分
      ...healthScores,
      healthFlags
    };
  }

  /**
   * 计算额外指标
   * @param {object[]} financials - 财务数据
   * @param {object} quote - 行情数据
   * @returns {object} 额外指标
   */
  calculateAdditionalIndicators(financials, quote) {
    const result = {};
    const latestFinancial = financials[0];
    const marketCap = parseFloat(quote.total_market_cap);

    // 3年平均净利润
    const netProfits = financials
      .slice(0, 3)
      .map(f => f.net_profit ? parseFloat(f.net_profit) : null)
      .filter(p => p !== null);
    if (netProfits.length > 0) {
      result.netProfitAvg3y = netProfits.reduce((a, b) => a + b, 0) / netProfits.length;
    }

    // 3年平均ROE
    const roes = financials
      .slice(0, 3)
      .map(f => f.roe ? parseFloat(f.roe) : null)
      .filter(r => r !== null);
    if (roes.length > 0) {
      result.roeAvg3y = roes.reduce((a, b) => a + b, 0) / roes.length;
    }

    // 利润质量 (CFO/净利润)
    if (latestFinancial.operating_cash_flow && latestFinancial.net_profit) {
      const np = parseFloat(latestFinancial.net_profit);
      if (np > 0) {
        result.profitQuality = parseFloat(latestFinancial.operating_cash_flow) / np;
      }
    }

    // FCF收益率
    if (latestFinancial.free_cash_flow && marketCap > 0) {
      result.fcfYield = (parseFloat(latestFinancial.free_cash_flow) / marketCap) * 100;
    }

    // 资产负债率
    if (latestFinancial.asset_liability_ratio) {
      result.debtRatio = parseFloat(latestFinancial.asset_liability_ratio);
    }

    return result;
  }

  /**
   * 实时计算指标（用于API请求）
   * @param {string} stockCode - 股票代码
   * @param {object} options - 选项
   * @returns {object|null} 计算结果
   */
  async calculateRealtime(stockCode, options = {}) {
    return this.calculateStock(stockCode);
  }

  /**
   * 批量计算所有股票
   * @returns {object} 计算统计
   */
  async calculateAllStocks() {
    const stocks = await sequelize.query(`
      SELECT stock_code, stock_name FROM stocks WHERE status = 'active'
    `, {
      type: sequelize.QueryTypes.SELECT
    });

    let successCount = 0;
    let errorCount = 0;
    const results = [];

    for (const stock of stocks) {
      try {
        const result = await this.calculateStock(stock.stock_code);
        if (result) {
          results.push(result);
          successCount++;
        } else {
          errorCount++;
        }
      } catch (error) {
        console.error(`计算 ${stock.stock_code} 失败:`, error.message);
        errorCount++;
      }
    }

    return {
      total: stocks.length,
      success: successCount,
      error: errorCount,
      results
    };
  }
}

module.exports = new IndicatorCalculationService();
