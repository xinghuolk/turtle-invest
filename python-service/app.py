#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
AKShare数据服务API
提供股票数据的RESTful接口
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import akshare as ak
import pandas as pd
import logging
from functools import wraps
import traceback

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__)
CORS(app)  # 允许跨域请求

# 错误处理装饰器
def handle_errors(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error in {f.__name__}: {str(e)}")
            logger.error(traceback.format_exc())
            return jsonify({
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc()
            }), 500
    return decorated_function


# ==================== 健康检查 ====================

@app.route('/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        'success': True,
        'message': 'AKShare Data Service is running',
        'akshare_version': ak.__version__
    })


# ==================== 股票列表 ====================

@app.route('/api/stock/list', methods=['GET'])
@handle_errors
def get_stock_list():
    """
    获取A股股票列表
    """
    logger.info("Fetching stock list...")

    # 获取A股列表
    df = ak.stock_info_a_code_name()

    # 转换为字典列表
    stocks = df.to_dict('records')

    logger.info(f"Successfully fetched {len(stocks)} stocks")

    return jsonify({
        'success': True,
        'count': len(stocks),
        'data': stocks
    })


# ==================== 财务数据 ====================

@app.route('/api/financial/<stock_code>', methods=['GET'])
@handle_errors
def get_financial_data(stock_code):
    """
    获取财务报表数据
    参数:
        stock_code: 股票代码（如: 601398）
        type: 报表类型（income/balance/cashflow，默认：income）
    """
    # 英文参数映射到AKShare需要的中文参数
    report_type_map = {
        'income': '利润表',
        'balance': '资产负债表',
        'cashflow': '现金流量表'
    }

    report_type_en = request.args.get('type', 'income')
    report_type = report_type_map.get(report_type_en, '利润表')

    logger.info(f"Fetching {report_type} for stock: {stock_code}")

    # 获取财务数据
    df = ak.stock_financial_report_sina(stock=stock_code, symbol=report_type)

    # 转换为字典列表
    data = df.to_dict('records')

    logger.info(f"Successfully fetched {len(data)} records")

    return jsonify({
        'success': True,
        'stock_code': stock_code,
        'report_type': report_type,
        'count': len(data),
        'data': data
    })


# ==================== 分红数据 ====================

@app.route('/api/dividend/<stock_code>', methods=['GET'])
@handle_errors
def get_dividend_data(stock_code):
    """
    获取分红数据
    参数:
        stock_code: 股票代码（如: 601398）
    """
    logger.info(f"Fetching dividend data for stock: {stock_code}")

    # 获取分红数据
    df = ak.stock_dividend_cninfo(symbol=stock_code)

    # 转换为字典列表
    data = df.to_dict('records')

    logger.info(f"Successfully fetched {len(data)} dividend records")

    return jsonify({
        'success': True,
        'stock_code': stock_code,
        'count': len(data),
        'data': data
    })


# ==================== 日线行情 ====================

@app.route('/api/daily/<stock_code>', methods=['GET'])
@handle_errors
def get_daily_quotes(stock_code):
    """
    获取日线行情数据
    参数:
        stock_code: 股票代码（如: 601398）
        start_date: 开始日期（如: 20240101）
        end_date: 结束日期（如: 20241231）
        period: 周期（daily/weekly/monthly，默认：daily）
        adjust: 复权类型（qfq前复权/hfq后复权/空字符串不复权，默认：空）
    """
    start_date = request.args.get('start_date', '20240101')
    end_date = request.args.get('end_date', '20241231')
    period = request.args.get('period', 'daily')
    adjust = request.args.get('adjust', '')

    logger.info(f"Fetching {period} quotes for {stock_code} from {start_date} to {end_date}")

    # 获取行情数据
    df = ak.stock_zh_a_hist(
        symbol=stock_code,
        period=period,
        start_date=start_date,
        end_date=end_date,
        adjust=adjust
    )

    # 转换为字典列表
    data = df.to_dict('records')

    logger.info(f"Successfully fetched {len(data)} quote records")

    return jsonify({
        'success': True,
        'stock_code': stock_code,
        'start_date': start_date,
        'end_date': end_date,
        'period': period,
        'count': len(data),
        'data': data
    })


# ==================== 股利支付率 ====================

