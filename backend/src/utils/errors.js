/**
 * 自定义错误类
 * 提供更好的错误处理和用户友好的错误消息
 */

/**
 * 基础应用错误类
 */
class AppError extends Error {
  constructor(message, statusCode = 500, code = 'INTERNAL_ERROR', userMessage = null) {
    super(message);
    this.statusCode = statusCode;
    this.code = code;
    this.userMessage = userMessage || message;
    this.isOperational = true;
    Error.captureStackTrace(this, this.constructor);
  }
}

/**
 * 验证错误（400）
 */
class ValidationError extends AppError {
  constructor(message, userMessage = null) {
    super(
      message,
      400,
      'VALIDATION_ERROR',
      userMessage || message
    );
  }
}

/**
 * 资源未找到错误（404）
 */
class NotFoundError extends AppError {
  constructor(resource, userMessage = null) {
    super(
      `Resource not found: ${resource}`,
      404,
      'NOT_FOUND',
      userMessage || `${resource}不存在`
    );
  }
}

/**
 * 数据库错误（500）
 */
class DatabaseError extends AppError {
  constructor(message, originalError = null) {
    super(
      message,
      500,
      'DATABASE_ERROR',
      '数据库操作失败，请稍后重试'
    );
    this.originalError = originalError;
  }
}

/**
 * 外部服务错误（502）
 */
class ExternalServiceError extends AppError {
  constructor(service, userMessage = null) {
    super(
      `External service error: ${service}`,
      502,
      'EXTERNAL_SERVICE_ERROR',
      userMessage || '外部服务暂时不可用'
    );
  }
}

/**
 * 频率限制错误（429）
 */
class RateLimitError extends AppError {
  constructor(userMessage = null) {
    super(
      'Rate limit exceeded',
      429,
      'RATE_LIMIT_EXCEEDED',
      userMessage || '请求过于频繁，请稍后再试'
    );
  }
}

module.exports = {
  AppError,
  ValidationError,
  NotFoundError,
  DatabaseError,
  ExternalServiceError,
  RateLimitError
};
