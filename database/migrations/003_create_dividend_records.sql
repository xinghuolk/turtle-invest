-- 003_create_dividend_records.sql
-- 分红记录表

CREATE TABLE IF NOT EXISTS dividend_records (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(10) NOT NULL,
    announce_date DATE,                       -- 公告日期
    record_date DATE,                         -- 股权登记日
    ex_dividend_date DATE,                    -- 除权除息日
    payment_date DATE,                        -- 派息日
    dividend_year INTEGER NOT NULL,           -- 分红年度

    -- 分红方案
    cash_dividend DECIMAL(10, 4),             -- 每股现金分红(税前,元)
    stock_dividend DECIMAL(10, 4),            -- 每股送股(股)
    stock_transfer DECIMAL(10, 4),            -- 每股转增(股)

    -- 计算字段
    total_dividend_amount DECIMAL(20, 2),     -- 分红总额(万元)
    dividend_ratio DECIMAL(10, 4),            -- 分红比例(占净利润%)

    -- 状态
    status VARCHAR(20) DEFAULT 'announced',   -- announced/completed/cancelled

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_dr_stock_code ON dividend_records(stock_code);
CREATE INDEX IF NOT EXISTS idx_dr_year ON dividend_records(dividend_year);
CREATE INDEX IF NOT EXISTS idx_dr_ex_date ON dividend_records(ex_dividend_date);
CREATE INDEX IF NOT EXISTS idx_dr_composite ON dividend_records(stock_code, dividend_year);

-- 外键约束
ALTER TABLE dividend_records
ADD CONSTRAINT fk_dr_stock
FOREIGN KEY (stock_code) REFERENCES stocks(stock_code) ON DELETE CASCADE;

COMMENT ON TABLE dividend_records IS '分红记录表-存储历史分红数据';
COMMENT ON COLUMN dividend_records.cash_dividend IS '每10股现金分红(税前,元)';
COMMENT ON COLUMN dividend_records.dividend_ratio IS '分红占净利润比例';
