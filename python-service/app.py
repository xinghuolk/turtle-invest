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


# ==================== 股票导入接口 ====================

@app.route('/api/import/stock', methods=['POST'])
@handle_errors
def import_single_stock():
    """
    导入单只股票的所有数据
    请求体:
        {
            "stock_code": "600519",
            "stock_name": "贵州茅台",  // 可选，如果不提供会自动查询
            "market": "SH",  // 可选: SH/SZ/HK，如果不提供会自动判断
            "industry_l1": "食品饮料",  // 可选
            "industry_l2": "白酒"  // 可选
        }
    """
    from data_import import (
        get_db_connection,
        import_daily_quotes,
        import_financial_statements,
        import_dividend_records,
        import_hk_daily_quotes,
        import_hk_financial,
        import_hk_dividend
    )
    from calculate_indicators import calculate_penetrating_yield, calculate_health_score, generate_health_flags, save_indicators
    from psycopg2.extras import execute_values

    req_data = request.get_json()
    stock_code = req_data.get('stock_code', '').strip()
    stock_name = req_data.get('stock_name', '').strip()
    market = req_data.get('market', '').upper()
    industry_l1 = req_data.get('industry_l1', '')
    industry_l2 = req_data.get('industry_l2', '')

    if not stock_code:
        return jsonify({'success': False, 'error': '股票代码不能为空'}), 400

    logger.info(f"开始导入股票: {stock_code} {stock_name}")

    result = {
        'stock_code': stock_code,
        'steps': [],
        'success': True
    }

    try:
        # 1. 自动判断市场
        if not market:
            if stock_code.startswith('6'):
                market = 'SH'
            elif stock_code.startswith('0') or stock_code.startswith('3'):
                market = 'SZ'
            elif len(stock_code) == 5 and stock_code.isdigit():
                market = 'HK'
            else:
                market = 'SH'  # 默认

        is_hk = market == 'HK'

        # 2. 如果没有提供名称，尝试自动获取
        if not stock_name:
            try:
                if is_hk:
                    # 港股暂不自动查询名称
                    stock_name = f'港股{stock_code}'
                else:
                    df = ak.stock_info_a_code_name()
                    match = df[df['code'] == stock_code]
                    if len(match) > 0:
                        stock_name = match.iloc[0]['name']
                    else:
                        stock_name = f'股票{stock_code}'
            except:
                stock_name = f'股票{stock_code}'

        result['stock_name'] = stock_name
        result['market'] = market

        # 3. 导入股票基础信息
        conn = get_db_connection()
        cur = conn.cursor()

        insert_sql = """
            INSERT INTO stocks (stock_code, stock_name, market, industry_l1, industry_l2, status)
            VALUES (%s, %s, %s, %s, %s, 'active')
            ON CONFLICT (stock_code) DO UPDATE SET
                stock_name = EXCLUDED.stock_name,
                industry_l1 = COALESCE(EXCLUDED.industry_l1, stocks.industry_l1),
                industry_l2 = COALESCE(EXCLUDED.industry_l2, stocks.industry_l2),
                updated_at = CURRENT_TIMESTAMP
        """
        cur.execute(insert_sql, (stock_code, stock_name, market, industry_l1 or None, industry_l2 or None))
        conn.commit()
        cur.close()
        conn.close()

        result['steps'].append({'step': '基础信息', 'status': 'success'})
        logger.info(f"✅ 导入基础信息: {stock_code} {stock_name}")

        # 4. 根据市场类型导入数据
        if is_hk:
            # 港股数据导入
            quotes_count = import_hk_daily_quotes(stock_code, stock_name, years=3)
            result['steps'].append({'step': '行情数据', 'status': 'success', 'count': quotes_count})

            financial_count = import_hk_financial(stock_code, stock_name)
            result['steps'].append({'step': '财务数据', 'status': 'success', 'count': financial_count})

            dividend_count = import_hk_dividend(stock_code, stock_name)
            result['steps'].append({'step': '分红数据', 'status': 'success', 'count': dividend_count})
        else:
            # A股数据导入
            quotes_count = import_daily_quotes(stock_code, stock_name, years=3)
            result['steps'].append({'step': '行情数据', 'status': 'success', 'count': quotes_count})

            financial_count = import_financial_statements(stock_code, stock_name)
            result['steps'].append({'step': '财务数据', 'status': 'success', 'count': financial_count})

            dividend_count = import_dividend_records(stock_code, stock_name)
            result['steps'].append({'step': '分红数据', 'status': 'success', 'count': dividend_count})

        # 5. 计算指标
        try:
            calc_result = calculate_penetrating_yield(stock_code)
            if calc_result:
                indicators, financials, cash_health = calc_result
                if indicators:
                    health_scores = calculate_health_score(indicators, financials)
                    health_flags = generate_health_flags(indicators, cash_health)
                    save_indicators(indicators, health_scores, health_flags)
                    result['steps'].append({'step': '指标计算', 'status': 'success'})
                    result['indicators'] = {
                        'penetrating_yield': indicators.get('penetrating_yield'),
                        'dividend_yield': indicators.get('dividend_yield'),
                        'payout_ratio': indicators.get('payout_ratio'),
                        'health_score': health_scores.get('health_score_total')
                    }
                    logger.info(f"✅ 计算指标完成: 穿透率={indicators.get('penetrating_yield', 'N/A')}")
                else:
                    result['steps'].append({'step': '指标计算', 'status': 'skipped', 'message': '数据不足'})
            else:
                result['steps'].append({'step': '指标计算', 'status': 'skipped', 'message': '无数据'})
        except Exception as e:
            logger.warning(f"指标计算失败: {e}")
            result['steps'].append({'step': '指标计算', 'status': 'failed', 'error': str(e)})

        # 6. 刷新物化视图
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("REFRESH MATERIALIZED VIEW latest_indicators_view")
            conn.commit()
            cur.close()
            conn.close()
            result['steps'].append({'step': '刷新视图', 'status': 'success'})
        except Exception as e:
            logger.warning(f"刷新物化视图失败: {e}")
            result['steps'].append({'step': '刷新视图', 'status': 'failed', 'error': str(e)})

        logger.info(f"✅ 股票导入完成: {stock_code} {stock_name}")
        return jsonify(result)

    except Exception as e:
        logger.error(f"股票导入失败: {e}")
        result['success'] = False
        result['error'] = str(e)
        return jsonify(result), 500


