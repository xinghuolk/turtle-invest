/**
 * 穿透回报率计算器
 *
 * 算法说明:
 * 穿透回报率 = 分红收益率 + 回购收益率
 * - 分红收益率 y_div = (N_cons × r_eff) / 市值
 * - 回购收益率 y_buyback = 回购金额 / 市值
 */

const BaseCalculator = require('./BaseCalculator');
const ConservativeNetProfitCalculator = require('./ConservativeNetProfitCalculator');
const PayoutRatioCalculator = require('./PayoutRatioCalculator');

class PenetratingYieldCalculator extends BaseCalculator {
  constructor() {
    super();
    this.conservativeCalculator = new ConservativeNetProfitCalculator();
    this.payoutCalculator = new PayoutRatioCalculator();
  }

  /**
   * 计算穿透回报率
   * @param {object} params - 计算参数
   * @param {number} params.marketCap - 总市值
   * @param {number[]} params.netProfits - 净利润数组(倒序)
   * @param {object[]} params.dividendRecords - 分红记录
   * @param {number} params.fcf - 自由现金流
   * @param {number} params.buybackAmount - 回购金额
   * @param {object} params.options - 额外选项
   * @param {object} industryConfig - 行业配置
   * @returns {object|null} 计算结果
   */
  calculate(params, industryConfig = {}) {
    const {
      marketCap,
      netProfits,
      dividendRecords,
      fcf,
      buybackAmount = 0,
      options = {}
    } = params;

    if (!marketCap || marketCap <= 0) {
      return null;
    }

    // 1. 计算保守净利润
    const nConsResult = this.conservativeCalculator.calculate(netProfits, industryConfig);
    if (!nConsResult) {
      return null;
    }

    const nCons = nConsResult.nCons;

    // 2. 计算有效支付率
    const rEffResult = this.payoutCalculator.calculate(
      dividendRecords,
      nCons,
      fcf,
      options,
      industryConfig
    );

    if (!rEffResult) {
      return {
        penetratingYield: 0,
        dividendYield: 0,
        buybackYield: 0,
        nCons,
        nConsMethod: nConsResult.method,
        rEff: 0,
        rEffSource: '无数据'
      };
    }

    const rEff = rEffResult.rEff;

    // 3. 计算分红收益率 (百分比)
    const dividendIncome = nCons * rEff;
    const dividendYield = (dividendIncome / marketCap) * 100;

    // 4. 计算回购收益率 (百分比)
    const buybackYield = buybackAmount > 0
      ? (buybackAmount / marketCap) * 100
      : 0;

    // 5. 穿透回报率 = 分红收益率 + 回购收益率
    const penetratingYield = dividendYield + buybackYield;

    return {
      penetratingYield: this.round(penetratingYield, 2),
      dividendYield: this.round(dividendYield, 2),
      buybackYield: this.round(buybackYield, 2),
      nCons,
      nConsMethod: nConsResult.method,
      conservativeFactor: nConsResult.factor,
      rEff,
      rEffSource: rEffResult.source,
      rPolicy: rEffResult.rPolicy,
      rFcfLimit: rEffResult.rFcfLimit,
      expectedDividend: dividendIncome
    };
  }

  /**
   * 从完整财务数据计算穿透回报率
   * @param {object} stock - 股票基础信息
   * @param {object[]} financials - 财务报表数据
   * @param {object[]} dividends - 分红记录
   * @param {object} quote - 最新行情
   * @param {object} industryConfig - 行业配置
   * @param {object} options - 额外选项
   * @param {number} options.preCalculatedPayoutRatio - 预计算的支付率(用作fallback)
   * @returns {object|null} 完整计算结果
   */
  calculateFromData(stock, financials, dividends, quote, industryConfig = {}, options = {}) {
    if (!financials || financials.length === 0) {
      return null;
    }

    if (!quote || !quote.total_market_cap) {
      return null;
    }

    // 提取净利润列表
    const netProfits = this.conservativeCalculator.extractNetProfits(financials);

    // 获取自由现金流
    const latestFinancial = financials[0];
    const fcf = latestFinancial.free_cash_flow
      ? parseFloat(latestFinancial.free_cash_flow)
      : null;

    // 获取回购金额（TTM口径：过去12个月）
    // 计算方法：当前年份的回购 + 上一年度回购的剩余月份部分
    // 简化处理：取当前年和上一年的回购总额，按月份比例计算TTM
    const currentYear = new Date().getFullYear();
    const currentMonth = new Date().getMonth() + 1; // 1-12

    let buybackAmount = 0;
    const buybackByYear = {};
    for (const f of financials) {
      if (f.buyback_amount && f.report_year) {
        buybackByYear[f.report_year] = parseFloat(f.buyback_amount);
      }
    }

    // TTM计算：当前年份已过月份的回购 + 上一年剩余月份的回购
    // 例如：2025年6月，TTM = 2025年回购×(6/12) + 2024年回购×(6/12)
    // 简化：如果有当前年数据，用当前年；否则用最近一年完整数据
    if (buybackByYear[currentYear]) {
      // 当前年有数据：按比例计算TTM
      const currentYearBuyback = buybackByYear[currentYear] || 0;
      const lastYearBuyback = buybackByYear[currentYear - 1] || 0;
      // 当前年按已过月份占比，上一年按剩余月份占比
      buybackAmount = currentYearBuyback + lastYearBuyback * ((12 - currentMonth) / 12);
    } else if (buybackByYear[currentYear - 1]) {
      // 只有上一年数据：直接使用（最近完整年度）
      buybackAmount = buybackByYear[currentYear - 1];
    } else {
      // 使用最新财报的回购数据
      buybackAmount = latestFinancial.buyback_amount
        ? parseFloat(latestFinancial.buyback_amount)
        : 0;
    }

    // 聚合年度分红记录
    const totalShares = stock.total_shares
      ? parseFloat(stock.total_shares)
      : null;
    const yearlyDividends = this.payoutCalculator.aggregateYearlyDividends(
      dividends,
      financials,
      totalShares
    );

    // 构建计算选项
    const calcOptions = {};
    // 如果有预计算的支付率，作为officialRatio传入
    if (options.preCalculatedPayoutRatio && options.preCalculatedPayoutRatio > 0) {
      calcOptions.officialRatio = options.preCalculatedPayoutRatio;
    }

    // 计算穿透回报率
    const result = this.calculate(
      {
        marketCap: parseFloat(quote.total_market_cap),
        netProfits,
        dividendRecords: yearlyDividends,
        fcf,
        buybackAmount,
        options: calcOptions
      },
      industryConfig
    );

    if (!result) {
      return null;
    }

    // 添加额外指标
    return {
      ...result,
      stockCode: stock.stock_code,
      closePrice: quote.close_price ? parseFloat(quote.close_price) : null,
      totalMarketCap: parseFloat(quote.total_market_cap),
      latestNetProfit: netProfits.length > 0 ? netProfits[0] : null
    };
  }
}

module.exports = PenetratingYieldCalculator;
