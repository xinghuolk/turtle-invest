/**
 * 输入验证和清理工具
 * 防止SQL注入、XSS等安全问题
 */

const { ValidationError } = require('./errors');

/**
 * 验证股票代码格式
 * 只允许数字和点号
 * @param {string} stockCode - 股票代码
 * @returns {string} 清理后的股票代码
 * @throws {ValidationError} 格式不正确
 */
function validateStockCode(stockCode) {
  if (!stockCode || typeof stockCode !== 'string') {
    throw new ValidationError('股票代码不能为空', '请提供有效的股票代码');
  }

  // 移除前后空格
  const trimmed = stockCode.trim();

  // 股票代码格式：6位数字 + 可选的 .SH 或 .SZ
  const stockCodePattern = /^\d{5,6}(\.(SH|SZ))?$/;

  if (!stockCodePattern.test(trimmed)) {
    throw new ValidationError(
      `Invalid stock code format: ${stockCode}`,
      '股票代码格式不正确（应为5-6位数字，如00001或600000.SH）'
    );
  }

  return trimmed;
}

/**
 * 验证和清理数字参数
 * @param {any} value - 待验证的值
 * @param {string} paramName - 参数名称
 * @param {object} options - 验证选项
 * @param {number} options.min - 最小值
 * @param {number} options.max - 最大值
 * @param {number} options.defaultValue - 默认值
 * @returns {number} 验证后的数字
 * @throws {ValidationError} 验证失败
 */
function validateNumber(value, paramName, options = {}) {
  const { min, max, defaultValue } = options;

  // 如果值为空且有默认值，返回默认值
  if ((value === undefined || value === null || value === '') && defaultValue !== undefined) {
    return defaultValue;
  }

  // 尝试转换为数字
  const num = parseFloat(value);

  if (isNaN(num)) {
    throw new ValidationError(
      `Invalid number for ${paramName}: ${value}`,
      `${paramName}必须是有效的数字`
    );
  }

  // 验证范围
  if (min !== undefined && num < min) {
    throw new ValidationError(
      `${paramName} is below minimum: ${num} < ${min}`,
      `${paramName}不能小于${min}`
    );
  }

  if (max !== undefined && num > max) {
    throw new ValidationError(
      `${paramName} exceeds maximum: ${num} > ${max}`,
      `${paramName}不能大于${max}`
    );
  }

  return num;
}

/**
 * 验证整数参数
 * @param {any} value - 待验证的值
 * @param {string} paramName - 参数名称
 * @param {object} options - 验证选项
 * @returns {number} 验证后的整数
 * @throws {ValidationError} 验证失败
 */
function validateInteger(value, paramName, options = {}) {
  const num = validateNumber(value, paramName, options);

  if (!Number.isInteger(num)) {
    throw new ValidationError(
      `${paramName} must be an integer: ${value}`,
      `${paramName}必须是整数`
    );
  }

  return num;
}

/**
 * 验证年份参数
 * @param {any} year - 年份
 * @returns {number} 验证后的年份
 * @throws {ValidationError} 验证失败
 */
function validateYear(year) {
  const currentYear = new Date().getFullYear();

  return validateInteger(year, '年份', {
    min: 2000,
    max: currentYear
  });
}

/**
 * 验证年份数组
 * @param {any} years - 年份数组
 * @returns {number[]} 验证后的年份数组
 * @throws {ValidationError} 验证失败
 */
function validateYears(years) {
  if (!Array.isArray(years)) {
    throw new ValidationError(
      'Years must be an array',
      '年份列表格式不正确'
    );
  }

  if (years.length === 0) {
    throw new ValidationError(
      'Years array is empty',
      '请至少提供一个年份'
    );
  }

  if (years.length > 20) {
    throw new ValidationError(
      'Too many years',
      '年份数量不能超过20个'
    );
  }

  return years.map(year => validateYear(year));
}

/**
 * 验证目标收益率
 * @param {any} targetYield - 目标收益率（0.01-0.20）
 * @returns {number} 验证后的收益率
 */
function validateTargetYield(targetYield) {
  return validateNumber(targetYield, '目标股息率', {
    min: 0.01,
    max: 0.20,
    defaultValue: 0.05
  });
}

/**
 * 验证增长系数
 * @param {any} growthFactor - 增长系数（0-2）
 * @returns {number} 验证后的增长系数
 */
function validateGrowthFactor(growthFactor) {
  return validateNumber(growthFactor, '增长系数', {
    min: 0,
    max: 2,
    defaultValue: 0.8
  });
}

/**
 * 清理字符串输入，防止XSS
 * @param {string} str - 待清理的字符串
 * @returns {string} 清理后的字符串
 */
function sanitizeString(str) {
  if (typeof str !== 'string') {
    return '';
  }

  // 移除HTML标签和特殊字符
  return str
    .trim()
    .replace(/[<>'"]/g, '') // 移除常见XSS字符
    .substring(0, 1000); // 限制长度
}

/**
 * 验证排序参数
 * @param {string} sortBy - 排序字段
 * @param {string[]} allowedFields - 允许的字段列表
 * @returns {string} 验证后的排序字段
 */
function validateSortBy(sortBy, allowedFields) {
  if (!sortBy) {
    return allowedFields[0]; // 返回默认第一个字段
  }

  const sanitized = sanitizeString(sortBy);

  if (!allowedFields.includes(sanitized)) {
    throw new ValidationError(
      `Invalid sort field: ${sortBy}`,
      `排序字段无效，允许的字段: ${allowedFields.join(', ')}`
    );
  }

  return sanitized;
}

/**
 * 验证排序方向
 * @param {string} order - 排序方向
 * @returns {string} 'asc' 或 'desc'
 */
function validateOrder(order) {
  if (!order) {
    return 'desc'; // 默认降序
  }

  const sanitized = sanitizeString(order).toLowerCase();

  if (!['asc', 'desc'].includes(sanitized)) {
    throw new ValidationError(
      `Invalid order: ${order}`,
      '排序方向必须是 asc 或 desc'
    );
  }

  return sanitized;
}

/**
 * 验证分页参数
 * @param {any} page - 页码
 * @param {any} limit - 每页数量
 * @returns {object} { page, limit }
 */
function validatePagination(page, limit) {
  return {
    page: validateInteger(page, '页码', { min: 1, defaultValue: 1 }),
    limit: validateInteger(limit, '每页数量', { min: 1, max: 100, defaultValue: 20 })
  };
}

module.exports = {
  validateStockCode,
  validateNumber,
  validateInteger,
  validateYear,
  validateYears,
  validateTargetYield,
  validateGrowthFactor,
  sanitizeString,
  validateSortBy,
  validateOrder,
  validatePagination
};
