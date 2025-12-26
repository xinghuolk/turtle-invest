/**
 * 行业配置服务
 * 管理和获取行业相关的计算参数
 */
const { sequelize } = require('../config/database');
const { redis } = require('../config/redis');

const CACHE_KEY_PREFIX = 'industry_config:';
const CACHE_TTL = 3600; // 1小时缓存

class IndustryConfigService {
  /**
   * 根据行业名称获取配置
   * @param {string} industryName - 行业名称（如 "食品饮料"）
   * @returns {object} 行业配置
   */
  async getConfigByIndustryName(industryName) {
    if (!industryName) {
      return this.getDefaultConfig();
    }

    // 尝试从缓存获取
    const cacheKey = `${CACHE_KEY_PREFIX}name:${industryName}`;
    try {
      const cached = await redis.get(cacheKey);
      if (cached) {
        try {
          return JSON.parse(cached);
        } catch (parseErr) {
          console.error('JSON parse error for cache:', cacheKey, parseErr.message);
          // 删除损坏的缓存
          await redis.del(cacheKey).catch(() => {});
        }
      }
    } catch (err) {
      console.error('Redis cache read error:', err.message);
    }

    // 从数据库查询映射关系
    const [mapping] = await sequelize.query(`
      SELECT ic.*
      FROM industry_mapping im
      JOIN industry_config ic ON im.config_code = ic.industry_code
      WHERE im.source_name = :industryName
    `, {
      replacements: { industryName },
      type: sequelize.QueryTypes.SELECT
    });

    const config = mapping || await this.getDefaultConfig();

    // 写入缓存
    try {
      await redis.setex(cacheKey, CACHE_TTL, JSON.stringify(config));
    } catch (err) {
      console.warn('Redis cache write error:', err.message);
    }

    return this.formatConfig(config);
  }

  /**
   * 根据行业代码获取配置
   * @param {string} industryCode - 行业代码（如 "consumer"）
   * @returns {object} 行业配置
   */
  async getConfigByCode(industryCode) {
    if (!industryCode) {
      return this.getDefaultConfig();
    }

    // 尝试从缓存获取
    const cacheKey = `${CACHE_KEY_PREFIX}code:${industryCode}`;
    try {
      const cached = await redis.get(cacheKey);
      if (cached) {
        try {
          return JSON.parse(cached);
        } catch (parseErr) {
          console.error('JSON parse error for cache:', cacheKey, parseErr.message);
          await redis.del(cacheKey).catch(() => {});
        }
      }
    } catch (err) {
      console.error('Redis cache read error:', err.message);
    }

    // 从数据库查询
    const [config] = await sequelize.query(`
      SELECT * FROM industry_config WHERE industry_code = :industryCode
    `, {
      replacements: { industryCode },
      type: sequelize.QueryTypes.SELECT
    });

    const result = config || await this.getDefaultConfig();

    // 写入缓存
    try {
      await redis.setex(cacheKey, CACHE_TTL, JSON.stringify(result));
    } catch (err) {
      console.warn('Redis cache write error:', err.message);
    }

    return this.formatConfig(result);
  }

  /**
   * 获取默认配置
   * @returns {object} 默认行业配置
   */
  async getDefaultConfig() {
    const cacheKey = `${CACHE_KEY_PREFIX}default`;

    try {
      const cached = await redis.get(cacheKey);
      if (cached) {
        try {
          return JSON.parse(cached);
        } catch (parseErr) {
          console.error('JSON parse error for cache:', cacheKey, parseErr.message);
          await redis.del(cacheKey).catch(() => {});
        }
      }
    } catch (err) {
      console.error('Redis cache read error:', err.message);
    }

    const [config] = await sequelize.query(`
      SELECT * FROM industry_config WHERE industry_code = 'default'
    `, {
      type: sequelize.QueryTypes.SELECT
    });

    // 如果数据库中没有default配置，返回硬编码默认值
    const result = config || {
      industry_code: 'default',
      industry_name: '默认',
      conservative_factor: 0.80,
      cov_div_min: 1.0,
      buffer_months_min: 12,
      health_weight_profitability: 0.25,
      health_weight_solvency: 0.20,
      health_weight_growth: 0.20,
      health_weight_operation: 0.15,
      health_weight_cashflow: 0.20,
      default_payout_ratio: 0.30
    };

    try {
      await redis.setex(cacheKey, CACHE_TTL, JSON.stringify(result));
    } catch (err) {
      console.warn('Redis cache write error:', err.message);
    }

    return this.formatConfig(result);
  }

