-- 005_create_calculated_indicators.sql
-- 计算指标表(核心业务表)

CREATE TABLE IF NOT EXISTS calculated_indicators (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(10) NOT NULL,
    calc_date DATE NOT NULL,                  -- 计算日期

    -- ===== 穿透回报率相关 =====
    penetrating_yield DECIMAL(10, 4),         -- 穿透回报率(核心指标)
    owner_earnings DECIMAL(20, 2),            -- 所有者盈余
    owner_earnings_per_share DECIMAL(10, 4),  -- 每股所有者盈余

    -- 穿透回报率计算组成
    net_profit_avg_3y DECIMAL(20, 2),         -- 近3年平均净利润
    capex_avg_3y DECIMAL(20, 2),              -- 近3年平均资本支出
    depreciation_avg_3y DECIMAL(20, 2),       -- 近3年平均折旧摊销

    -- ===== 分红相关 =====
    dividend_yield DECIMAL(10, 4),            -- 股息率
    dividend_yield_avg_3y DECIMAL(10, 4),     -- 近3年平均股息率
    dividend_yield_avg_5y DECIMAL(10, 4),     -- 近5年平均股息率
    payout_ratio DECIMAL(10, 4),              -- 分红率(占净利润)
    payout_ratio_avg_3y DECIMAL(10, 4),       -- 近3年平均分红率
    dividend_growth_rate DECIMAL(10, 4),      -- 分红增长率
    consecutive_dividend_years INTEGER,        -- 连续分红年数

    -- ===== 财务健康5维度 =====
    -- 1. 盈利能力
    roe_avg_3y DECIMAL(10, 4),                -- 近3年平均ROE
    gross_margin_stability DECIMAL(10, 4),    -- 毛利率稳定性
    profit_quality DECIMAL(10, 4),            -- 利润质量(经营现金流/净利润)

    -- 2. 偿债能力
    debt_ratio DECIMAL(10, 4),                -- 资产负债率
    interest_coverage DECIMAL(10, 4),         -- 利息覆盖倍数
    current_ratio DECIMAL(10, 4),             -- 流动比率

    -- 3. 成长能力
    revenue_growth_3y DECIMAL(10, 4),         -- 近3年营收复合增长率
    profit_growth_3y DECIMAL(10, 4),          -- 近3年利润复合增长率

    -- 4. 运营能力
    asset_turnover DECIMAL(10, 4),            -- 总资产周转率
    inventory_turnover DECIMAL(10, 4),        -- 存货周转率
    receivable_turnover DECIMAL(10, 4),       -- 应收账款周转率

    -- 5. 现金流能力
    fcf_yield DECIMAL(10, 4),                 -- 自由现金流收益率
    ocf_to_net_profit DECIMAL(10, 4),         -- 经营现金流/净利润
    cash_conversion_cycle DECIMAL(10, 2),     -- 现金转换周期(天)

    -- ===== 健康评分 =====
    health_score_profitability INTEGER,       -- 盈利能力评分(0-100)
    health_score_solvency INTEGER,            -- 偿债能力评分(0-100)
    health_score_growth INTEGER,              -- 成长能力评分(0-100)
    health_score_operation INTEGER,           -- 运营能力评分(0-100)
    health_score_cashflow INTEGER,            -- 现金流评分(0-100)
    health_score_total INTEGER,               -- 综合健康评分(0-100)

    -- ===== 健康标志 =====
    health_flags TEXT[],                      -- 健康标志数组
    -- 可能的值:
    -- 'high_roe': ROE>15%
    -- 'stable_dividend': 连续分红>=5年
    -- 'low_debt': 资产负债率<50%
    -- 'positive_fcf': 自由现金流为正
    -- 'profit_quality': 经营现金流/净利润>80%

    -- ===== 估值指标 =====
    pe_percentile DECIMAL(10, 4),             -- PE历史分位(近5年)
    pb_percentile DECIMAL(10, 4),             -- PB历史分位(近5年)
    ps_percentile DECIMAL(10, 4),             -- PS历史分位(近5年)

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(stock_code, calc_date)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_ci_stock_code ON calculated_indicators(stock_code);
CREATE INDEX IF NOT EXISTS idx_ci_calc_date ON calculated_indicators(calc_date);
CREATE INDEX IF NOT EXISTS idx_ci_penetrating_yield ON calculated_indicators(penetrating_yield DESC);
CREATE INDEX IF NOT EXISTS idx_ci_dividend_yield ON calculated_indicators(dividend_yield DESC);
CREATE INDEX IF NOT EXISTS idx_ci_health_score ON calculated_indicators(health_score_total DESC);
CREATE INDEX IF NOT EXISTS idx_ci_health_flags ON calculated_indicators USING GIN(health_flags);

-- 外键约束
ALTER TABLE calculated_indicators
ADD CONSTRAINT fk_ci_stock
FOREIGN KEY (stock_code) REFERENCES stocks(stock_code) ON DELETE CASCADE;

COMMENT ON TABLE calculated_indicators IS '计算指标表-存储穿透回报率等核心计算指标';
COMMENT ON COLUMN calculated_indicators.penetrating_yield IS '穿透回报率=所有者盈余/市值';
COMMENT ON COLUMN calculated_indicators.owner_earnings IS '所有者盈余=净利润+折旧-资本支出';
