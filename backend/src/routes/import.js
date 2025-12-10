/**
 * 股票导入路由
 * 代理请求到 Python 数据服务
 */
const express = require('express');
const router = express.Router();

const PYTHON_SERVICE_URL = process.env.PYTHON_SERVICE_URL || 'http://localhost:5000';

/**
 * GET /api/import/search
 * 搜索股票（根据代码或名称）
 */
router.get('/import/search', async (req, res) => {
  try {
    const { q, market = 'ALL' } = req.query;

    if (!q || q.trim().length === 0) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_QUERY',
          message: '请输入搜索关键词'
        }
      });
    }

    const url = `${PYTHON_SERVICE_URL}/api/search/stock?q=${encodeURIComponent(q)}&market=${market}`;
    const response = await fetch(url);
    const data = await response.json();

    res.json(data);
  } catch (error) {
    console.error('Search stock error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'SEARCH_ERROR',
        message: '搜索股票失败: ' + error.message
      }
    });
  }
});

/**
 * POST /api/import/stock
 * 导入单只股票数据
 */
router.post('/import/stock', async (req, res) => {
  try {
    const { stock_code, stock_name, market, industry_l1, industry_l2 } = req.body;

    if (!stock_code) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_CODE',
          message: '请提供股票代码'
        }
      });
    }

    const response = await fetch(`${PYTHON_SERVICE_URL}/api/import/stock`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        stock_code,
        stock_name,
        market,
        industry_l1,
        industry_l2
      })
    });

    const data = await response.json();

    // 转发 Python 服务的响应状态
    if (!data.success) {
      return res.status(response.status >= 400 ? response.status : 500).json(data);
    }

    res.json(data);
  } catch (error) {
    console.error('Import stock error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'IMPORT_ERROR',
        message: '导入股票失败: ' + error.message
      }
    });
  }
});

/**
 * GET /api/import/status/:code
 * 查询股票导入状态（检查是否已存在）
 */
router.get('/import/status/:code', async (req, res) => {
  try {
    const { code } = req.params;
    const { sequelize } = require('../config/database');

    // 检查股票是否存在
    const [results] = await sequelize.query(`
      SELECT
        s.stock_code,
        s.stock_name,
        s.market,
        s.industry_l1,
        (SELECT COUNT(*) FROM daily_quotes dq WHERE dq.stock_code = s.stock_code) as quote_count,
        (SELECT COUNT(*) FROM financial_statements fs WHERE fs.stock_code = s.stock_code) as financial_count,
        (SELECT COUNT(*) FROM dividend_records dr WHERE dr.stock_code = s.stock_code) as dividend_count,
        (SELECT COUNT(*) FROM calculated_indicators ci WHERE ci.stock_code = s.stock_code) as indicator_count
      FROM stocks s
      WHERE s.stock_code LIKE :code
    `, {
      replacements: { code: `%${code}%` }
    });

    if (results.length === 0) {
      return res.json({
        success: true,
        exists: false,
        message: '股票不存在于数据库中'
      });
    }

    const stock = results[0];
    res.json({
      success: true,
      exists: true,
      data: {
        stock_code: stock.stock_code,
        stock_name: stock.stock_name,
        market: stock.market,
        industry_l1: stock.industry_l1,
        data_status: {
          quotes: parseInt(stock.quote_count) || 0,
          financials: parseInt(stock.financial_count) || 0,
          dividends: parseInt(stock.dividend_count) || 0,
          indicators: parseInt(stock.indicator_count) || 0
        }
      }
    });
  } catch (error) {
    console.error('Check status error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'STATUS_ERROR',
        message: '查询状态失败: ' + error.message
      }
    });
  }
});

module.exports = router;
