/**
 * 有效支付率计算器
 *
 * 算法说明:
 * - 优先级: 公告下限 > 历史中位×0.8 > 已有数据平均×0.8 > 0%
 * - 资金约束: r_eff = min(r_policy, FCF/N_cons)
 */

const BaseCalculator = require('./BaseCalculator');

class PayoutRatioCalculator extends BaseCalculator {
  /**
   * 计算有效支付率
   * @param {object[]} dividendRecords - 分红记录 [{cashDividend, payoutRatio, year}, ...]
   * @param {number} nCons - 保守净利润
   * @param {number} fcf - 自由现金流
   * @param {object} options - 选项
   * @param {number} options.policyRatio - 公告的分红政策下限(如有)
   * @param {number} options.officialRatio - 从第三方获取的官方支付率(同花顺等)
   * @param {object} industryConfig - 行业配置
   * @returns {object|null} 计算结果
   */
  calculate(dividendRecords, nCons, fcf, options = {}, industryConfig = {}) {
    if (!nCons || nCons <= 0) {
      return null;
    }

    const { policyRatio, officialRatio } = options;
    const defaultPayoutRatio = industryConfig.defaultPayoutRatio || 0.30;

    // 1. 确定政策支付率 r_policy
    let rPolicy = null;
    let source = null;

    // 最优先：外部获取的官方支付率
    if (officialRatio !== null && officialRatio !== undefined && officialRatio > 0) {
      rPolicy = officialRatio;
      source = '同花顺官方数据';
    }
    // 优先级1: 公告下限
    else if (policyRatio !== null && policyRatio !== undefined && policyRatio > 0) {
      rPolicy = policyRatio;
      source = '公告';
    }
    // 优先级2: 历史中位数 × 0.8
    else if (dividendRecords && dividendRecords.length >= 2) {
      const payoutRatios = dividendRecords
        .map(r => r.payoutRatio || r.payout_ratio)
        .filter(r => r !== null && r !== undefined && r > 0);

      if (payoutRatios.length >= 2) {
        const historicalMedian = this.calculateMedian(payoutRatios);
        rPolicy = historicalMedian * 0.8;
        source = '历史外推';
      }
    }

    // 优先级3: 单年数据平均×0.8
    if (rPolicy === null) {
      const validPayouts = [];
      if (dividendRecords) {
        for (const r of dividendRecords) {
          const payout = r.payoutRatio || r.payout_ratio;
          if (payout !== null && payout !== undefined && payout > 0) {
            validPayouts.push(payout);
          }
        }
      }

      if (validPayouts.length > 0) {
        const avgPayout = this.calculateAverage(validPayouts);
        rPolicy = avgPayout * 0.8;
        source = `历史平均(${validPayouts.length}年)`;
      } else {
        // 完全没有有效支付率数据，返回0
        rPolicy = 0.0;
        source = '无分红历史';
      }
    }

    // 2. 计算FCF约束的上限
    let rFcfLimit = null;
    if (fcf && fcf > 0 && nCons > 0) {
      rFcfLimit = fcf / nCons;
    }

    // 3. 资金约束: r_eff = min(r_policy, FCF/N_cons)
    let rEff;
    if (rFcfLimit !== null) {
      rEff = Math.min(rPolicy, rFcfLimit);
    } else {
      rEff = rPolicy;
    }

    // 上限为100%
    rEff = Math.min(rEff, 1.0);

    return {
      rEff,
      rPolicy,
      rFcfLimit,
      source
    };
  }

  /**
   * 从分红记录计算年度支付率
   * 处理港股一年多次分红的情况
   * @param {object[]} rawDividends - 原始分红记录
   * @param {object[]} financials - 财务数据(用于获取净利润)
   * @param {number} totalShares - 总股本
   * @returns {object[]} 年度分红记录
   */
  aggregateYearlyDividends(rawDividends, financials, totalShares) {
    if (!rawDividends || rawDividends.length === 0) {
      return [];
    }

    // 按年聚合
    const yearlyData = {};

    for (const d of rawDividends) {
      const year = d.dividend_year || d.dividendYear || d.year;
      const cashDividend = parseFloat(d.cash_dividend || d.cashDividend || 0);
      const divRatio = d.dividend_ratio || d.dividendRatio || d.payoutRatio;

      if (!yearlyData[year]) {
        yearlyData[year] = {
          year,
          cashDividend: 0,
          hasOfficialRatio: false,
          officialRatio: null
        };
      }

      // 累加每股分红
      yearlyData[year].cashDividend += cashDividend;

      // 如果有官方支付率，优先使用
      if (divRatio !== null && divRatio !== undefined && divRatio > 0 && !yearlyData[year].hasOfficialRatio) {
        yearlyData[year].officialRatio = parseFloat(divRatio);
        yearlyData[year].hasOfficialRatio = true;
      }
    }

    // 创建净利润映射
    const profitByYear = {};
    if (financials) {
      for (const f of financials) {
        const year = f.report_year || f.reportYear;
        const netProfit = f.net_profit || f.netProfit;
        if (year && netProfit) {
          profitByYear[year] = parseFloat(netProfit);
        }
      }
    }

    // 计算支付率
    const result = [];
    for (const year of Object.keys(yearlyData)) {
      const data = yearlyData[year];
      let payoutRatio = null;

      // 优先使用官方支付率
      if (data.hasOfficialRatio) {
        payoutRatio = data.officialRatio;
      }
      // 否则从累计分红计算
      else if (data.cashDividend > 0 && totalShares && profitByYear[year] && profitByYear[year] > 0) {
        const totalDividend = data.cashDividend * totalShares;
        payoutRatio = totalDividend / profitByYear[year];

        // 合理性验证
        if (payoutRatio > 2.0) {
          console.warn(`${year}年支付率异常高: ${(payoutRatio * 100).toFixed(2)}%`);
        }
      }

      result.push({
        year: parseInt(year),
        cashDividend: data.cashDividend,
        payoutRatio
      });
    }

    // 按年份倒序排列
    return result.sort((a, b) => b.year - a.year);
  }
}

module.exports = PayoutRatioCalculator;
