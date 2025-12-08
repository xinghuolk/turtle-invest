/**
 * 股票详情分析路由
 * 提供单股深度分析API
 */
const express = require('express');
const router = express.Router();
const analysisService = require('../services/analysisService');

/**
 * GET /api/analysis/:stockCode
 * 获取股票完整分析
 */
router.get('/analysis/:stockCode', async (req, res) => {
  try {
    const { stockCode } = req.params;

    if (!stockCode) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '股票代码不能为空'
        }
      });
    }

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
    const { stockCode } = req.params;
    const { targetYield = 0.05, growthFactor = 0.8 } = req.body;

    // 参数验证
    if (targetYield < 0.01 || targetYield > 0.2) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '目标股息率应在1%-20%之间'
        }
      });
    }

    if (growthFactor < 0 || growthFactor > 2) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '增长系数应在0-2之间'
        }
      });
    }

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
router.post('/analysis/:stockCode/backtest', async (req, res) => {
  try {
    const { stockCode } = req.params;
    const { year, years, targetYield = 0.05, growthFactor = 0.8 } = req.body;

    // 参数验证
    if (targetYield < 0.01 || targetYield > 0.2) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '目标股息率应在1%-20%之间'
        }
      });
    }

    if (growthFactor < 0 || growthFactor > 2) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '增长系数应在0-2之间'
        }
      });
    }

    let result;

    if (years && Array.isArray(years) && years.length > 0) {
      // 批量回测多个年份
      if (years.length > 10) {
        return res.status(400).json({
          success: false,
          error: {
            code: 'INVALID_PARAM',
            message: '最多支持回测10个年份'
          }
        });
      }
      result = await analysisService.backtestMultipleYears(
        stockCode,
        years,
        targetYield,
        growthFactor
      );
    } else if (year) {
      // 单年份回测
      result = await analysisService.backtestValuation(
        stockCode,
        year,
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
router.get('/analysis/:stockCode/sensitivity', async (req, res) => {
  try {
    const { stockCode } = req.params;
    const { targetYield, growthFactor } = req.query;

    // 解析参数
    const parsedTargetYield = targetYield ? parseFloat(targetYield) : 0.05;
    const parsedGrowthFactor = growthFactor ? parseFloat(growthFactor) : 0.8;

    // 参数验证
    if (parsedTargetYield < 0.01 || parsedTargetYield > 0.2) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '目标股息率应在1%-20%之间'
        }
      });
    }

    if (parsedGrowthFactor < 0 || parsedGrowthFactor > 2) {
      return res.status(400).json({
        success: false,
        error: {
          code: 'INVALID_PARAM',
          message: '增长系数应在0-2之间'
        }
      });
    }

    const sensitivity = await analysisService.sensitivityAnalysis(
      stockCode,
      parsedTargetYield,
      parsedGrowthFactor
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
