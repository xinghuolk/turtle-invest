/**
 * 股票详情分析路由
 * 提供单股深度分析API
 */
const express = require('express');
const router = express.Router();
const analysisService = require('../services/analysisService');
const { strictLimiter } = require('../middleware/rateLimiter');
const {
  validateStockCode,
  validateTargetYield,
  validateGrowthFactor,
  validateYear,
  validateYears
} = require('../utils/validator');

/**
 * GET /api/analysis/:stockCode
 * 获取股票完整分析
 */
router.get('/analysis/:stockCode', async (req, res) => {
  try {
    // 验证和清理输入
    const stockCode = validateStockCode(req.params.stockCode);

    const analysis = await analysisService.getFullAnalysis(stockCode);

    if (!analysis) {
      return res.status(404).json({
        success: false,
        error: {
          code: 'STOCK_NOT_FOUND',
          message: `未找到股票: ${stockCode}`
        }
      });
    }

    res.json({
      success: true,
      data: analysis
    });
  } catch (error) {
    console.error('Analysis error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'ANALYSIS_ERROR',
        message: error.message
      }
    });
  }
});

/**
 * POST /api/analysis/:stockCode/valuation
 * 重新计算估值（参数调整）
 */
router.post('/analysis/:stockCode/valuation', async (req, res) => {
  try {
    // 验证和清理输入
    const stockCode = validateStockCode(req.params.stockCode);
    const targetYield = validateTargetYield(req.body.targetYield);
    const growthFactor = validateGrowthFactor(req.body.growthFactor);

    const valuation = await analysisService.recalculateValuation(
      stockCode,
      targetYield,
      growthFactor
    );

    if (!valuation) {
      return res.status(404).json({
        success: false,
        error: {
          code: 'STOCK_NOT_FOUND',
          message: `未找到股票: ${stockCode}`
        }
      });
    }

    res.json({
      success: true,
      data: valuation
    });
  } catch (error) {
    console.error('Valuation error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'VALUATION_ERROR',
        message: error.message
      }
    });
  }
});

/**
 * POST /api/analysis/:stockCode/backtest
 * 历史年份回测估值
 */
router.post('/analysis/:stockCode/backtest', strictLimiter, async (req, res) => {
  try {
    // 验证和清理输入
    const stockCode = validateStockCode(req.params.stockCode);
    const { year, years } = req.body;
    const targetYield = validateTargetYield(req.body.targetYield);
    const growthFactor = validateGrowthFactor(req.body.growthFactor);

    let result;

    if (years && Array.isArray(years) && years.length > 0) {
      // 批量回测多个年份
      const validatedYears = validateYears(years);
      result = await analysisService.backtestMultipleYears(
        stockCode,
        validatedYears,
        targetYield,
        growthFactor
      );
    } else if (year) {
      // 单年份回测
      const validatedYear = validateYear(year);
      result = await analysisService.backtestValuation(
        stockCode,
        validatedYear,
        targetYield,
        growthFactor
      );
    } else {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '请提供year或years参数'
        }
      });
    }

    if (!result) {
      return res.status(404).json({
        success: false,
        error: {
          code: 'STOCK_NOT_FOUND',
          message: `未找到股票: ${stockCode}`
        }
      });
    }

    res.json({
      success: true,
      data: result
    });
  } catch (error) {
    console.error('Backtest error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'BACKTEST_ERROR',
        message: error.message
      }
    });
  }
});

/**
 * GET /api/analysis/:stockCode/sensitivity
 * 敏感性分析：生成目标价矩阵
 */
router.get('/analysis/:stockCode/sensitivity', strictLimiter, async (req, res) => {
  try {
    // 验证和清理输入
    const stockCode = validateStockCode(req.params.stockCode);
    const targetYield = validateTargetYield(req.query.targetYield);
    const growthFactor = validateGrowthFactor(req.query.growthFactor);

    const sensitivity = await analysisService.sensitivityAnalysis(
      stockCode,
      targetYield,
      growthFactor
    );

    if (!sensitivity) {
      return res.status(404).json({
        success: false,
        error: {
          code: 'STOCK_NOT_FOUND',
          message: `未找到股票: ${stockCode}`
        }
      });
    }

    res.json({
      success: true,
      data: sensitivity
    });
  } catch (error) {
    console.error('Sensitivity analysis error:', error);
    res.status(500).json({
      success: false,
      error: {
        code: 'SENSITIVITY_ERROR',
        message: error.message
      }
    });
  }
});

module.exports = router;
