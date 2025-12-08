/**
 * 股票筛选路由
 * 使用服务层封装数据访问逻辑
 */
const express = require('express');
const router = express.Router();
const stockScreenService = require('../services/stockScreenService');
const {
  validateNumber,
  validatePagination,
  validateSortBy,
  validateOrder,
  sanitizeString
} = require('../utils/validator');

/**
 * POST /api/screen
 * 股票筛选接口
 */
router.post('/screen', async (req, res) => {
  try {
    // 验证和清理输入
    const allowedSortFields = [
      'dividend_yield',
      'penetrating_yield',
      'health_score',
      'close_price',
      'payout_ratio',
      'cov_div',
      'buffer_months'
    ];

    const sortBy = validateSortBy(req.body.sort_by || 'dividend_yield', allowedSortFields);
    const sortOrder = validateOrder(req.body.sort_order || 'DESC');
    const { page, limit: pageSize } = validatePagination(req.body.page, req.body.page_size);

    // 验证数字参数
    const minPenetratingYield = req.body.min_penetrating_yield
      ? validateNumber(req.body.min_penetrating_yield, '穿透股息率', { min: 0, max: 1 })
      : undefined;

    const minDividendYield = req.body.min_dividend_yield
      ? validateNumber(req.body.min_dividend_yield, '股息率', { min: 0, max: 1 })
      : undefined;

    const minHealthScore = req.body.min_health_score
      ? validateNumber(req.body.min_health_score, '健康评分', { min: 0, max: 100 })
      : undefined;

    const minCovDiv = req.body.min_cov_div
      ? validateNumber(req.body.min_cov_div, '股息覆盖倍数', { min: 0, max: 100 })
      : undefined;

    const minBufferMonths = req.body.min_buffer_months
      ? validateNumber(req.body.min_buffer_months, '现金储备月数', { min: 0, max: 1000 })
      : undefined;

    // 清理字符串参数
    const market = req.body.market ? sanitizeString(req.body.market) : undefined;
    const industryL1 = req.body.industry_l1 ? sanitizeString(req.body.industry_l1) : undefined;
    const healthFlags = req.body.health_flags ? sanitizeString(req.body.health_flags) : undefined;
    const cashHealthFlag = req.body.cash_health_flag ? sanitizeString(req.body.cash_health_flag) : undefined;

    // 调用服务层
    const { total, stocks } = await stockScreenService.screenStocks(
      // 筛选条件
      {
        market,
        industry_l1: industryL1,
        min_penetrating_yield: minPenetratingYield,
        min_dividend_yield: minDividendYield,
        min_health_score: minHealthScore,
        health_flags: healthFlags,
        cash_health_flag: cashHealthFlag,
        min_cov_div: minCovDiv,
        min_buffer_months: minBufferMonths
      },
      // 分页
      { page, page_size: pageSize },
      // 排序
      { sort_by: sortBy, sort_order: sortOrder }
    );

    // 格式化响应
    const formattedStocks = stocks.map(stockScreenService.formatStockResponse);

    res.json({
      success: true,
      data: {
        total,
        page,
        pageSize,
        totalPages: Math.ceil(total / pageSize),
        stocks: formattedStocks
      }
    });
  } catch (error) {
    console.error('Screen error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'SCREEN_ERROR',
        message: error.message
      }
    });
  }
});

/**
 * GET /api/screen/options
 * 获取筛选选项（市场、行业列表）
 */
router.get('/screen/options', async (req, res) => {
  try {
    const options = await stockScreenService.getScreenOptions();

    res.json({
      success: true,
      data: options
    });
  } catch (error) {
    console.error('Options error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'OPTIONS_ERROR',
        message: error.message
      }
    });
  }
});

module.exports = router;
