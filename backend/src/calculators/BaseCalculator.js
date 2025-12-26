/**
 * 计算器基类
 * 提供通用的计算工具方法
 */
class BaseCalculator {
  /**
   * 计算中位数
   * @param {number[]} arr - 数字数组
   * @returns {number} 中位数
   */
  calculateMedian(arr) {
    if (!arr || arr.length === 0) return 0;

    const sorted = [...arr].filter(v => v !== null && v !== undefined && !isNaN(v)).sort((a, b) => a - b);
    if (sorted.length === 0) return 0;

    const mid = Math.floor(sorted.length / 2);
    return sorted.length % 2 !== 0
      ? sorted[mid]
      : (sorted[mid - 1] + sorted[mid]) / 2;
  }

  /**
   * 计算平均值
   * @param {number[]} arr - 数字数组
   * @returns {number} 平均值
   */
  calculateAverage(arr) {
    if (!arr || arr.length === 0) return 0;

    const valid = arr.filter(v => v !== null && v !== undefined && !isNaN(v));
    if (valid.length === 0) return 0;

    return valid.reduce((sum, v) => sum + v, 0) / valid.length;
  }

  /**
   * 计算标准差
   * @param {number[]} arr - 数字数组
   * @returns {number} 标准差
   */
  calculateStdDev(arr) {
    if (!arr || arr.length < 2) return 0;

    const avg = this.calculateAverage(arr);
    const squareDiffs = arr
      .filter(v => v !== null && v !== undefined && !isNaN(v))
      .map(v => Math.pow(v - avg, 2));

    if (squareDiffs.length < 2) return 0;

    const avgSquareDiff = squareDiffs.reduce((sum, v) => sum + v, 0) / squareDiffs.length;
    return Math.sqrt(avgSquareDiff);
  }

  /**
   * 计算复合年增长率 (CAGR)
   * @param {number} startValue - 起始值
   * @param {number} endValue - 结束值
   * @param {number} years - 年数
   * @returns {number} CAGR (小数形式，如0.1表示10%)
   */
  calculateCAGR(startValue, endValue, years) {
    // 基本验证：年数必须为正
    if (!years || years <= 0) return 0;
    // 基本验证：值不能为空
    if (startValue === null || startValue === undefined || endValue === null || endValue === undefined) return 0;
    // 基本验证：值不能为NaN
    if (isNaN(startValue) || isNaN(endValue)) return 0;

    // 防止接近零的除法（使用极小值阈值）
    const EPSILON = 1e-10;

    // 处理负值情况
    if (startValue < 0 && endValue < 0) {
      // 两个都是负数，计算亏损收窄/扩大
      if (Math.abs(startValue) < EPSILON) return 0;
      return Math.pow(endValue / startValue, 1 / years) - 1;
    }

    // 一正一负，无法计算有意义的CAGR
    if (startValue < 0 || endValue < 0) {
      return 0;
    }

    // 正常情况：两个都是正数
    if (startValue < EPSILON) return 0;
    return Math.pow(endValue / startValue, 1 / years) - 1;
  }

  /**
   * 安全除法，避免除以零
   * @param {number} numerator - 分子
   * @param {number} denominator - 分母
   * @param {number} defaultValue - 默认值
   * @returns {number} 结果
   */
  safeDivide(numerator, denominator, defaultValue = 0) {
    if (!denominator || denominator === 0) return defaultValue;
    if (numerator === null || numerator === undefined) return defaultValue;
    return numerator / denominator;
  }

  /**
   * 将百分比字符串转为数字
   * @param {string|number} value - 如 "52.5%" 或 52.5
   * @returns {number} 小数形式，如 0.525
   */
  parsePercentage(value) {
    if (value === null || value === undefined) return 0;

    if (typeof value === 'number') {
      // 如果已经是小数形式 (< 1)，直接返回
      if (Math.abs(value) < 1) return value;
      // 否则假设是百分比数字，转换为小数
      return value / 100;
    }

    if (typeof value === 'string') {
      // 移除百分号并转换
      const cleaned = value.replace(/%/g, '').trim();
      const num = parseFloat(cleaned);
      if (isNaN(num)) return 0;
      return num / 100;
    }

    return 0;
  }

  /**
   * 格式化为百分比字符串
   * @param {number} value - 小数值，如 0.525
   * @param {number} decimals - 小数位数
   * @returns {string} 如 "52.50%"
   */
  formatPercentage(value, decimals = 2) {
    if (value === null || value === undefined || isNaN(value)) return '-';
    return (value * 100).toFixed(decimals) + '%';
  }

  /**
   * 四舍五入到指定小数位
   * @param {number} value - 数值
   * @param {number} decimals - 小数位数
   * @returns {number} 结果
   */
  round(value, decimals = 2) {
    if (value === null || value === undefined || isNaN(value)) return 0;
    const factor = Math.pow(10, decimals);
    return Math.round(value * factor) / factor;
  }

  /**
   * 限制值在指定范围内
   * @param {number} value - 数值
   * @param {number} min - 最小值
   * @param {number} max - 最大值
   * @returns {number} 结果
   */
  clamp(value, min, max) {
    if (value === null || value === undefined || isNaN(value)) return min;
    return Math.min(Math.max(value, min), max);
  }
}

module.exports = BaseCalculator;
