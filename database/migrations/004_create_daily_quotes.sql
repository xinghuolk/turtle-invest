-- 004_create_daily_quotes.sql
-- 每日行情表

CREATE TABLE IF NOT EXISTS daily_quotes (
    id SERIAL PRIMARY KEY,
    stock_code VARCHAR(10) NOT NULL,
    trade_date DATE NOT NULL,

    -- 价格数据
    open_price DECIMAL(10, 2),                -- 开盘价
    high_price DECIMAL(10, 2),                -- 最高价
    low_price DECIMAL(10, 2),                 -- 最低价
    close_price DECIMAL(10, 2),               -- 收盘价
    prev_close DECIMAL(10, 2),                -- 前收盘价

    -- 成交数据
    volume BIGINT,                            -- 成交量(股)
    amount DECIMAL(20, 2),                    -- 成交额(元)
    turnover_rate DECIMAL(10, 4),             -- 换手率

    -- 涨跌数据
    change_amount DECIMAL(10, 2),             -- 涨跌额
    change_pct DECIMAL(10, 4),                -- 涨跌幅
    amplitude DECIMAL(10, 4),                 -- 振幅

    -- 市值数据
    total_market_cap DECIMAL(20, 2),          -- 总市值(元)
    float_market_cap DECIMAL(20, 2),          -- 流通市值(元)

    -- 估值数据
    pe_ttm DECIMAL(10, 2),                    -- 市盈率TTM
    pe_static DECIMAL(10, 2),                 -- 静态市盈率
    pb DECIMAL(10, 2),                        -- 市净率
    ps_ttm DECIMAL(10, 2),                    -- 市销率TTM

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(stock_code, trade_date)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_dq_stock_code ON daily_quotes(stock_code);
CREATE INDEX IF NOT EXISTS idx_dq_trade_date ON daily_quotes(trade_date);
CREATE INDEX IF NOT EXISTS idx_dq_composite ON daily_quotes(stock_code, trade_date DESC);

-- 外键约束
ALTER TABLE daily_quotes
ADD CONSTRAINT fk_dq_stock
FOREIGN KEY (stock_code) REFERENCES stocks(stock_code) ON DELETE CASCADE;

-- 分区表设计建议(可选,用于大数据量)
-- 按年分区可以提高查询效率
COMMENT ON TABLE daily_quotes IS '每日行情表-存储历史行情数据';
