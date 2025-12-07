-- 001_create_stocks.sql
-- 股票基础信息表

CREATE TABLE IF NOT EXISTS stocks (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(10) NOT NULL UNIQUE,  -- 股票代码 如 000001
    stock_name VARCHAR(50) NOT NULL,          -- 股票名称
    market VARCHAR(10) NOT NULL,              -- 市场: SH/SZ/BJ
    industry_l1 VARCHAR(50),                  -- 一级行业
    industry_l2 VARCHAR(50),                  -- 二级行业
    list_date DATE,                           -- 上市日期
    delist_date DATE,                         -- 退市日期(NULL表示正常交易)
    total_shares BIGINT,                      -- 总股本(股)
    float_shares BIGINT,                      -- 流通股本(股)
    status VARCHAR(20) DEFAULT 'active',      -- 状态: active/suspended/delisted
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_stocks_code ON stocks(stock_code);
CREATE INDEX IF NOT EXISTS idx_stocks_market ON stocks(market);
CREATE INDEX IF NOT EXISTS idx_stocks_industry ON stocks(industry_l1);
CREATE INDEX IF NOT EXISTS idx_stocks_status ON stocks(status);

-- 添加注释
COMMENT ON TABLE stocks IS '股票基础信息表';
COMMENT ON COLUMN stocks.stock_code IS '股票代码';
COMMENT ON COLUMN stocks.stock_name IS '股票名称';
COMMENT ON COLUMN stocks.market IS '市场: SH-上海, SZ-深圳, BJ-北京';
COMMENT ON COLUMN stocks.industry_l1 IS '申万一级行业';
COMMENT ON COLUMN stocks.industry_l2 IS '申万二级行业';