  /**
   * 获取所有行业配置
   * @returns {object[]} 所有配置列表
   */
  async getAllConfigs() {
    const configs = await sequelize.query(`
      SELECT * FROM industry_config ORDER BY industry_name
    `, {
      type: sequelize.QueryTypes.SELECT
    });

    return configs.map(c => this.formatConfig(c));
  }

  /**
   * 获取行业映射关系
   * @returns {object[]} 映射列表
   */
  async getAllMappings() {
    const mappings = await sequelize.query(`
      SELECT im.source_name, im.config_code, ic.industry_name
      FROM industry_mapping im
      JOIN industry_config ic ON im.config_code = ic.industry_code
      ORDER BY im.source_name
    `, {
      type: sequelize.QueryTypes.SELECT
    });

    return mappings;
  }

  /**
   * 更新行业配置
   * @param {string} industryCode - 行业代码
   * @param {object} updates - 要更新的字段
   * @returns {object} 更新后的配置
   */
  async updateConfig(industryCode, updates) {
    // 输入验证
    if (!industryCode || typeof industryCode !== 'string') {
      throw new Error('无效的行业代码');
    }
    if (industryCode.length > 50 || !/^[a-z_]+$/.test(industryCode)) {
      throw new Error('行业代码格式错误');
    }

    const allowedFields = [
      'conservative_factor',
      'cov_div_min',
      'buffer_months_min',
      'health_weight_profitability',
      'health_weight_solvency',
      'health_weight_growth',
      'health_weight_operation',
      'health_weight_cashflow',
      'default_payout_ratio',
      'description'
    ];

    // 过滤只允许更新的字段
    const filteredUpdates = {};
    for (const field of allowedFields) {
      if (updates[field] !== undefined) {
        filteredUpdates[field] = updates[field];
      }
    }

    if (Object.keys(filteredUpdates).length === 0) {
      throw new Error('没有有效的更新字段');
    }

    // 构建更新SQL - 双重验证确保字段名安全
    const setClause = Object.keys(filteredUpdates)
      .map(key => {
        // 再次验证字段名在白名单中
        if (!allowedFields.includes(key)) {
          throw new Error(`非法字段: ${key}`);
        }
        return `${key} = :${key}`;
      })
      .join(', ');

    await sequelize.query(`
      UPDATE industry_config
      SET ${setClause}
      WHERE industry_code = :industryCode
    `, {
      replacements: { ...filteredUpdates, industryCode },
      type: sequelize.QueryTypes.UPDATE
    });

    // 清除缓存
    await this.clearCache(industryCode);

    return this.getConfigByCode(industryCode);
  }

  /**
   * 清除缓存
   * @param {string} industryCode - 行业代码（可选，不传则清除所有）
   */
  async clearCache(industryCode = null) {
    try {
      if (industryCode) {
        await redis.del(`${CACHE_KEY_PREFIX}code:${industryCode}`);
        // 也需要清除映射缓存，但这里简化处理
      }
      // 清除default缓存
      await redis.del(`${CACHE_KEY_PREFIX}default`);
    } catch (err) {
      console.warn('Redis cache clear error:', err.message);
    }
  }

  /**
   * 格式化配置对象，确保数值类型正确
   * @param {object} config - 原始配置
   * @returns {object} 格式化后的配置
   */
  formatConfig(config) {
    if (!config) return null;

    return {
      industryCode: config.industry_code,
      industryName: config.industry_name,
      conservativeFactor: parseFloat(config.conservative_factor) || 0.80,
      covDivMin: parseFloat(config.cov_div_min) || 1.0,
      bufferMonthsMin: parseInt(config.buffer_months_min) || 12,
      healthWeights: {
        profitability: parseFloat(config.health_weight_profitability) || 0.25,
        solvency: parseFloat(config.health_weight_solvency) || 0.20,
        growth: parseFloat(config.health_weight_growth) || 0.20,
        operation: parseFloat(config.health_weight_operation) || 0.15,
        cashflow: parseFloat(config.health_weight_cashflow) || 0.20
      },
      defaultPayoutRatio: parseFloat(config.default_payout_ratio) || 0.30,
      description: config.description
    };
  }
}

module.exports = new IndustryConfigService();
