/**
 * 计算器模块入口
 * 统一导出所有计算器
 */

const BaseCalculator = require('./BaseCalculator');
const ConservativeNetProfitCalculator = require('./ConservativeNetProfitCalculator');
const PayoutRatioCalculator = require('./PayoutRatioCalculator');
const PenetratingYieldCalculator = require('./PenetratingYieldCalculator');
const CashHealthCalculator = require('./CashHealthCalculator');
const HealthScoreCalculator = require('./HealthScoreCalculator');

module.exports = {
  BaseCalculator,
  ConservativeNetProfitCalculator,
  PayoutRatioCalculator,
  PenetratingYieldCalculator,
  CashHealthCalculator,
  HealthScoreCalculator
};
