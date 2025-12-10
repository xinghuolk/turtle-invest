-- 行业配置表
-- 存储各行业的计算参数配置

CREATE TABLE IF NOT EXISTS industry_config (
    id SERIAL PRIMARY KEY,
    industry_code VARCHAR(50) UNIQUE NOT NULL,
    industry_name VARCHAR(100) NOT NULL,
    -- 保守系数（用于计算保守净利润）
    conservative_factor DECIMAL(4,2) DEFAULT 0.80,
    -- 现金健康度阈值
    cov_div_min DECIMAL(4,2) DEFAULT 1.00,        -- 覆盖倍数最低要求
    buffer_months_min INTEGER DEFAULT 12,          -- 缓冲月数最低要求
    -- 健康评分权重（总和应为1.0）
    health_weight_profitability DECIMAL(3,2) DEFAULT 0.25,  -- 盈利能力
    health_weight_solvency DECIMAL(3,2) DEFAULT 0.20,       -- 偿债能力
    health_weight_growth DECIMAL(3,2) DEFAULT 0.20,         -- 成长能力
    health_weight_operation DECIMAL(3,2) DEFAULT 0.15,      -- 运营能力
    health_weight_cashflow DECIMAL(3,2) DEFAULT 0.20,       -- 现金流
    -- 默认支付率（无历史数据时使用）
    default_payout_ratio DECIMAL(4,2) DEFAULT 0.30,
    -- 说明
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建更新时间触发器
CREATE OR REPLACE FUNCTION update_industry_config_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trigger_update_industry_config_timestamp ON industry_config;
CREATE TRIGGER trigger_update_industry_config_timestamp
    BEFORE UPDATE ON industry_config
    FOR EACH ROW
    EXECUTE FUNCTION update_industry_config_timestamp();

-- 插入初始行业配置数据
INSERT INTO industry_config (industry_code, industry_name, conservative_factor, cov_div_min, buffer_months_min, default_payout_ratio, description) VALUES
-- 稳定型行业（保守系数高，现金要求低）
('utility', '公用事业', 0.85, 1.0, 12, 0.50, '收入稳定，现金流可预测'),
('bank', '银行', 0.80, 1.0, 12, 0.30, '监管严格，分红政策稳定'),
('insurance', '保险', 0.80, 1.0, 12, 0.30, '长周期业务，现金流稳定'),
('telecom', '通信服务', 0.85, 1.0, 12, 0.40, '基础设施类，收入稳定'),
('reits', 'REITs', 0.90, 1.0, 12, 0.90, '法定高分红，收入可预测'),

-- 消费型行业（保守系数中等）
('consumer', '食品饮料', 0.80, 1.2, 18, 0.40, '消费刚需，但需求有波动'),
('retail', '零售', 0.75, 1.2, 18, 0.35, '受经济周期影响中等'),
('healthcare', '医药', 0.80, 1.2, 18, 0.30, '研发投入大，但需求稳定'),
('household', '家电', 0.75, 1.2, 18, 0.35, '可选消费，有周期性'),

-- 周期型行业（保守系数低，现金要求高）
('cyclical', '周期行业', 0.65, 1.5, 24, 0.25, '强周期，盈利波动大'),
('steel', '钢铁', 0.60, 1.5, 24, 0.25, '强周期，产能过剩风险'),
('coal', '煤炭', 0.60, 1.5, 24, 0.30, '强周期，政策风险'),
('nonferrous', '有色金属', 0.60, 1.5, 24, 0.25, '大宗商品价格波动'),
('chemical', '化工', 0.65, 1.5, 24, 0.25, '周期性强，环保压力'),
('realestate', '房地产', 0.55, 2.0, 36, 0.20, '高杠杆，政策敏感'),
('construction', '建筑', 0.65, 1.5, 24, 0.25, '订单周期长，回款慢'),
('auto', '汽车', 0.65, 1.5, 24, 0.25, '可选消费+制造业周期'),

-- 成长型行业（保守系数低，不强调分红）
('tech', '科技', 0.70, 1.0, 12, 0.15, '高增长高波动，再投资优先'),
('internet', '互联网', 0.70, 1.0, 12, 0.10, '轻资产，但竞争激烈'),
('newenergy', '新能源', 0.65, 1.2, 18, 0.15, '政策驱动，技术迭代快'),

-- 默认配置
('default', '默认', 0.80, 1.0, 12, 0.30, '未匹配到具体行业时使用')
ON CONFLICT (industry_code) DO UPDATE SET
    industry_name = EXCLUDED.industry_name,
    conservative_factor = EXCLUDED.conservative_factor,
    cov_div_min = EXCLUDED.cov_div_min,
    buffer_months_min = EXCLUDED.buffer_months_min,
    default_payout_ratio = EXCLUDED.default_payout_ratio,
    description = EXCLUDED.description;

-- 创建行业名称映射表（用于将stocks表的industry_l1映射到配置）
CREATE TABLE IF NOT EXISTS industry_mapping (
    id SERIAL PRIMARY KEY,
    source_name VARCHAR(100) NOT NULL,      -- stocks表中的industry_l1值
    config_code VARCHAR(50) NOT NULL,        -- 对应的industry_config.industry_code
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_name)
);

-- 插入行业名称映射（根据实际数据调整）
INSERT INTO industry_mapping (source_name, config_code) VALUES
-- A股行业分类映射
('食品饮料', 'consumer'),
('白酒', 'consumer'),
('银行', 'bank'),
('保险', 'insurance'),
('证券', 'bank'),
('房地产', 'realestate'),
('公用事业', 'utility'),
('电力', 'utility'),
('煤炭', 'coal'),
('钢铁', 'steel'),
('有色金属', 'nonferrous'),
('化工', 'chemical'),
('医药生物', 'healthcare'),
('家用电器', 'household'),
('汽车', 'auto'),
('建筑装饰', 'construction'),
('通信', 'telecom'),
('计算机', 'tech'),
('电子', 'tech'),
('传媒', 'internet'),
('新能源', 'newenergy'),
('零售', 'retail'),
-- 港股行业分类映射
('地产', 'realestate'),
('金融', 'bank'),
('能源', 'utility'),
('REITs', 'reits')
ON CONFLICT (source_name) DO UPDATE SET
    config_code = EXCLUDED.config_code;

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_industry_config_code ON industry_config(industry_code);
CREATE INDEX IF NOT EXISTS idx_industry_mapping_source ON industry_mapping(source_name);

COMMENT ON TABLE industry_config IS '行业计算参数配置表';
COMMENT ON TABLE industry_mapping IS '行业名称到配置代码的映射表';