@app.route('/api/search/stock', methods=['GET'])
@handle_errors
def search_stock():
    """
    搜索股票（根据代码或名称）
    参数:
        q: 搜索关键词（代码或名称）
        market: 市场筛选（可选: A/HK/ALL，默认ALL）
    """
    query = request.args.get('q', '').strip()
    market = request.args.get('market', 'ALL').upper()

    if not query or len(query) < 2:
        return jsonify({'success': True, 'data': [], 'message': '请输入至少2个字符'})

    logger.info(f"搜索股票: {query}, 市场: {market}")

    results = []

    try:
        # 搜索A股
        if market in ['A', 'ALL']:
            df = ak.stock_info_a_code_name()
            # 按代码或名称匹配
            matches = df[(df['code'].str.contains(query, case=False, na=False)) |
                        (df['name'].str.contains(query, case=False, na=False))]

            for _, row in matches.head(20).iterrows():
                code = row['code']
                mkt = 'SH' if code.startswith('6') else 'SZ'
                results.append({
                    'stock_code': code,
                    'stock_name': row['name'],
                    'market': mkt,
                    'display': f"{code} - {row['name']} ({mkt})"
                })

        # 港股搜索暂不支持（AKShare没有提供港股名称查询接口）
        # 如果用户输入的是5位数字，提示可能是港股
        if market in ['HK', 'ALL'] and len(query) == 5 and query.isdigit():
            results.append({
                'stock_code': query,
                'stock_name': f'港股 {query}',
                'market': 'HK',
                'display': f"{query} - 港股 (HK)"
            })

        logger.info(f"搜索到 {len(results)} 只股票")
        return jsonify({
            'success': True,
            'query': query,
            'count': len(results),
            'data': results[:30]  # 最多返回30条
        })

    except Exception as e:
        logger.error(f"搜索失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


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
