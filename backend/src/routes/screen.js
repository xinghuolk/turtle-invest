/**
 * 股票筛选路由
 * 使用服务层封装数据访问逻辑
 */
const express = require('express');
const router = express.Router();
const stockScreenService = require('../services/stockScreenService');

/**
 * POST /api/screen
 * 股票筛选接口
 */
router.post('/screen', async (req, res) => {
  try {
    const {
      // 筛选条件
      market,
      industry_l1,
      min_penetrating_yield,
      min_dividend_yield,
      min_health_score,
      health_flags,
      cash_health_flag,
      min_cov_div,
      min_buffer_months,
      // 排序
      sort_by = 'dividend_yield',
      sort_order = 'DESC',
      // 分页
      page = 1,
      page_size = 50
    } = req.body;

    // 调用服务层
    const { total, stocks } = await stockScreenService.screenStocks(
      // 筛选条件
      {
        market,
        industry_l1,
        min_penetrating_yield,
        min_dividend_yield,
        min_health_score,
        health_flags,
        cash_health_flag,
        min_cov_div,
        min_buffer_months
      },
      // 分页
      { page, page_size },
      // 排序
      { sort_by, sort_order }
    );

    // 格式化响应
    const formattedStocks = stocks.map(stockScreenService.formatStockResponse);

    res.json({
      success: true,
      data: {
        total,
        page,
        pageSize: page_size,
        totalPages: Math.ceil(total / page_size),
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
