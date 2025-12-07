-- 002_create_financial_statements.sql
-- 财务报表表(年度汇总)

CREATE TABLE IF NOT EXISTS financial_statements (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(10) NOT NULL,
    report_year INTEGER NOT NULL,             -- 报告年度
    report_type VARCHAR(20) DEFAULT 'annual', -- annual/q1/q2/q3

    -- 利润表核心数据
    revenue DECIMAL(20, 2),                   -- 营业收入
    net_profit DECIMAL(20, 2),                -- 净利润
    net_profit_deducted DECIMAL(20, 2),       -- 扣非净利润
    gross_profit_margin DECIMAL(10, 4),       -- 毛利率
    net_profit_margin DECIMAL(10, 4),         -- 净利率

    -- 资产负债表核心数据
    total_assets DECIMAL(20, 2),              -- 总资产
    total_liabilities DECIMAL(20, 2),         -- 总负债
    total_equity DECIMAL(20, 2),              -- 股东权益
    retained_earnings DECIMAL(20, 2),         -- 未分配利润

    -- 现金流量表核心数据
    operating_cash_flow DECIMAL(20, 2),       -- 经营活动现金流净额
    investing_cash_flow DECIMAL(20, 2),       -- 投资活动现金流净额
    financing_cash_flow DECIMAL(20, 2),       -- 筹资活动现金流净额
    free_cash_flow DECIMAL(20, 2),            -- 自由现金流

    -- 关键指标
    roe DECIMAL(10, 4),                       -- 净资产收益率
    roa DECIMAL(10, 4),                       -- 总资产收益率
    asset_liability_ratio DECIMAL(10, 4),     -- 资产负债率
    current_ratio DECIMAL(10, 4),             -- 流动比率
    quick_ratio DECIMAL(10, 4),               -- 速动比率

    -- 每股指标
    eps DECIMAL(10, 4),                       -- 每股收益
    bps DECIMAL(10, 4),                       -- 每股净资产
    ocf_per_share DECIMAL(10, 4),             -- 每股经营现金流

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(stock_code, report_year, report_type)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_fs_stock_code ON financial_statements(stock_code);
CREATE INDEX IF NOT EXISTS idx_fs_report_year ON financial_statements(report_year);
CREATE INDEX IF NOT EXISTS idx_fs_composite ON financial_statements(stock_code, report_year);

-- 外键约束
ALTER TABLE financial_statements
ADD CONSTRAINT fk_fs_stock
FOREIGN KEY (stock_code) REFERENCES stocks(stock_code) ON DELETE CASCADE;

COMMENT ON TABLE financial_statements IS '财务报表表-存储年度财务数据';
