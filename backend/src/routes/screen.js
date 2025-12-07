const express = require('express');
const router = express.Router();
const { sequelize } = require('../config/database');
const { QueryTypes } = require('sequelize');

// 筛选API - 股票筛选
router.post('/screen', async (req, res) => {
  try {
    const {
      market,
      industry_l1,
      min_penetrating_yield,
      min_dividend_yield,
      min_health_score,
      health_flags,
      sort_by = 'dividend_yield',
      sort_order = 'DESC',
      page = 1,
      page_size = 50
    } = req.body;

    // 构建WHERE条件
    const conditions = [];
    const params = {};

    if (market) {
      conditions.push('market = :market');
      params.market = market;
    }

    if (industry_l1) {
      conditions.push('industry_l1 = :industry_l1');
      params.industry_l1 = industry_l1;
    }

    if (min_penetrating_yield) {
      conditions.push('penetrating_yield >= :min_penetrating_yield');
      params.min_penetrating_yield = min_penetrating_yield;
    }

    if (min_dividend_yield) {
      conditions.push('dividend_yield >= :min_dividend_yield');
      params.min_dividend_yield = min_dividend_yield;
    }

    if (min_health_score) {
      conditions.push('health_score_total >= :min_health_score');
      params.min_health_score = min_health_score;
    }

    if (health_flags && health_flags.length > 0) {
      conditions.push('health_flags && :health_flags');
      params.health_flags = health_flags;
    }

    const whereClause = conditions.length > 0 ? `WHERE ${conditions.join(' AND ')}` : '';

    // 允许的排序字段
    const allowedSortFields = [
      'penetrating_yield', 'dividend_yield', 'health_score_total',
      'roe_avg_3y', 'close_price', 'total_market_cap', 'stock_code'
    ];
    const sortField = allowedSortFields.includes(sort_by) ? sort_by : 'dividend_yield';
    const sortDirection = sort_order === 'ASC' ? 'ASC' : 'DESC';

    // 计算分页
    const offset = (page - 1) * page_size;

    // 查询总数
    const countSql = `
      SELECT COUNT(*) as total
      FROM calculated_indicators ci
      JOIN stocks s ON ci.stock_code = s.stock_code
      LEFT JOIN (
        SELECT stock_code, close_price, total_market_cap, pe_ttm, pb,
               ROW_NUMBER() OVER (PARTITION BY stock_code ORDER BY trade_date DESC) as rn
        FROM daily_quotes
      ) dq ON ci.stock_code = dq.stock_code AND dq.rn = 1
      ${whereClause}
    `;

    const countResult = await sequelize.query(countSql, {
      replacements: params,
      type: QueryTypes.SELECT
    });
    const total = parseInt(countResult[0].total);

    // 查询数据
    const dataSql = `
      SELECT
        s.stock_code,
        s.stock_name,
        s.market,
        s.industry_l1,
        s.industry_l2,
        dq.close_price,
        dq.total_market_cap,
        dq.pe_ttm,
        dq.pb,
        ci.penetrating_yield,
        ci.dividend_yield,
        ci.dividend_yield_avg_3y,
        ci.consecutive_dividend_years,
        ci.roe_avg_3y,
        ci.health_score_profitability,
        ci.health_score_solvency,
        ci.health_score_growth,
        ci.health_score_operation,
        ci.health_score_cashflow,
        ci.health_score_total,
        ci.health_flags,
        ci.calc_date
      FROM calculated_indicators ci
      JOIN stocks s ON ci.stock_code = s.stock_code
      LEFT JOIN (
        SELECT stock_code, close_price, total_market_cap, pe_ttm, pb,
               ROW_NUMBER() OVER (PARTITION BY stock_code ORDER BY trade_date DESC) as rn
        FROM daily_quotes
      ) dq ON ci.stock_code = dq.stock_code AND dq.rn = 1
      ${whereClause}
      ORDER BY ${sortField} ${sortDirection} NULLS LAST
      LIMIT :limit OFFSET :offset
    `;

    params.limit = page_size;
    params.offset = offset;

    const stocks = await sequelize.query(dataSql, {
      replacements: params,
      type: QueryTypes.SELECT
    });

    // 格式化返回数据
    const formattedStocks = stocks.map(stock => ({
      stockCode: stock.stock_code,
      stockName: stock.stock_name,
      market: stock.market,
      industryL1: stock.industry_l1,
      industryL2: stock.industry_l2,
      closePrice: stock.close_price ? parseFloat(stock.close_price) : null,
      totalMarketCap: stock.total_market_cap ? parseFloat(stock.total_market_cap) : null,
      peTtm: stock.pe_ttm ? parseFloat(stock.pe_ttm) : null,
      pb: stock.pb ? parseFloat(stock.pb) : null,
      penetratingYield: stock.penetrating_yield ? parseFloat(stock.penetrating_yield) : null,
      dividendYield: stock.dividend_yield ? parseFloat(stock.dividend_yield) : null,
      dividendYieldAvg3y: stock.dividend_yield_avg_3y ? parseFloat(stock.dividend_yield_avg_3y) : null,
      consecutiveDividendYears: stock.consecutive_dividend_years,
      roeAvg3y: stock.roe_avg_3y ? parseFloat(stock.roe_avg_3y) : null,
      healthScores: {
        profitability: stock.health_score_profitability,
        solvency: stock.health_score_solvency,
        growth: stock.health_score_growth,
        operation: stock.health_score_operation,
        cashflow: stock.health_score_cashflow,
        total: stock.health_score_total
      },
      healthFlags: stock.health_flags || [],
      calcDate: stock.calc_date
    }));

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

// 获取筛选选项（市场、行业列表）
router.get('/screen/options', async (req, res) => {
  try {
    const markets = await sequelize.query(
      'SELECT DISTINCT market FROM stocks WHERE status = $1 ORDER BY market',
      { bind: ['active'], type: QueryTypes.SELECT }
    );

    const industries = await sequelize.query(
      'SELECT DISTINCT industry_l1 FROM stocks WHERE status = $1 AND industry_l1 IS NOT NULL ORDER BY industry_l1',
      { bind: ['active'], type: QueryTypes.SELECT }
    );

    res.json({
      success: true,
      data: {
        markets: markets.map(m => m.market),
        industries: industries.map(i => i.industry_l1)
      }
    });
  } catch (error) {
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
