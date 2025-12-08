const { Sequelize } = require('sequelize');
require('dotenv').config();

// 导入配置验证器
const { validateRequiredEnvVars, validateDatabaseConfig } = require('../utils/configValidator');

// 验证数据库配置
try {
  validateRequiredEnvVars();
  validateDatabaseConfig();
} catch (error) {
  console.error('❌ 数据库配置验证失败:', error.message);
  throw error;
}

const sequelize = new Sequelize({
  dialect: 'postgres',
  host: process.env.DB_HOST,
  port: parseInt(process.env.DB_PORT),
  database: process.env.POSTGRES_DB,
  username: process.env.POSTGRES_USER,
  password: process.env.DB_PASSWORD,
  logging: process.env.NODE_ENV === 'development' ? console.log : false,
  pool: {
    max: 10,
    min: 2,  // 最小连接数改为2
    acquire: 30000,
    idle: 10000,
    evict: 1000  // 连接回收间隔
  },
  retry: {
    max: 3  // 连接失败重试3次
  },
  dialectOptions: {
    connectTimeout: 10000,  // 连接超时10秒
    statement_timeout: 30000,  // 查询超时30秒
    idle_in_transaction_session_timeout: 30000  // 空闲事务超时
  }
});

module.exports = { sequelize };
