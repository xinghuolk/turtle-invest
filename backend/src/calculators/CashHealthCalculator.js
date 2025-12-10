/**
 * 现金健康度计算器
 *
 * 算法说明 (来自原始龟龟投资法):
 * - RCF = CFO - CapEx - 财务费用 (真实可支配现金流)
 * - 现金储备 = 总现金 - 有息负债
 * - 覆盖率: Cov_div = RCF / 预期分红现金
 * - 缓冲月数: Buffer_months = 现金储备 / (分红现金/12)
 * - 健康度: 稳健/健康/警示/不健康
 */

const BaseCalculator = require('./BaseCalculator');

class CashHealthCalculator extends BaseCalculator {
  /**
   * 计算现金健康度
   * @param {object} params - 计算参数
   * @param {number} params.cfo - 经营活动现金流
   * @param {number} params.capex - 资本支出 (正数)
   * @param {number} params.interestExpense - 财务费用 (正数为支出)
   * @param {number} params.cashAndEquivalents - 货币资金
   * @param {number} params.interestBearingDebt - 有息负债
   * @param {number} params.expectedDividend - 预期分红金额
   * @param {object} industryConfig - 行业配置
   * @returns {object} 计算结果
   */
  calculate(params, industryConfig = {}) {
    const {
      cfo,
      capex,
      interestExpense,
      cashAndEquivalents,
      interestBearingDebt,
      expectedDividend
    } = params;

    // 行业阈值
    const covDivMin = industryConfig.covDivMin || 1.0;
    const bufferMonthsMin = industryConfig.bufferMonthsMin || 12;

    // 计算 RCF (真实可支配现金流) = CFO - CapEx - 财务费用
    let rcf = null;
    if (cfo !== null && cfo !== undefined) {
      rcf = parseFloat(cfo);
      if (capex) {
        rcf -= Math.abs(parseFloat(capex));
      }
      // 财务费用：正数为支出，负数为利息收入
      if (interestExpense) {
        rcf -= parseFloat(interestExpense);
      }
    }

    // 计算现金储备 = 总现金 - 有息负债
    let cashReserve = null;
    if (cashAndEquivalents !== null && cashAndEquivalents !== undefined) {
      cashReserve = parseFloat(cashAndEquivalents);
      if (interestBearingDebt) {
        cashReserve -= parseFloat(interestBearingDebt);
      }
    }

    // 计算覆盖率 Cov_div = RCF / 预期分红
    let covDiv = null;
    if (rcf !== null && expectedDividend && expectedDividend > 0) {
      covDiv = rcf / expectedDividend;
    }

    // 计算缓冲月数 Buffer_months = 现金储备 / (月分红)
    let bufferMonths = null;
    if (cashReserve !== null && expectedDividend && expectedDividend > 0) {
      const monthlyDividend = expectedDividend / 12;
      bufferMonths = monthlyDividend > 0 ? cashReserve / monthlyDividend : null;
    }

    // 判断健康度
    const healthFlag = this.determineHealthFlag(covDiv, bufferMonths, covDivMin, bufferMonthsMin, cashReserve);

    return {
      rcf: rcf !== null ? this.round(rcf, 2) : null,
      cashReserve: cashReserve !== null ? this.round(cashReserve, 2) : null,
      covDiv: covDiv !== null ? this.round(covDiv, 2) : null,
      bufferMonths: bufferMonths !== null ? this.round(bufferMonths, 1) : null,
      healthFlag
    };
  }

  /**
   * 判断健康度标志
   * @param {number} covDiv - 覆盖率
   * @param {number} bufferMonths - 缓冲月数
   * @param {number} covDivMin - 覆盖率阈值
   * @param {number} bufferMonthsMin - 缓冲月数阈值
   * @param {number} cashReserve - 现金储备
   * @returns {string} 健康标志
   */
  determineHealthFlag(covDiv, bufferMonths, covDivMin, bufferMonthsMin, cashReserve) {
    if (covDiv !== null && bufferMonths !== null) {
      if (covDiv >= covDivMin * 1.2 && bufferMonths >= bufferMonthsMin * 1.5) {
        return '稳健';
      } else if (covDiv >= covDivMin && bufferMonths >= bufferMonthsMin) {
        return '健康';
      } else if (covDiv >= covDivMin * 0.8 || bufferMonths >= bufferMonthsMin * 0.8) {
        return '警示';
      }
    } else if (covDiv !== null) {
      // 只有覆盖率数据
      if (covDiv >= covDivMin * 1.2) {
        return '稳健';
      } else if (covDiv >= covDivMin) {
        return '健康';
      } else if (covDiv >= covDivMin * 0.8) {
        return '警示';
      }
    } else if (cashReserve !== null) {
      // 只有现金储备数据
      if (cashReserve > 0) {
        return '警示';  // 有现金但无覆盖率数据
      }
    }

    return '不健康';
  }

  /**
   * 从财务数据计算现金健康度
   * @param {object} financial - 最新财务数据
   * @param {number} expectedDividend - 预期分红金额
   * @param {object} industryConfig - 行业配置
   * @returns {object} 计算结果
   */
  calculateFromFinancial(financial, expectedDividend, industryConfig = {}) {
    if (!financial) {
      return {
        rcf: null,
        cashReserve: null,
        covDiv: null,
        bufferMonths: null,
        healthFlag: '不健康'
      };
    }

    // 获取经营现金流
    const cfo = financial.operating_cash_flow
      ? parseFloat(financial.operating_cash_flow)
      : null;

    // 估算资本支出 = CFO - FCF
    let capex = null;
    if (cfo !== null && financial.free_cash_flow) {
      capex = cfo - parseFloat(financial.free_cash_flow);
    }

    // 获取现金和有息负债数据
    const cashAndEquivalents = financial.cash_and_equivalents
      ? parseFloat(financial.cash_and_equivalents)
      : null;

    const interestExpense = financial.interest_expense
      ? parseFloat(financial.interest_expense)
      : null;

    // 有息负债 = 短期借款 + 长期借款 + 应付债券 + 一年内到期长债
    const debtComponents = [
      financial.short_term_debt ? parseFloat(financial.short_term_debt) : 0,
      financial.long_term_debt ? parseFloat(financial.long_term_debt) : 0,
      financial.bonds_payable ? parseFloat(financial.bonds_payable) : 0,
      financial.current_portion_of_long_term_debt ? parseFloat(financial.current_portion_of_long_term_debt) : 0
    ];
    const interestBearingDebt = debtComponents.reduce((sum, d) => sum + d, 0);

    return this.calculate(
      {
        cfo,
        capex,
        interestExpense,
        cashAndEquivalents,
        interestBearingDebt,
        expectedDividend
      },
      industryConfig
    );
  }
}

module.exports = CashHealthCalculator;
