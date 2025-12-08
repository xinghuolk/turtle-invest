const rateLimit = require('express-rate-limit');
const { RateLimitError } = require('../utils/errors');

/**
 * 通用API限制器 - 15分钟内100个请求
 */
const generalLimiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15分钟
  max: 100, // 限制100个请求
  message: {
    success: false,
    error: {
      code: 'RATE_LIMIT_EXCEEDED',
      message: '请求过于频繁，请15分钟后再试'
    }
  },
  standardHeaders: true, // 返回rate limit信息在 `RateLimit-*` headers
  legacyHeaders: false, // 禁用 `X-RateLimit-*` headers
  skip: (req) => req.path === '/api/health', // 健康检查不限制
  handler: (req, res) => {
    throw new RateLimitError('请求过于频繁，请15分钟后再试');
  }
});

/**
 * 严格限制器 - 1分钟内10个请求
 * 用于计算密集型接口（敏感性分析、回测等）
 */
const strictLimiter = rateLimit({
  windowMs: 60 * 1000, // 1分钟
  max: 10, // 限制10个请求
  message: {
    success: false,
    error: {
      code: 'RATE_LIMIT_EXCEEDED',
      message: '计算请求过于频繁，请1分钟后再试'
    }
  },
  standardHeaders: true,
  legacyHeaders: false,
  handler: (req, res) => {
    throw new RateLimitError('计算请求过于频繁，请1分钟后再试');
  }
});

module.exports = {
  generalLimiter,
  strictLimiter
};
