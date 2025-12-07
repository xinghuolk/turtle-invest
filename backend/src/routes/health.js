const express = require('express');
const router = express.Router();
const { sequelize } = require('../config/database');
const { redis } = require('../config/redis');

router.get('/health', async (req, res) => {
  try {
    // 检查数据库连接
    await sequelize.authenticate();

    // 检查Redis连接
    await redis.ping();

    res.json({
      success: true,
      status: 'ok',
      timestamp: new Date().toISOString(),
      services: {
        database: 'connected',
        redis: 'connected'
      }
    });
  } catch (error) {
    res.status(503).json({
      success: false,
      status: 'error',
      timestamp: new Date().toISOString(),
      error: error.message
    });
  }
});

module.exports = router;
