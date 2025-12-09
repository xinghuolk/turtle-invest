"""
公共工具函数模块
"""
import logging

logger = logging.getLogger(__name__)


def parse_percentage(value):
    """
    解析百分比字符串为浮点数

    Args:
        value: 百分比字符串（如 "51.9%"）或数值

    Returns:
        float or None: 0-1之间的浮点数，如 0.519

    Examples:
        >>> parse_percentage("51.9%")
        0.519
        >>> parse_percentage(0.5)
        0.5
        >>> parse_percentage("100%")
        1.0
        >>> parse_percentage("invalid")
        None
    """
    try:
        if isinstance(value, str):
            # 去除百分号并转换
            return float(value.rstrip('%')) / 100
        # 如果是数值，判断是否大于1（需要除以100）
        return float(value) / 100 if value > 1 else float(value)
    except (ValueError, TypeError, AttributeError) as e:
        logger.debug(f"无法解析百分比值 {value}: {e}")
        return None


def validate_payout_ratio(ratio, stock_code=None, year=None):
    """
    验证支付率数据的合理性

    Args:
        ratio: 支付率值（0-1之间）
        stock_code: 股票代码（用于日志）
        year: 年份（用于日志）

    Returns:
        bool: 数据是否合理
    """
    if ratio is None:
        return False

    if ratio < 0:
        logger.warning(f"{stock_code or ''} {year or ''}年支付率为负数: {ratio}")
        return False

    if ratio > 2.0:
        logger.warning(f"{stock_code or ''} {year or ''}年支付率异常高: {ratio:.2%}")
        return False

    return True


def to_python_type(value):
    """
    将pandas/numpy类型转换为Python原生类型

    Args:
        value: pandas/numpy类型的值

    Returns:
        Python原生类型（int, float, str等）或None
    """
    import pandas as pd
    import numpy as np

    if pd.isna(value):
        return None

    if isinstance(value, (np.integer, np.floating)):
        return value.item()

    if isinstance(value, (int, float, str)):
        return value

    return value
