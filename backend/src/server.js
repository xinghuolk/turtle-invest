const express = require('express');
const cors = require('cors');
const { sequelize } = require('./config/database');
const { redis } = require('./config/redis');
const { generalLimiter } = require('./middleware/rateLimiter');
const healthRoutes = require('./routes/health');
const screenRoutes = require('./routes/screen');
const analysisRoutes = require('./routes/analysis');

require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3500;

// 中间件
app.use(cors());
app.use(express.json());

// Rate Limiting - 应用通用限制器（15分钟100次请求）
app.use('/api', generalLimiter);

// 路由
app.use('/api', healthRoutes);
app.use('/api', screenRoutes);
app.use('/api', analysisRoutes);

// 错误处理中间件
app.use((err, req, res, next) => {
  console.error(err.stack);
  res.status(500).json({
    success: false,
    error: {
      code: 'INTERNAL_ERROR',
      message: process.env.NODE_ENV === 'development' ? err.message : '服务器内部错误'
    }
  });
});

// 启动服务器
async function start() {
  try {
    // 测试数据库连接
    await sequelize.authenticate();
    console.log('PostgreSQL connected');

    // 测试Redis连接
    await redis.ping();
    console.log('Redis connected');

    app.listen(PORT, () => {
      console.log(`Server running on http://localhost:${PORT}`);
      console.log(`Health check: http://localhost:${PORT}/api/health`);
    });
  } catch (error) {
    console.error('Failed to start server:', error);
    process.exit(1);
  }
}

start();

module.exports = app;
