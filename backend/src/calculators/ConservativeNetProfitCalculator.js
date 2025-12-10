/**
 * 保守净利润计算器
 *
 * 算法说明:
 * - 单期口径: N_1 = N_last × conservative_factor (剔除一次性损益)
 * - 多期口径: N_2 = Median(近5年净利) × conservative_factor
 * - 取低: N_cons = min(N_1, N_2)
 */

const BaseCalculator = require('./BaseCalculator');

class ConservativeNetProfitCalculator extends BaseCalculator {
  /**
   * 计算保守净利润
   * @param {number[]} netProfits - 按时间倒序排列的净利润列表 [最新, 次新, ...]
   * @param {object} industryConfig - 行业配置
   * @returns {object|null} 计算结果
   */
  calculate(netProfits, industryConfig = {}) {
    if (!netProfits || netProfits.length === 0) {
      return null;
    }

    const factor = industryConfig.conservativeFactor || 0.80;

    // 过滤无效值
    const validProfits = netProfits.filter(p =>
      p !== null && p !== undefined && !isNaN(p)
    );

    if (validProfits.length === 0) {
      return null;
    }

    // 单期口径: 最新一期净利润 × 保守系数
    const nLast = validProfits[0];
    const n1 = nLast ? nLast * factor : null;

    // 多期口径: 近5年中位数 × 保守系数
    let n2 = null;
    if (validProfits.length >= 3) {
      // 取最近5年
      const profitsForMedian = validProfits.slice(0, 5);
      const medianProfit = this.calculateMedian(profitsForMedian);
      n2 = medianProfit * factor;
    }

    // 取低
    let nCons = null;
    let method = null;

    if (n1 !== null && n2 !== null) {
      nCons = Math.min(n1, n2);
      method = nCons === n1 ? '单期口径' : '多期口径';
    } else if (n1 !== null) {
      nCons = n1;
      method = '单期口径';
    } else if (n2 !== null) {
      nCons = n2;
      method = '多期口径';
    } else {
      return null;
    }

    return {
      nCons,
      n1,
      n2,
      method,
      factor
    };
  }

  /**
   * 从财务数据中提取净利润列表
   * @param {object[]} financials - 财务报表数据
   * @returns {number[]} 净利润列表
   */
  extractNetProfits(financials) {
    if (!financials || financials.length === 0) {
      return [];
    }

    return financials
      .map(f => f.net_profit || f.netProfit)
      .filter(p => p !== null && p !== undefined)
      .map(p => parseFloat(p));
  }
}

module.exports = ConservativeNetProfitCalculator;
