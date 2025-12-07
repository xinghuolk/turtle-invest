-- 006_create_data_change_log.sql
-- 数据变更追踪表

CREATE TABLE IF NOT EXISTS data_change_log (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,          -- 变更的表名
    record_id INTEGER,                         -- 变更的记录ID
    stock_code VARCHAR(10),                   -- 关联的股票代码
    operation VARCHAR(20) NOT NULL,           -- INSERT/UPDATE/DELETE

    -- 变更内容
    old_values JSONB,                         -- 变更前的值
    new_values JSONB,                         -- 变更后的值
    changed_fields TEXT[],                    -- 变更的字段列表

    -- 变更来源
    source VARCHAR(50),                       -- 数据来源: akshare/manual/system
    batch_id VARCHAR(50),                     -- 批次ID(用于批量导入)

    -- 时间戳
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_dcl_table ON data_change_log(table_name);
CREATE INDEX IF NOT EXISTS idx_dcl_stock_code ON data_change_log(stock_code);
CREATE INDEX IF NOT EXISTS idx_dcl_operation ON data_change_log(operation);
CREATE INDEX IF NOT EXISTS idx_dcl_created_at ON data_change_log(created_at);
CREATE INDEX IF NOT EXISTS idx_dcl_batch_id ON data_change_log(batch_id);

COMMENT ON TABLE data_change_log IS '数据变更追踪表-记录所有数据变更历史';

-- ===== 数据同步状态表 =====
CREATE TABLE IF NOT EXISTS sync_status (
    id SERIAL PRIMARY KEY,
    sync_type VARCHAR(50) NOT NULL,           -- 同步类型: stock_list/financial/dividend/quotes
    last_sync_time TIMESTAMP,                 -- 上次同步时间
    last_sync_status VARCHAR(20),             -- success/failed/running
    records_synced INTEGER DEFAULT 0,         -- 同步的记录数
    error_message TEXT,                       -- 错误信息

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE(sync_type)
);

-- 初始化同步状态
INSERT INTO sync_status (sync_type, last_sync_status) VALUES
    ('stock_list', 'pending'),
    ('financial_statements', 'pending'),
    ('dividend_records', 'pending'),
    ('daily_quotes', 'pending'),
    ('calculated_indicators', 'pending')
ON CONFLICT (sync_type) DO NOTHING;

COMMENT ON TABLE sync_status IS '数据同步状态表-追踪各类数据的同步状态';
