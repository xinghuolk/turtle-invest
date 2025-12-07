-- 007_create_views.sql
-- 创建物化视图和普通视图

-- ===== 最新指标物化视图 =====
-- 用于股票筛选，保存每只股票最新的计算指标
CREATE MATERIALIZED VIEW IF NOT EXISTS latest_indicators_view AS
SELECT DISTINCT ON (ci.stock_code)
    s.id AS stock_id,
    s.stock_code,
    s.stock_name,
    s.market,
    s.industry_l1,
    s.industry_l2,
    s.status,

    -- 最新行情
    dq.close_price,
    dq.total_market_cap,
    dq.float_market_cap,
    dq.pe_ttm,
    dq.pb,
    dq.trade_date AS quote_date,

    -- 穿透回报率
    ci.penetrating_yield,
    ci.owner_earnings,
    ci.owner_earnings_per_share,

    -- 分红指标
    ci.dividend_yield,
    ci.dividend_yield_avg_3y,
    ci.payout_ratio,
    ci.consecutive_dividend_years,

    -- 财务健康
    ci.roe_avg_3y,
    ci.debt_ratio,
    ci.profit_quality,
    ci.fcf_yield,

    -- 健康评分
    ci.health_score_profitability,
    ci.health_score_solvency,
    ci.health_score_growth,
    ci.health_score_operation,
    ci.health_score_cashflow,
    ci.health_score_total,
    ci.health_flags,

    -- 估值分位
    ci.pe_percentile,
    ci.pb_percentile,

    ci.calc_date,
    ci.updated_at

FROM stocks s
LEFT JOIN calculated_indicators ci ON s.stock_code = ci.stock_code
LEFT JOIN daily_quotes dq ON s.stock_code = dq.stock_code
WHERE s.status = 'active'
ORDER BY ci.stock_code, ci.calc_date DESC, dq.trade_date DESC;

-- 创建物化视图索引
CREATE UNIQUE INDEX IF NOT EXISTS idx_liv_stock_code ON latest_indicators_view(stock_code);
CREATE INDEX IF NOT EXISTS idx_liv_penetrating_yield ON latest_indicators_view(penetrating_yield DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_liv_dividend_yield ON latest_indicators_view(dividend_yield DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_liv_health_score ON latest_indicators_view(health_score_total DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_liv_market ON latest_indicators_view(market);
CREATE INDEX IF NOT EXISTS idx_liv_industry ON latest_indicators_view(industry_l1);
CREATE INDEX IF NOT EXISTS idx_liv_health_flags ON latest_indicators_view USING GIN(health_flags);

COMMENT ON MATERIALIZED VIEW latest_indicators_view IS '最新指标物化视图-用于股票筛选查询';

-- ===== 刷新物化视图的函数 =====
CREATE OR REPLACE FUNCTION refresh_latest_indicators()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY latest_indicators_view;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION refresh_latest_indicators IS '刷新最新指标物化视图';

-- ===== 分红统计视图 =====
CREATE OR REPLACE VIEW dividend_summary_view AS
SELECT
    s.stock_code,
    s.stock_name,
    COUNT(dr.id) AS total_dividend_count,
    SUM(dr.cash_dividend) AS total_cash_dividend,
    AVG(dr.cash_dividend) AS avg_cash_dividend,
    MAX(dr.dividend_year) AS last_dividend_year,
    MIN(dr.dividend_year) AS first_dividend_year,
    MAX(dr.dividend_year) - MIN(dr.dividend_year) + 1 AS dividend_year_span
FROM stocks s
LEFT JOIN dividend_records dr ON s.stock_code = dr.stock_code AND dr.status = 'completed'
GROUP BY s.stock_code, s.stock_name;

COMMENT ON VIEW dividend_summary_view IS '分红统计视图-汇总每只股票的分红历史';

-- ===== 财务趋势视图 =====
CREATE OR REPLACE VIEW financial_trend_view AS
SELECT
    stock_code,
    report_year,
    revenue,
    net_profit,
    roe,
    eps,
    -- 计算同比增长
    LAG(revenue, 1) OVER (PARTITION BY stock_code ORDER BY report_year) AS prev_revenue,
    LAG(net_profit, 1) OVER (PARTITION BY stock_code ORDER BY report_year) AS prev_net_profit,
    CASE
        WHEN LAG(revenue, 1) OVER (PARTITION BY stock_code ORDER BY report_year) > 0
        THEN (revenue - LAG(revenue, 1) OVER (PARTITION BY stock_code ORDER BY report_year))
             / LAG(revenue, 1) OVER (PARTITION BY stock_code ORDER BY report_year)
        ELSE NULL
    END AS revenue_growth_yoy,
    CASE
        WHEN LAG(net_profit, 1) OVER (PARTITION BY stock_code ORDER BY report_year) > 0
        THEN (net_profit - LAG(net_profit, 1) OVER (PARTITION BY stock_code ORDER BY report_year))
             / LAG(net_profit, 1) OVER (PARTITION BY stock_code ORDER BY report_year)
        ELSE NULL
    END AS profit_growth_yoy
FROM financial_statements
WHERE report_type = 'annual'
ORDER BY stock_code, report_year;

COMMENT ON VIEW financial_trend_view IS '财务趋势视图-展示财务指标同比变化';
