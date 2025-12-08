const express = require('express');
const cors = require('cors');
const { sequelize } = require('./config/database');
const { redis } = require('./config/redis');
const { generalLimiter } = require('./middleware/rateLimiter');
const healthRoutes = require('./routes/health');
const screenRoutes = require('./routes/screen');
const analysisRoutes = require('./routes/analysis');
const { AppError } = require('./utils/errors');

require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3500;

// 中间件
app.use(cors());
app.use(express.json());

// Rate Limiting - 应用通用限制器到所有API路由
app.use('/api', generalLimiter);

// 请求日志中间件（仅开发环境）
if (process.env.NODE_ENV === 'development') {
  app.use((req, res, next) => {
    console.log(`${req.method} ${req.path}`);
    next();
  });
}

// 路由
app.use('/api', healthRoutes);
app.use('/api', screenRoutes);
app.use('/api', analysisRoutes);

// 404处理
app.use((req, res) => {
  res.status(404).json({
    success: false,
    error: {
      code: 'NOT_FOUND',
      message: '请求的资源不存在'
    }
  });
});

// 错误处理中间件
app.use((err, req, res, next) => {
  // 记录完整错误到日志（包含敏感信息）
  console.error('Error occurred:', {
    message: err.message,
    code: err.code,
    stack: process.env.NODE_ENV === 'development' ? err.stack : undefined,
    path: req.path,
    method: req.method,
    timestamp: new Date().toISOString()
  });

  // 确定HTTP状态码
  const statusCode = err.statusCode || err.status || 500;

  // 构建用户安全的错误响应
  const errorResponse = {
    success: false,
    error: {
      code: err.code || 'INTERNAL_ERROR',
      message: err.isOperational && err.userMessage
        ? err.userMessage  // 使用自定义的用户消息
        : (statusCode >= 500 ? '服务器内部错误，请稍后重试' : err.message)
    }
  };

  // 仅在开发环境添加调试信息
  if (process.env.NODE_ENV === 'development' && !err.isOperational) {
    errorResponse.error.debug = {
      originalMessage: err.message,
      stack: err.stack?.split('\n').slice(0, 3)  // 只返回前3行堆栈
    };
  }

  res.status(statusCode).json(errorResponse);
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
