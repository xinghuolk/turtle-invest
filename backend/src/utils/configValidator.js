/**
 * 配置验证工具
 * 在应用启动时验证必需的环境变量
 */

/**
 * 验证必需的环境变量
 * @throws {Error} 如果缺少必需的环境变量
 */
function validateRequiredEnvVars() {
  const required = [
    'DB_HOST',
    'DB_PORT',
    'POSTGRES_DB',
    'POSTGRES_USER',
    'DB_PASSWORD'
  ];

  const missing = required.filter(key => !process.env[key]);

  if (missing.length > 0) {
    throw new Error(
      `❌ 缺少必需的环境变量: ${missing.join(', ')}\n` +
      `请检查 .env 文件或环境配置。参考 .env.example 文件。`
    );
  }

  console.log('✅ 环境变量验证通过');
}

/**
 * 验证数据库配置
 */
function validateDatabaseConfig() {
  const dbPort = parseInt(process.env.DB_PORT);

  if (isNaN(dbPort) || dbPort < 1 || dbPort > 65535) {
    throw new Error(`❌ 数据库端口配置无效: ${process.env.DB_PORT}`);
  }

  if (!process.env.DB_PASSWORD || process.env.DB_PASSWORD.length < 8) {
    console.warn('⚠️  警告: 数据库密码过短，建议使用至少8位字符');
  }
}

/**
 * 验证所有配置
 */
function validateConfig() {
  console.log('🔍 开始验证应用配置...');

  try {
    validateRequiredEnvVars();
    validateDatabaseConfig();
    console.log('✅ 所有配置验证通过\n');
  } catch (error) {
    console.error('\n' + error.message + '\n');
    process.exit(1);
  }
}

module.exports = {
  validateConfig,
  validateRequiredEnvVars,
  validateDatabaseConfig
};