@app.route('/api/payout-ratio/<stock_code>', methods=['GET'])
@handle_errors
def get_payout_ratio(stock_code):
    """
    获取股利支付率（同花顺数据）
    仅支持A股，返回最近3年的平均值
    参数:
        stock_code: 股票代码（如: 600519）
    """
    logger.info(f"Fetching payout ratio for stock: {stock_code}")

    try:
        # 获取同花顺分红情况
        df = ak.stock_fhps_detail_ths(symbol=stock_code)

        # 筛选年报数据（不包括中报）
        annual = df[df['报告期'].str.contains('年报', na=False)].copy()

        # 过滤掉无效数据（'--'表示无数据）
        valid_annual = annual[annual['股利支付率'] != '--'].copy()

        if len(valid_annual) == 0:
            logger.info(f"No payout ratio data found for {stock_code}")
            return jsonify({
                'success': True,
                'stock_code': stock_code,
                'payout_ratio': 0,
                'avg_3y': 0,
                'historical': [],
                'message': 'No dividend history'
            })

        # 提取最近3年的支付率
        recent_3y = valid_annual.tail(3).copy()

        # 解析百分比字符串为浮点数（如 "51.9%" -> 0.519）
        def parse_percentage(value):
            try:
                if isinstance(value, str):
                    return float(value.rstrip('%')) / 100
                return float(value) / 100 if value > 1 else float(value)
            except:
                return 0

        recent_3y['支付率_数值'] = recent_3y['股利支付率'].apply(parse_percentage)

        # 计算3年平均值
        avg_3y = recent_3y['支付率_数值'].mean()

        # 构造历史数据
        historical = []
        for _, row in recent_3y.iterrows():
            historical.append({
                'year': row['报告期'],
                'payout_ratio': float(row['支付率_数值']),
                'dividend_plan': row.get('分红方案说明', '')
            })

        logger.info(f"Successfully calculated payout ratio for {stock_code}: {avg_3y:.4f}")

        return jsonify({
            'success': True,
            'stock_code': stock_code,
            'payout_ratio': float(avg_3y),  # 最近3年平均值（0-1之间）
            'avg_3y': float(avg_3y),
            'count': len(recent_3y),
            'historical': historical
        })

    except Exception as e:
        # 港股或其他错误
        logger.warning(f"Cannot fetch payout ratio for {stock_code}: {str(e)}")
        return jsonify({
            'success': False,
            'stock_code': stock_code,
            'error': str(e),
            'payout_ratio': None
        }), 404


# ==================== 批量获取 ====================

@app.route('/api/batch/financial', methods=['POST'])
@handle_errors
def batch_get_financial():
    """
    批量获取财务数据
    请求体:
        {
            "stock_codes": ["601398", "600900"],
            "report_type": "利润表"
        }
    """
    req_data = request.get_json()
    stock_codes = req_data.get('stock_codes', [])
    report_type = req_data.get('report_type', '利润表')

    logger.info(f"Batch fetching {report_type} for {len(stock_codes)} stocks")

    results = {}
    errors = {}

    for stock_code in stock_codes:
        try:
            df = ak.stock_financial_report_sina(stock=stock_code, symbol=report_type)
            results[stock_code] = df.to_dict('records')
        except Exception as e:
            logger.error(f"Error fetching {stock_code}: {str(e)}")
            errors[stock_code] = str(e)

    logger.info(f"Batch fetch completed: {len(results)} success, {len(errors)} errors")

    return jsonify({
        'success': True,
        'total': len(stock_codes),
        'success_count': len(results),
        'error_count': len(errors),
        'data': results,
        'errors': errors
    })


# ==================== 测试接口 ====================

@app.route('/api/test/sample', methods=['GET'])
@handle_errors
def test_sample_data():
    """
    测试接口：获取工商银行(601398)的样本数据
    """
    logger.info("Fetching sample data for 601398...")

    result = {}

    # 1. 基本信息
    stock_list = ak.stock_info_a_code_name()
    result['basic_info'] = stock_list[stock_list['code'] == '601398'].to_dict('records')

    # 2. 最新行情
    daily_df = ak.stock_zh_a_hist(
        symbol="601398",
        period="daily",
        start_date="20241201",
        end_date="20241231",
        adjust=""
    )
    result['latest_quotes'] = daily_df.head(5).to_dict('records')

    # 3. 利润表
    income_df = ak.stock_financial_report_sina(stock="601398", symbol="利润表")
    result['income_statement'] = income_df.head(5).to_dict('records')

    # 4. 现金流量表
    cashflow_df = ak.stock_financial_report_sina(stock="601398", symbol="现金流量表")
    result['cashflow_statement'] = cashflow_df.head(5).to_dict('records')

    # 5. 分红数据
    dividend_df = ak.stock_dividend_cninfo(symbol="601398")
    result['dividend_history'] = dividend_df.head(5).to_dict('records')

    logger.info("Sample data fetched successfully")

    return jsonify({
        'success': True,
        'stock_code': '601398',
        'stock_name': '工商银行',
        'data': result
    })


# ==================== 主程序 ====================

if __name__ == '__main__':
    logger.info("Starting AKShare Data Service...")
    logger.info(f"AKShare version: {ak.__version__}")

    # 启动Flask服务
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=False  # 生产环境关闭debug
    )
