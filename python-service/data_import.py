#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入脚本 - 获取样本股票数据并导入数据库
支持A股和港股

使用方式:
  python data_import.py              # 增量更新（只获取缺失数据）
  python data_import.py --force      # 强制全量刷新所有数据
  python data_import.py --stock 600519  # 只更新指定股票
  python data_import.py --missing    # 只更新缺少数据的股票
  python data_import.py --no-fallback   # 禁用后备数据源（财报API）
  python data_import.py --validate      # 启用数据交叉校验
  python data_import.py --validate-only # 仅执行数据校验，不导入数据
"""

import akshare as ak
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
import time
from datetime import datetime, timedelta
import sys
import re
import argparse
import logging

# 财报API后备数据源
from report_api_client import ReportAPIClient, Market, ReportType, FinancialData, get_report_client
from data_validator import DataValidator, get_validator

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 数据库配置
DB_CONFIG = {
    'host': 'localhost',
    'port': 5435,
    'database': 'stock_screening',
    'user': 'postgres',
    'password': 'dev_password_2025'
}

# A股样本股票 (22只)
A_STOCKS = {
    # 银行股 (6只) - 高分红代表
    '601398': {'name': '工商银行', 'industry_l1': '银行', 'industry_l2': '国有大型银行'},
    '601939': {'name': '建设银行', 'industry_l1': '银行', 'industry_l2': '国有大型银行'},
    '600036': {'name': '招商银行', 'industry_l1': '银行', 'industry_l2': '股份制银行'},
    '601166': {'name': '兴业银行', 'industry_l1': '银行', 'industry_l2': '股份制银行'},
    '601288': {'name': '农业银行', 'industry_l1': '银行', 'industry_l2': '国有大型银行'},

    # 公用事业 (3只) - 稳定分红
    '600900': {'name': '长江电力', 'industry_l1': '公用事业', 'industry_l2': '电力'},
    '600011': {'name': '华能国际', 'industry_l1': '公用事业', 'industry_l2': '电力'},
    '600886': {'name': '国投电力', 'industry_l1': '公用事业', 'industry_l2': '电力'},

    # 消费品 (4只) - 价值投资标的
    '600519': {'name': '贵州茅台', 'industry_l1': '食品饮料', 'industry_l2': '白酒'},
    '000858': {'name': '五粮液', 'industry_l1': '食品饮料', 'industry_l2': '白酒'},
    '600887': {'name': '伊利股份', 'industry_l1': '食品饮料', 'industry_l2': '乳制品'},
    '000568': {'name': '泸州老窖', 'industry_l1': '食品饮料', 'industry_l2': '白酒'},

    # 保险 (2只)
    '601318': {'name': '中国平安', 'industry_l1': '非银金融', 'industry_l2': '保险'},
    '601601': {'name': '中国太保', 'industry_l1': '非银金融', 'industry_l2': '保险'},

    # 能源 (3只)
    '601857': {'name': '中国石油', 'industry_l1': '石油石化', 'industry_l2': '油气开采'},
    '600028': {'name': '中国石化', 'industry_l1': '石油石化', 'industry_l2': '炼化'},
    '601088': {'name': '中国神华', 'industry_l1': '煤炭', 'industry_l2': '煤炭开采'},

    # 家电 (2只)
    '000651': {'name': '格力电器', 'industry_l1': '家用电器', 'industry_l2': '白色家电'},
    '000333': {'name': '美的集团', 'industry_l1': '家用电器', 'industry_l2': '白色家电'},

    # 通信 (2只)
    '600941': {'name': '中国移动', 'industry_l1': '通信', 'industry_l2': '电信运营'},
    '601728': {'name': '中国电信', 'industry_l1': '通信', 'industry_l2': '电信运营'},

    # 航运 (1只)
    '601919': {'name': '中远海控', 'industry_l1': '交通运输', 'industry_l2': '航运'},
}

# 港股样本股票 (10只)
HK_STOCKS = {
    '00001': {'name': '长和', 'industry_l1': '综合企业', 'industry_l2': '多元化控股'},
    '01113': {'name': '长实集团', 'industry_l1': '房地产', 'industry_l2': '房地产开发'},
    '02319': {'name': '蒙牛乳业', 'industry_l1': '食品饮料', 'industry_l2': '乳制品'},
    '02648': {'name': '安井食品', 'industry_l1': '食品饮料', 'industry_l2': '速冻食品'},
    '01810': {'name': '小米集团', 'industry_l1': '科技', 'industry_l2': '消费电子'},
    '06862': {'name': '海底捞', 'industry_l1': '餐饮', 'industry_l2': '火锅连锁'},
    '01448': {'name': '福寿园', 'industry_l1': '殡葬服务', 'industry_l2': '墓园运营'},
    '00696': {'name': '中国民航信息网络', 'industry_l1': '信息技术', 'industry_l2': '航空信息服务'},
    '09987': {'name': '百胜中国', 'industry_l1': '餐饮', 'industry_l2': '快餐连锁'},
    '01919': {'name': '中远海控', 'industry_l1': '交通运输', 'industry_l2': '航运'},
}


def get_db_connection():
    """获取数据库连接"""
    return psycopg2.connect(**DB_CONFIG)


def import_stocks():
    """导入股票基础信息（A股+港股）"""
    print("\n=== 导入股票基础信息 ===")
    conn = get_db_connection()
    cur = conn.cursor()

    stocks_data = []

    # A股
    for code, info in A_STOCKS.items():
        market = 'SH' if code.startswith('6') else 'SZ'
        stocks_data.append((
            code,
            info['name'],
            market,
            info['industry_l1'],
            info['industry_l2'],
            'active'
        ))

    # 港股
    for code, info in HK_STOCKS.items():
        stocks_data.append((
            code,
            info['name'],
            'HK',
            info['industry_l1'],
            info['industry_l2'],
            'active'
        ))

    insert_sql = """
        INSERT INTO stocks (stock_code, stock_name, market, industry_l1, industry_l2, status)
        VALUES %s
        ON CONFLICT (stock_code) DO UPDATE SET
            stock_name = EXCLUDED.stock_name,
            industry_l1 = EXCLUDED.industry_l1,
            industry_l2 = EXCLUDED.industry_l2,
            updated_at = CURRENT_TIMESTAMP
    """

    execute_values(cur, insert_sql, stocks_data)
    conn.commit()
    print(f"✅ 导入 {len(stocks_data)} 只股票基础信息")

    cur.close()
    conn.close()


def get_stock_data_status():
    """获取每只股票的数据状态，用于增量更新判断"""
    conn = get_db_connection()
    cur = conn.cursor()

    # 获取每只股票的最新行情日期、行情数量、财务数量
    cur.execute("""
        SELECT
            s.stock_code,
            s.stock_name,
            s.market,
            (SELECT MAX(trade_date) FROM daily_quotes dq WHERE dq.stock_code = s.stock_code) as latest_quote_date,
            (SELECT COUNT(*) FROM daily_quotes dq WHERE dq.stock_code = s.stock_code) as quote_count,
            (SELECT COUNT(*) FROM financial_statements fs WHERE fs.stock_code = s.stock_code) as financial_count,
            (SELECT COUNT(*) FROM dividend_records dr WHERE dr.stock_code = s.stock_code) as dividend_count
        FROM stocks s
        WHERE s.status = 'active'
    """)

    results = {}
    for row in cur.fetchall():
        results[row[0]] = {
            'name': row[1],
            'market': row[2],
            'latest_quote_date': row[3],
            'quote_count': row[4],
            'financial_count': row[5],
            'dividend_count': row[6]
        }

    cur.close()
    conn.close()
    return results


def get_stocks_needing_update(force=False):
    """获取需要更新的股票列表

    Args:
        force: 是否强制更新所有股票

    Returns:
        dict: 需要更新的股票，分为 needs_quotes, needs_financial, needs_dividend
    """
    if force:
        # 强制模式：更新所有股票
        return {
            'needs_quotes': {**A_STOCKS, **HK_STOCKS},
            'needs_financial': {**A_STOCKS, **HK_STOCKS},
            'needs_dividend': {**A_STOCKS, **HK_STOCKS},
        }

    status = get_stock_data_status()
    today = datetime.now().date()

    needs_quotes = {}
    needs_financial = {}
    needs_dividend = {}

    all_stocks = {**A_STOCKS, **HK_STOCKS}

    for code, info in all_stocks.items():
        stock_status = status.get(code)

        if not stock_status:
            # 新股票，需要全部更新
            needs_quotes[code] = info
            needs_financial[code] = info
            needs_dividend[code] = info
            continue

        # 检查行情数据
        # 如果没有行情数据，或者最新日期距今超过1天，需要更新
        if stock_status['quote_count'] == 0:
            needs_quotes[code] = info
        elif stock_status['latest_quote_date']:
            days_old = (today - stock_status['latest_quote_date']).days
            if days_old > 1:  # 超过1天没更新
                needs_quotes[code] = info

        # 检查财务数据 - 如果少于2期，需要更新
        if stock_status['financial_count'] < 2:
            needs_financial[code] = info

        # 检查分红数据 - 如果没有分红记录，需要更新
        if stock_status['dividend_count'] == 0:
            needs_dividend[code] = info

    return {
        'needs_quotes': needs_quotes,
        'needs_financial': needs_financial,
        'needs_dividend': needs_dividend,
    }


def import_daily_quotes(code, name, years=3, incremental=True):
    """导入历史行情数据

    Args:
        code: 股票代码
        name: 股票名称
        years: 获取多少年的历史数据
        incremental: 是否增量更新（只获取最新日期之后的数据）
    """
    print(f"  获取 {code} {name} 行情数据...", end=' ')

    try:
        end_date = datetime.now().strftime("%Y%m%d")

        # 增量模式：从数据库最新日期开始获取
        if incremental:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT MAX(trade_date) FROM daily_quotes WHERE stock_code = %s
            """, (code,))
            result = cur.fetchone()
            cur.close()
            conn.close()

            if result[0]:
                # 从最新日期的下一天开始
                start_date = (result[0] + timedelta(days=1)).strftime("%Y%m%d")
                if start_date >= end_date:
                    print("✓ 已是最新")
                    return 0
            else:
                # 没有数据，获取全量
                start_date = (datetime.now() - timedelta(days=365*years)).strftime("%Y%m%d")
        else:
            start_date = (datetime.now() - timedelta(days=365*years)).strftime("%Y%m%d")

        df = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq"
        )

        if df is None or len(df) == 0:
            print("❌ 无数据")
            return 0

        conn = get_db_connection()
        cur = conn.cursor()

        quotes_data = []
        for _, row in df.iterrows():
            quotes_data.append((
                code,
                row['日期'],
                row['开盘'],
                row['最高'],
                row['最低'],
                row['收盘'],
                row.get('昨收', None),
                int(row['成交量']) * 100,  # 手转股
                row['成交额'],
                row.get('换手率', None),
                row.get('涨跌额', None),
                row.get('涨跌幅', None),
                row.get('振幅', None)
            ))

        insert_sql = """
            INSERT INTO daily_quotes (
                stock_code, trade_date, open_price, high_price, low_price,
                close_price, prev_close, volume, amount, turnover_rate,
                change_amount, change_pct, amplitude
            ) VALUES %s
            ON CONFLICT (stock_code, trade_date) DO UPDATE SET
                close_price = EXCLUDED.close_price,
                volume = EXCLUDED.volume,
                amount = EXCLUDED.amount
        """

        execute_values(cur, insert_sql, quotes_data)
        conn.commit()
        cur.close()
        conn.close()

        print(f"✅ {len(quotes_data)} 条")
        return len(quotes_data)

    except Exception as e:
        print(f"❌ 错误: {e}")
        return 0


def import_financial_statements(code, name, enable_fallback=True, enable_validation=False):
    """导入财务报表数据

    Args:
        code: 股票代码
        name: 股票名称
        enable_fallback: 是否启用后备数据源（默认启用）
        enable_validation: 是否启用数据校验

    Returns:
        导入的记录数
    """
    print(f"  获取 {code} {name} 财务数据...", end=' ')

    akshare_success = False
    akshare_data_list = []  # 存储用于校验的数据

    try:
        # 获取利润表
        income_df = ak.stock_financial_report_sina(stock=code, symbol="利润表")
        # 获取现金流量表
        cashflow_df = ak.stock_financial_report_sina(stock=code, symbol="现金流量表")
        # 获取资产负债表
        balance_df = ak.stock_financial_report_sina(stock=code, symbol="资产负债表")

        if income_df is None or len(income_df) == 0:
            print("❌ 无数据")
            return 0

        conn = get_db_connection()
        cur = conn.cursor()

        # 导入所有报告期数据（年报、半年报、季报）
        financial_data = []
        for i in range(min(len(income_df), 20)):  # 最近20期（约5年所有报告期）
            try:
                report_date = income_df.iloc[i]['报告日']
                # 格式是 20241231 或 2024-12-31
                report_date_str = str(report_date).replace('-', '')

                # 确定报告期类型
                if report_date_str.endswith('1231'):
                    report_type = 'annual'
                elif report_date_str.endswith('0630'):
                    report_type = 'semi_annual'
                elif report_date_str.endswith('0930'):
                    report_type = 'q3'
                elif report_date_str.endswith('0331'):
                    report_type = 'q1'
                else:
                    continue  # 跳过非标准报告期

                report_year = int(report_date_str[:4])

                # 从利润表提取
                revenue = income_df.iloc[i].get('营业收入', None)
                net_profit = income_df.iloc[i].get('净利润', None)
                interest_expense = income_df.iloc[i].get('财务费用', None)

                # 从现金流量表提取
                operating_cf = None
                capex = None
                if i < len(cashflow_df):
                    operating_cf = cashflow_df.iloc[i].get('经营活动产生的现金流量净额', None)
                    # 新浪API字段名为"...所支付的现金"，尝试两种可能的字段名
                    capex = cashflow_df.iloc[i].get('购建固定资产、无形资产和其他长期资产所支付的现金', None)
                    if capex is None or pd.isna(capex):
                        capex = cashflow_df.iloc[i].get('购建固定资产、无形资产和其他长期资产支付的现金', None)

                # 从资产负债表提取
                total_assets = None
                total_liabilities = None
                total_equity = None
                cash_and_equivalents = None
                short_term_debt = None
                long_term_debt = None
                bonds_payable = None
                current_portion_of_long_term_debt = None
                accounts_receivable = None
                inventory = None
                if i < len(balance_df):
                    total_assets = balance_df.iloc[i].get('资产总计', None)
                    total_liabilities = balance_df.iloc[i].get('负债合计', None)
                    total_equity = balance_df.iloc[i].get('所有者权益合计', None)
                    # 现金及等价物
                    cash_and_equivalents = balance_df.iloc[i].get('货币资金', None)
                    # 有息负债
                    short_term_debt = balance_df.iloc[i].get('短期借款', None)
                    long_term_debt = balance_df.iloc[i].get('长期借款', None)
                    bonds_payable = balance_df.iloc[i].get('应付债券', None)
                    current_portion_of_long_term_debt = balance_df.iloc[i].get('一年内到期的非流动负债', None)
                    # 应收账款和存货
                    accounts_receivable = balance_df.iloc[i].get('应收账款', None)
                    inventory = balance_df.iloc[i].get('存货', None)

                # 从利润表提取费用项
                rd_expense = None
                selling_expense = None
                admin_expense = None
                if i < len(income_df):
                    rd_expense = income_df.iloc[i].get('研发费用', None)
                    selling_expense = income_df.iloc[i].get('销售费用', None)
                    admin_expense = income_df.iloc[i].get('管理费用', None)

                # 转换为数值，处理None
                def to_decimal(val):
                    if val is None or pd.isna(val):
                        return None
                    try:
                        return float(val)
                    except:
                        return None

                financial_data.append((
                    code,
                    report_year,
                    report_type,  # 动态报告期类型
                    to_decimal(revenue),
                    to_decimal(net_profit),
                    to_decimal(total_assets),
                    to_decimal(total_liabilities),
                    to_decimal(total_equity),
                    to_decimal(operating_cf),
                    None,  # investing_cash_flow
                    None,  # financing_cash_flow
                    to_decimal(operating_cf) - to_decimal(capex) if operating_cf and capex else None,  # free_cash_flow
                    to_decimal(cash_and_equivalents),
                    to_decimal(short_term_debt),
                    to_decimal(long_term_debt),
                    to_decimal(bonds_payable),
                    to_decimal(current_portion_of_long_term_debt),
                    to_decimal(interest_expense),
                    to_decimal(accounts_receivable),
                    to_decimal(inventory),
                    to_decimal(rd_expense),
                    to_decimal(selling_expense),
                    to_decimal(admin_expense)
                ))

            except Exception as e:
                continue

        if financial_data:
            insert_sql = """
                INSERT INTO financial_statements (
                    stock_code, report_year, report_type, revenue, net_profit,
                    total_assets, total_liabilities, total_equity,
                    operating_cash_flow, investing_cash_flow, financing_cash_flow, free_cash_flow,
                    cash_and_equivalents, short_term_debt, long_term_debt,
                    bonds_payable, current_portion_of_long_term_debt, interest_expense,
                    accounts_receivable, inventory, rd_expense, selling_expense, admin_expense
                ) VALUES %s
                ON CONFLICT (stock_code, report_year, report_type) DO UPDATE SET
                    revenue = EXCLUDED.revenue,
                    net_profit = EXCLUDED.net_profit,
                    total_assets = EXCLUDED.total_assets,
                    total_liabilities = EXCLUDED.total_liabilities,
                    total_equity = EXCLUDED.total_equity,
                    operating_cash_flow = EXCLUDED.operating_cash_flow,
                    free_cash_flow = EXCLUDED.free_cash_flow,
                    cash_and_equivalents = EXCLUDED.cash_and_equivalents,
                    short_term_debt = EXCLUDED.short_term_debt,
                    long_term_debt = EXCLUDED.long_term_debt,
                    bonds_payable = EXCLUDED.bonds_payable,
                    current_portion_of_long_term_debt = EXCLUDED.current_portion_of_long_term_debt,
                    interest_expense = EXCLUDED.interest_expense,
                    accounts_receivable = EXCLUDED.accounts_receivable,
                    inventory = EXCLUDED.inventory,
                    rd_expense = EXCLUDED.rd_expense,
                    selling_expense = EXCLUDED.selling_expense,
                    admin_expense = EXCLUDED.admin_expense,
                    updated_at = CURRENT_TIMESTAMP
            """
            execute_values(cur, insert_sql, financial_data)
            conn.commit()
            akshare_success = True

            # 保存最新年报数据用于校验
            if financial_data and enable_validation:
                latest = financial_data[0]
                akshare_data_list.append({
                    'report_year': latest[1],
                    'revenue': latest[3],
                    'net_profit': latest[4],
                    'total_assets': latest[5],
                    'total_liabilities': latest[6],
                    'total_equity': latest[7],
                    'operating_cash_flow': latest[8],
                    'free_cash_flow': latest[11],
                    'cash_and_equivalents': latest[12],
                    'accounts_receivable': latest[18],
                    'inventory': latest[19],
                    'rd_expense': latest[20],
                })

        cur.close()
        conn.close()

        print(f"✅ {len(financial_data)} 期")

        # 数据校验（如果启用）
        if enable_validation and akshare_data_list:
            latest_year = akshare_data_list[0].get('report_year')
            fallback_data = get_fallback_financial_data(code, 'CN', latest_year, enable_fallback=True)
            validate_financial_data(akshare_data_list[0], fallback_data, code, latest_year, enable_validation=True)

        return len(financial_data)

    except Exception as e:
        print(f"❌ 错误: {e}")

        # 后备数据源：akshare失败时尝试从财报API获取
        if enable_fallback:
            print(f"  [后备] 尝试从财报API获取 {code} 数据...")
            fallback_data = get_fallback_financial_data(code, 'CN', enable_fallback=True)

            if fallback_data:
                conn = get_db_connection()
                cur = conn.cursor()
                count = insert_fallback_data_to_db(fallback_data, code, conn, cur)
                cur.close()
                conn.close()
                if count > 0:
                    print(f"  [后备] ✅ 成功从财报API获取 {count} 期数据")
                    return count

        return 0


def import_dividend_records(code, name):
    """导入分红记录"""
    print(f"  获取 {code} {name} 分红数据...", end=' ')

    try:
        df = ak.stock_dividend_cninfo(symbol=code)

        if df is None or len(df) == 0:
            print("❌ 无数据")
            return 0

        conn = get_db_connection()
        cur = conn.cursor()

        dividend_data = []
        for _, row in df.iterrows():
            try:
                # 报告时间格式如 "2023年报"，提取年份
                report_time = row.get('报告时间', '')
                dividend_year = None
                if report_time:
                    year_match = re.search(r'(\d{4})', str(report_time))
                    if year_match:
                        dividend_year = int(year_match.group(1))

                # 派息比例是每10股派息金额，转换为每股
                payout_ratio = row.get('派息比例', 0)
                if payout_ratio and not pd.isna(payout_ratio):
                    cash_dividend = float(payout_ratio) / 10
                else:
                    cash_dividend = None

                # 除权日字段
                ex_date = row.get('除权日', None)
                if pd.isna(ex_date) or ex_date is None:
                    ex_date = None

                dividend_data.append((
                    code,
                    ex_date,
                    dividend_year,
                    cash_dividend,
                    'completed'
                ))
            except Exception as e:
                continue

        if dividend_data:
            insert_sql = """
                INSERT INTO dividend_records (
                    stock_code, ex_dividend_date, dividend_year, cash_dividend, status
                ) VALUES %s
                ON CONFLICT DO NOTHING
            """
            execute_values(cur, insert_sql, dividend_data)
            conn.commit()

        cur.close()
        conn.close()

        print(f"✅ {len(dividend_data)} 次")
        return len(dividend_data)

    except Exception as e:
        print(f"❌ 错误: {e}")
        return 0


def to_python_type(val):
    """将numpy类型转换为Python原生类型"""
    if val is None or pd.isna(val):
        return None
    if hasattr(val, 'item'):  # numpy类型
        return val.item()
    return val


# ============ 后备数据源辅助函数 ============

def get_fallback_financial_data(code, market, year=None, enable_fallback=True):
    """从财报API获取后备财务数据

    Args:
        code: 股票代码
        market: 'CN' 或 'HK'
        year: 报告年份（可选）
        enable_fallback: 是否启用后备

    Returns:
        FinancialData 对象或 None
    """
    if not enable_fallback:
        return None

    try:
        client = get_report_client()
        if not client.is_available():
            logger.debug(f"财报API不可用，跳过后备获取 {code}")
            return None

        market_enum = Market.CN if market == 'CN' else Market.HK
        data = client.get_financial_data(code, market_enum, year)

        if data:
            logger.info(f"[后备] 成功从财报API获取 {code} {year or '最新'}年数据")
        return data

    except Exception as e:
        logger.warning(f"[后备] 获取 {code} 财务数据失败: {e}")
        return None


def import_hk_interim_from_api(code, name, conn, cur):
    """从财报API获取港股的季报/半年报数据

    akshare的港股财务报表接口只有年报数据，
    季报/半年报需要从财报API（港交所PDF）提取。

    Args:
        code: 股票代码
        name: 股票名称
        conn: 数据库连接
        cur: 数据库游标

    Returns:
        导入的记录数
    """
    try:
        client = get_report_client()
        if not client.is_available():
            logger.debug(f"财报API不可用，跳过港股季报/半年报获取 {code}")
            return 0

        count = 0

        # 获取半年报和季报
        for report_type in [ReportType.SEMI_ANNUAL, ReportType.QUARTERLY]:
            try:
                # 搜索报告
                reports = client.search_reports(code, Market.HK, report_type, max_count=5)
                if not reports:
                    continue

                logger.info(f"  [财报API] 找到 {code} {report_type.value} {len(reports)}份")

                for report in reports:
                    try:
                        year = report.get('year')
                        if not year:
                            # 从release_time提取年份
                            release_time = report.get('release_time', '')
                            if release_time:
                                import re
                                match = re.search(r'(\d{4})', release_time)
                                if match:
                                    year = int(match.group(1))

                        if not year:
                            continue

                        # 下载并提取数据
                        download_result = client.download_report(code, Market.HK, report_type, max_count=1)
                        if not download_result:
                            continue

                        pdf_files = download_result.get("files", [])
                        pdf_ids = download_result.get("pdf_ids", [])

                        if not pdf_files and not pdf_ids:
                            continue

                        # 提取财务数据
                        if pdf_files:
                            extracted = client.extract_content(pdf_path=pdf_files[0])
                        else:
                            extracted = client.extract_content(pdf_id=pdf_ids[0])

                        if not extracted:
                            continue

                        # 转换并插入数据库（注意：港股财报单位是百万，需转换为元）
                        financial_data = client._convert_to_financial_data(extracted, year)
                        financial_data.report_type = report_type.value

                        # 港股财报数据单位转换：百万 -> 元
                        MILLION = 1_000_000
                        if financial_data.revenue:
                            financial_data.revenue = float(financial_data.revenue) * MILLION
                        if financial_data.net_profit:
                            financial_data.net_profit = float(financial_data.net_profit) * MILLION
                        if financial_data.total_assets:
                            financial_data.total_assets = float(financial_data.total_assets) * MILLION
                        if financial_data.total_liabilities:
                            financial_data.total_liabilities = float(financial_data.total_liabilities) * MILLION
                        if financial_data.operating_cash_flow:
                            financial_data.operating_cash_flow = float(financial_data.operating_cash_flow) * MILLION

                        # 确定报告期类型映射
                        db_report_type = report_type.value
                        if report_type == ReportType.QUARTERLY:
                            # 季报需要根据发布时间判断是Q1还是Q3
                            release_time = report.get('release_time', '')
                            if '05' in release_time or '04' in release_time:
                                db_report_type = 'q1'
                            else:
                                db_report_type = 'q3'

                        db_dict = financial_data.to_db_dict()
                        db_dict['report_type'] = db_report_type

                        # 插入数据库
                        cur.execute("""
                            INSERT INTO financial_statements (
                                stock_code, report_year, report_type,
                                revenue, net_profit, net_profit_deducted,
                                total_assets, total_liabilities, total_equity,
                                operating_cash_flow, investing_cash_flow, financing_cash_flow,
                                free_cash_flow, roe, eps,
                                cash_and_equivalents, short_term_debt, long_term_debt,
                                accounts_receivable, inventory, rd_expense
                            ) VALUES (
                                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                            )
                            ON CONFLICT (stock_code, report_year, report_type)
                            DO UPDATE SET
                                revenue = EXCLUDED.revenue,
                                net_profit = EXCLUDED.net_profit,
                                total_assets = EXCLUDED.total_assets,
                                updated_at = NOW()
                        """, (
                            code, year, db_report_type,
                            db_dict.get('revenue'), db_dict.get('net_profit'), db_dict.get('net_profit_deducted'),
                            db_dict.get('total_assets'), db_dict.get('total_liabilities'), db_dict.get('total_equity'),
                            db_dict.get('operating_cash_flow'), db_dict.get('investing_cash_flow'), db_dict.get('financing_cash_flow'),
                            db_dict.get('free_cash_flow'), db_dict.get('roe'), db_dict.get('eps'),
                            db_dict.get('cash_and_equivalents'), db_dict.get('short_term_debt'), db_dict.get('long_term_debt'),
                            db_dict.get('accounts_receivable'), db_dict.get('inventory'), db_dict.get('rd_expense')
                        ))

                        count += 1
                        logger.info(f"  [财报API] 导入 {code} {year} {db_report_type}")

                        # 只导入最近一期
                        break

                    except Exception as e:
                        logger.warning(f"  [财报API] 处理 {code} {report_type.value} 失败: {e}")
                        continue

            except Exception as e:
                logger.warning(f"  [财报API] 获取 {code} {report_type.value} 失败: {e}")
                continue

        if count > 0:
            conn.commit()

        return count

    except Exception as e:
        logger.warning(f"[财报API] 获取 {code} 季报/半年报失败: {e}")
        return 0


def validate_financial_data(akshare_data, fallback_data, stock_code, report_year, enable_validation=False):
    """校验akshare和后备数据的一致性

    Args:
        akshare_data: akshare获取的数据（字典格式）
        fallback_data: FinancialData对象
        stock_code: 股票代码
        report_year: 报告年份
        enable_validation: 是否启用校验

    Returns:
        ValidationReport 或 None
    """
    if not enable_validation or not fallback_data:
        return None

    try:
        validator = get_validator()

        # 将 FinancialData 转换为字典
        fallback_dict = fallback_data.to_db_dict() if fallback_data else {}

        report = validator.validate(
            akshare_data=akshare_data,
            report_api_data=fallback_dict,
            stock_code=stock_code,
            report_year=report_year
        )

        validator.log_report(report)

        # 如果有问题，保存报告
        if report.has_issues:
            validator.save_report(report)

        return report

    except Exception as e:
        logger.warning(f"[校验] {stock_code} 数据校验失败: {e}")
        return None


def insert_fallback_data_to_db(fallback_data, stock_code, conn, cur):
    """将后备数据插入数据库

    Args:
        fallback_data: FinancialData对象
        stock_code: 股票代码
        conn: 数据库连接
        cur: 数据库游标

    Returns:
        插入的记录数
    """
    if not fallback_data:
        return 0

    try:
        db_data = fallback_data.to_db_dict()

        insert_sql = """
            INSERT INTO financial_statements (
                stock_code, report_year, report_type, revenue, net_profit,
                net_profit_deducted, total_assets, total_liabilities, total_equity,
                operating_cash_flow, investing_cash_flow, financing_cash_flow, free_cash_flow,
                cash_and_equivalents, short_term_debt, long_term_debt,
                accounts_receivable, inventory, rd_expense, selling_expense, admin_expense,
                eps, roe, asset_liability_ratio
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (stock_code, report_year, report_type) DO UPDATE SET
                revenue = COALESCE(EXCLUDED.revenue, financial_statements.revenue),
                net_profit = COALESCE(EXCLUDED.net_profit, financial_statements.net_profit),
                net_profit_deducted = COALESCE(EXCLUDED.net_profit_deducted, financial_statements.net_profit_deducted),
                total_assets = COALESCE(EXCLUDED.total_assets, financial_statements.total_assets),
                total_liabilities = COALESCE(EXCLUDED.total_liabilities, financial_statements.total_liabilities),
                total_equity = COALESCE(EXCLUDED.total_equity, financial_statements.total_equity),
                operating_cash_flow = COALESCE(EXCLUDED.operating_cash_flow, financial_statements.operating_cash_flow),
                investing_cash_flow = COALESCE(EXCLUDED.investing_cash_flow, financial_statements.investing_cash_flow),
                financing_cash_flow = COALESCE(EXCLUDED.financing_cash_flow, financial_statements.financing_cash_flow),
                free_cash_flow = COALESCE(EXCLUDED.free_cash_flow, financial_statements.free_cash_flow),
                cash_and_equivalents = COALESCE(EXCLUDED.cash_and_equivalents, financial_statements.cash_and_equivalents),
                short_term_debt = COALESCE(EXCLUDED.short_term_debt, financial_statements.short_term_debt),
                long_term_debt = COALESCE(EXCLUDED.long_term_debt, financial_statements.long_term_debt),
                accounts_receivable = COALESCE(EXCLUDED.accounts_receivable, financial_statements.accounts_receivable),
                inventory = COALESCE(EXCLUDED.inventory, financial_statements.inventory),
                rd_expense = COALESCE(EXCLUDED.rd_expense, financial_statements.rd_expense),
                eps = COALESCE(EXCLUDED.eps, financial_statements.eps),
                roe = COALESCE(EXCLUDED.roe, financial_statements.roe),
                updated_at = CURRENT_TIMESTAMP
        """

        cur.execute(insert_sql, (
            stock_code,
            db_data.get('report_year'),
            db_data.get('report_type', 'annual'),
            db_data.get('revenue'),
            db_data.get('net_profit'),
            db_data.get('net_profit_deducted'),
            db_data.get('total_assets'),
            db_data.get('total_liabilities'),
            db_data.get('total_equity'),
            db_data.get('operating_cash_flow'),
            db_data.get('investing_cash_flow'),
            db_data.get('financing_cash_flow'),
            db_data.get('free_cash_flow'),
            db_data.get('cash_and_equivalents'),
            db_data.get('short_term_debt'),
            db_data.get('long_term_debt'),
            db_data.get('accounts_receivable'),
            db_data.get('inventory'),
            db_data.get('rd_expense'),
            db_data.get('selling_expense'),
            db_data.get('admin_expense'),
            db_data.get('eps'),
            db_data.get('roe'),
            db_data.get('asset_liability_ratio')
        ))

        conn.commit()
        logger.info(f"[后备] 成功插入 {stock_code} {db_data.get('report_year')}年财务数据")
        return 1

    except Exception as e:
        logger.error(f"[后备] 插入 {stock_code} 财务数据失败: {e}")
        conn.rollback()
        return 0


def import_realtime_quotes():
    """导入A股实时行情（用于获取市值、PE、PB、股本等）"""
    print("\n=== 获取A股实时行情数据 ===")

    try:
        df = ak.stock_zh_a_spot_em()

        if df is None or len(df) == 0:
            print("❌ 获取实时行情失败")
            return

        conn = get_db_connection()
        cur = conn.cursor()

        updated = 0

        for code in A_STOCKS.keys():
            stock_row = df[df['代码'] == code]
            if len(stock_row) == 0:
                continue

            row = stock_row.iloc[0]

            try:
                total_market_cap = to_python_type(row.get('总市值', None))
                close_price = to_python_type(row.get('最新价', None))

                # 计算总股本 = 总市值 / 股价
                total_shares = None
                if total_market_cap and close_price and close_price > 0:
                    total_shares = int(total_market_cap / close_price)

                # 更新 daily_quotes 表
                update_quotes_sql = """
                    UPDATE daily_quotes
                    SET total_market_cap = %s,
                        float_market_cap = %s,
                        pe_ttm = %s,
                        pb = %s
                    WHERE stock_code = %s AND trade_date = (
                        SELECT MAX(trade_date) FROM daily_quotes WHERE stock_code = %s
                    )
                """
                cur.execute(update_quotes_sql, (
                    total_market_cap,
                    to_python_type(row.get('流通市值', None)),
                    to_python_type(row.get('市盈率', None)),  # 修正字段名
                    to_python_type(row.get('市净率', None)),
                    code,
                    code
                ))

                # 更新 stocks 表的 total_shares
                if total_shares:
                    update_stocks_sql = """
                        UPDATE stocks
                        SET total_shares = %s,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE stock_code = %s
                    """
                    cur.execute(update_stocks_sql, (total_shares, code))

                updated += 1
            except Exception as e:
                print(f"  {code} 更新失败: {e}")
                continue

        conn.commit()
        cur.close()
        conn.close()

        print(f"✅ 更新 {updated} 只A股的市值和股本数据")

    except Exception as e:
        print(f"❌ 获取A股实时行情失败: {e}")


# ============ 港股数据导入函数 ============

def import_hk_daily_quotes(code, name, years=3, incremental=True):
    """导入港股历史行情数据

    Args:
        code: 股票代码
        name: 股票名称
        years: 获取多少年的历史数据
        incremental: 是否增量更新
    """
    print(f"  获取 {code} {name} 行情数据...", end=' ')

    try:
        # 增量模式：检查数据库中的最新日期
        if incremental:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                SELECT MAX(trade_date) FROM daily_quotes WHERE stock_code = %s
            """, (code,))
            result = cur.fetchone()
            cur.close()
            conn.close()

            latest_date = result[0] if result[0] else None
        else:
            latest_date = None

        df = ak.stock_hk_daily(symbol=code, adjust="qfq")

        if df is None or len(df) == 0:
            print("❌ 无数据")
            return 0

        # 处理日期格式
        df['date'] = pd.to_datetime(df['date'])

        # 增量模式：只取最新日期之后的数据
        if incremental and latest_date:
            df = df[df['date'].dt.date > latest_date]
            if len(df) == 0:
                print("✓ 已是最新")
                return 0
        else:
            # 只取最近N年的数据
            cutoff_date = datetime.now() - timedelta(days=365*years)
            df = df[df['date'] >= cutoff_date]

        conn = get_db_connection()
        cur = conn.cursor()

        quotes_data = []
        for _, row in df.iterrows():
            quotes_data.append((
                code,
                row['date'],
                row['open'],
                row['high'],
                row['low'],
                row['close'],
                None,  # prev_close
                int(row['volume']),
                None,  # amount
                None,  # turnover_rate
                None,  # change_amount
                None,  # change_pct
                None   # amplitude
            ))

        insert_sql = """
            INSERT INTO daily_quotes (
                stock_code, trade_date, open_price, high_price, low_price,
                close_price, prev_close, volume, amount, turnover_rate,
                change_amount, change_pct, amplitude
            ) VALUES %s
            ON CONFLICT (stock_code, trade_date) DO UPDATE SET
                close_price = EXCLUDED.close_price,
                volume = EXCLUDED.volume
        """

        execute_values(cur, insert_sql, quotes_data)
        conn.commit()
        cur.close()
        conn.close()

        print(f"✅ {len(quotes_data)} 条")
        return len(quotes_data)

    except Exception as e:
        print(f"❌ 错误: {e}")
        return 0


def extract_hk_report_item(df, item_name, report_date=None):
    """从港股财务报表长表中提取指定指标"""
    if df is None or len(df) == 0:
        return None

    item_df = df[df['STD_ITEM_NAME'] == item_name]
    if len(item_df) == 0:
        return None

    if report_date:
        # 获取指定报告期的数据
        item_df = item_df[item_df['REPORT_DATE'] == report_date]
    else:
        # 获取最新的数据
        item_df = item_df.sort_values('REPORT_DATE', ascending=False)

    if len(item_df) == 0:
        return None

    val = item_df.iloc[0]['AMOUNT']
    if pd.isna(val):
        return None
    return float(val)


def import_hk_financial(code, name, enable_fallback=True, enable_validation=False):
    """导入港股财务数据（使用完整财务报表接口）

    Args:
        code: 股票代码
        name: 股票名称
        enable_fallback: 是否启用后备数据源（默认启用）
        enable_validation: 是否启用数据校验

    Returns:
        导入的记录数
    """
    print(f"  获取 {code} {name} 财务数据...", end=' ')

    akshare_data_for_validation = None  # 存储用于校验的数据

    try:
        # 获取资产负债表
        balance_df = ak.stock_financial_hk_report_em(stock=code, symbol="资产负债表")
        # 获取现金流量表
        cf_df = ak.stock_financial_hk_report_em(stock=code, symbol="现金流量表")
        # 获取利润表
        income_df = ak.stock_financial_hk_report_em(stock=code, symbol="利润表")

        if balance_df is None or len(balance_df) == 0:
            print("❌ 无数据")
            return 0

        conn = get_db_connection()
        cur = conn.cursor()

        # 获取所有可用的报告期（年报 + 半年报 + 季报）
        # 部分港股也有季报，先检查所有可用报告期
        all_report_dates = balance_df['REPORT_DATE'].unique()
        valid_report_dates = []
        for rd in all_report_dates:
            rd_str = str(rd) if rd else ''
            # 支持所有标准报告期: 03-31(Q1), 06-30(半年报), 09-30(Q3), 12-31(年报)
            if '12-31' in rd_str or '06-30' in rd_str or '09-30' in rd_str or '03-31' in rd_str:
                valid_report_dates.append(rd_str)
        report_dates = sorted(valid_report_dates, reverse=True)[:20]  # 最近20期（约5年所有报告期）

        count = 0
        for report_date in report_dates:
            try:
                # 确定报告期类型
                if '12-31' in report_date:
                    report_type = 'annual'
                elif '06-30' in report_date:
                    report_type = 'semi_annual'
                elif '09-30' in report_date:
                    report_type = 'q3'
                elif '03-31' in report_date:
                    report_type = 'q1'
                else:
                    continue

                # 提取报告年份
                report_year = int(report_date[:4])

                # 从资产负债表提取
                total_assets = extract_hk_report_item(balance_df, '总资产', report_date)
                total_liabilities = extract_hk_report_item(balance_df, '总负债', report_date)
                total_equity = extract_hk_report_item(balance_df, '净资产', report_date)
                cash_and_equivalents = extract_hk_report_item(balance_df, '现金及等价物', report_date)
                short_deposit = extract_hk_report_item(balance_df, '短期存款', report_date)
                short_term_debt = extract_hk_report_item(balance_df, '短期贷款', report_date)
                long_term_debt = extract_hk_report_item(balance_df, '长期贷款', report_date)
                # 融资租赁负债也算有息负债
                lease_liability_current = extract_hk_report_item(balance_df, '融资租赁负债(流动)', report_date)
                lease_liability_noncurrent = extract_hk_report_item(balance_df, '融资租赁负债(非流动)', report_date)

                # 合并现金：现金及等价物 + 短期存款
                if cash_and_equivalents is not None and short_deposit is not None:
                    cash_and_equivalents = cash_and_equivalents + short_deposit
                elif short_deposit is not None:
                    cash_and_equivalents = short_deposit

                # 从现金流量表提取
                operating_cash_flow = extract_hk_report_item(cf_df, '经营业务现金净额', report_date)
                investing_cash_flow = extract_hk_report_item(cf_df, '投资业务现金净额', report_date)
                financing_cash_flow = extract_hk_report_item(cf_df, '融资业务现金净额', report_date)
                capex = extract_hk_report_item(cf_df, '购建固定资产', report_date)
                capex_intangible = extract_hk_report_item(cf_df, '购建无形资产及其他资产', report_date)
                interest_paid = extract_hk_report_item(cf_df, '已付利息(融资)', report_date)

                # 合并CapEx
                if capex is not None and capex_intangible is not None:
                    capex = abs(capex) + abs(capex_intangible)
                elif capex is not None:
                    capex = abs(capex)
                elif capex_intangible is not None:
                    capex = abs(capex_intangible)

                # 计算自由现金流
                free_cash_flow = None
                if operating_cash_flow is not None and capex is not None:
                    free_cash_flow = operating_cash_flow - capex

                # 从利润表提取 (港股指标名称与A股不同)
                revenue = extract_hk_report_item(income_df, '营业额', report_date)
                if revenue is None:
                    revenue = extract_hk_report_item(income_df, '营运收入', report_date)
                net_profit = extract_hk_report_item(income_df, '股东应占溢利', report_date)
                if net_profit is None:
                    net_profit = extract_hk_report_item(income_df, '除税后溢利', report_date)
                interest_expense = extract_hk_report_item(income_df, '融资成本', report_date)

                # 计算资产负债率
                asset_liability_ratio = None
                if total_assets and total_liabilities:
                    asset_liability_ratio = (total_liabilities / total_assets) * 100

                # 计算ROE
                roe = None
                if net_profit and total_equity and total_equity > 0:
                    roe = (net_profit / total_equity) * 100

                insert_sql = """
                    INSERT INTO financial_statements (
                        stock_code, report_year, report_type,
                        revenue, net_profit, total_assets, total_liabilities, total_equity,
                        operating_cash_flow, investing_cash_flow, financing_cash_flow,
                        free_cash_flow, roe, asset_liability_ratio,
                        cash_and_equivalents, short_term_debt, long_term_debt,
                        interest_expense
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (stock_code, report_year, report_type) DO UPDATE SET
                        revenue = EXCLUDED.revenue,
                        net_profit = EXCLUDED.net_profit,
                        total_assets = EXCLUDED.total_assets,
                        total_liabilities = EXCLUDED.total_liabilities,
                        total_equity = EXCLUDED.total_equity,
                        operating_cash_flow = EXCLUDED.operating_cash_flow,
                        investing_cash_flow = EXCLUDED.investing_cash_flow,
                        financing_cash_flow = EXCLUDED.financing_cash_flow,
                        free_cash_flow = EXCLUDED.free_cash_flow,
                        roe = EXCLUDED.roe,
                        asset_liability_ratio = EXCLUDED.asset_liability_ratio,
                        cash_and_equivalents = EXCLUDED.cash_and_equivalents,
                        short_term_debt = EXCLUDED.short_term_debt,
                        long_term_debt = EXCLUDED.long_term_debt,
                        interest_expense = EXCLUDED.interest_expense,
                        updated_at = CURRENT_TIMESTAMP
                """
                cur.execute(insert_sql, (
                    code, report_year, report_type,  # 动态报告期类型
                    revenue, net_profit, total_assets, total_liabilities, total_equity,
                    operating_cash_flow, investing_cash_flow, financing_cash_flow,
                    free_cash_flow, roe, asset_liability_ratio,
                    cash_and_equivalents, short_term_debt, long_term_debt,
                    interest_expense
                ))
                count += 1

                # 保存最新年报数据用于校验（只保存第一条，即最新的）
                if enable_validation and akshare_data_for_validation is None:
                    akshare_data_for_validation = {
                        'report_year': report_year,
                        'revenue': revenue,
                        'net_profit': net_profit,
                        'total_assets': total_assets,
                        'total_liabilities': total_liabilities,
                        'total_equity': total_equity,
                        'operating_cash_flow': operating_cash_flow,
                        'investing_cash_flow': investing_cash_flow,
                        'financing_cash_flow': financing_cash_flow,
                        'free_cash_flow': free_cash_flow,
                        'cash_and_equivalents': cash_and_equivalents,
                        'roe': roe,
                    }

            except Exception as e:
                print(f"\n    {report_date} 处理失败: {e}")
                continue

        conn.commit()
        cur.close()
        conn.close()

        print(f"✅ {count} 期 (年报)")

        # akshare只有年报数据，从财报API获取季报/半年报
        if enable_fallback:
            conn2 = get_db_connection()
            cur2 = conn2.cursor()
            interim_count = import_hk_interim_from_api(code, name, conn2, cur2)
            cur2.close()
            conn2.close()
            if interim_count > 0:
                print(f"  [财报API] ✅ 额外导入 {interim_count} 期季报/半年报")
                count += interim_count

        # 数据校验（如果启用）
        if enable_validation and akshare_data_for_validation:
            latest_year = akshare_data_for_validation.get('report_year')
            fallback_data = get_fallback_financial_data(code, 'HK', latest_year, enable_fallback=True)
            validate_financial_data(akshare_data_for_validation, fallback_data, code, latest_year, enable_validation=True)

        return count

    except Exception as e:
        print(f"❌ 错误: {e}")

        # 后备数据源：akshare失败时尝试从财报API获取
        if enable_fallback:
            print(f"  [后备] 尝试从财报API获取 {code} 数据...")
            fallback_data = get_fallback_financial_data(code, 'HK', enable_fallback=True)

            if fallback_data:
                conn = get_db_connection()
                cur = conn.cursor()
                count = insert_fallback_data_to_db(fallback_data, code, conn, cur)
                cur.close()
                conn.close()
                if count > 0:
                    print(f"  [后备] ✅ 成功从财报API获取 {count} 期数据")
                    return count

        return 0


def import_hk_dividend(code, name):
    """导入港股分红记录"""
    print(f"  获取 {code} {name} 分红数据...", end=' ')

    try:
        df = ak.stock_hk_dividend_payout_em(symbol=code)

        if df is None or len(df) == 0:
            print("❌ 无数据")
            return 0

        conn = get_db_connection()
        cur = conn.cursor()

        dividend_data = []
        for _, row in df.iterrows():
            try:
                # 提取财政年度
                dividend_year = row.get('财政年度', None)
                if pd.isna(dividend_year):
                    continue

                # 从分红方案中提取金额
                scheme = row.get('分红方案', '')
                cash_dividend = None
                if scheme and '每股派' in str(scheme):
                    # 支持美元、港币、人民币三种币种
                    match = re.search(r'每股派(?:美元|港币|人民币)?(\d+\.?\d*)', str(scheme))
                    if match:
                        cash_dividend = float(match.group(1))

                ex_date = row.get('除净日', None)
                if pd.isna(ex_date):
                    ex_date = None

                dividend_data.append((
                    code,
                    ex_date,
                    int(dividend_year) if dividend_year else None,
                    cash_dividend,
                    'completed'
                ))
            except Exception as e:
                continue

        if dividend_data:
            insert_sql = """
                INSERT INTO dividend_records (
                    stock_code, ex_dividend_date, dividend_year, cash_dividend, status
                ) VALUES %s
                ON CONFLICT DO NOTHING
            """
            execute_values(cur, insert_sql, dividend_data)
            conn.commit()

        cur.close()
        conn.close()

        print(f"✅ {len(dividend_data)} 次")
        return len(dividend_data)

    except Exception as e:
        print(f"❌ 错误: {e}")
        return 0


def import_hk_realtime_quotes():
    """导入港股财务指标（用于获取市值、PE、PB、股本等）

    注意：stock_hk_spot_em() 不包含市值字段，需要使用 stock_hk_financial_indicator_em()
    """
    print("\n=== 获取港股财务指标数据 ===")

    conn = get_db_connection()
    cur = conn.cursor()

    updated = 0

    for code, info in HK_STOCKS.items():
        try:
            print(f"  获取 {code} {info['name']} 财务指标...", end=' ')

            # 使用财务指标接口获取市值、股本、PE、PB
            df = ak.stock_hk_financial_indicator_em(symbol=code)

            if df is None or len(df) == 0:
                print("无数据")
                continue

            # 提取关键字段
            total_market_cap = to_python_type(df['总市值(港元)'].values[0] if '总市值(港元)' in df.columns else None)
            total_shares = to_python_type(df['已发行股本(股)'].values[0] if '已发行股本(股)' in df.columns else None)
            pe_ttm = to_python_type(df['市盈率'].values[0] if '市盈率' in df.columns else None)
            pb = to_python_type(df['市净率'].values[0] if '市净率' in df.columns else None)

            # 转换股本为整数
            if total_shares:
                total_shares = int(total_shares)

            # 更新 daily_quotes 表
            update_quotes_sql = """
                UPDATE daily_quotes
                SET total_market_cap = %s,
                    pe_ttm = %s,
                    pb = %s
                WHERE stock_code = %s AND trade_date = (
                    SELECT MAX(trade_date) FROM daily_quotes WHERE stock_code = %s
                )
            """
            cur.execute(update_quotes_sql, (
                total_market_cap,
                pe_ttm,
                pb,
                code,
                code
            ))

            # 更新 stocks 表的 total_shares
            if total_shares:
                update_stocks_sql = """
                    UPDATE stocks
                    SET total_shares = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE stock_code = %s
                """
                cur.execute(update_stocks_sql, (total_shares, code))

            updated += 1
            print(f"✓ 市值={total_market_cap}, 股本={total_shares}, PE={pe_ttm}, PB={pb}")

            time.sleep(0.5)  # 避免请求过快

        except Exception as e:
            print(f"✗ 失败: {e}")
            continue

    conn.commit()
    cur.close()
    conn.close()

    print(f"✅ 更新 {updated} 只港股的市值和股本数据")


def import_hk_buyback_data():
    """导入港股回购数据

    简化策略：
    1. 从现金流量表获取"回购股份"支出
    2. 直接记录所有回购金额，不验证是否为注销型

    理由：
    - 港股回购绝大多数(99%+)都是注销型，库存股回购极少见
    - 免费数据源无法提供准确的历史股本数据进行验证
    - EPS反推方法误差较大(2-3%)，可能大于实际股本变化
    """
    print("\n=== 获取港股回购数据 ===")

    conn = get_db_connection()
    cur = conn.cursor()

    updated = 0

    for code, info in HK_STOCKS.items():
        try:
            print(f"  获取 {code} {info['name']} 回购数据...", end=' ')

            # 从现金流量表获取回购支出
            cashflow_df = ak.stock_financial_hk_report_em(stock=code, symbol='现金流量表')

            if cashflow_df is None or len(cashflow_df) == 0:
                print("无数据")
                continue

            # 提取回购股份数据
            buyback_df = cashflow_df[cashflow_df['STD_ITEM_NAME'] == '回购股份'][['REPORT_DATE', 'AMOUNT']].copy()

            if len(buyback_df) == 0:
                print("无回购记录")
                continue

            # 直接记录所有回购
            years_updated = 0

            for _, row in buyback_df.iterrows():
                report_date = row['REPORT_DATE']
                amount = row['AMOUNT']

                if pd.isna(amount) or amount == 0:
                    continue

                # 提取年份
                if hasattr(report_date, 'year'):
                    year = report_date.year
                else:
                    year = int(str(report_date)[:4])

                buyback_amount = abs(to_python_type(amount))

                # 更新到 financial_statements 表
                update_sql = """
                    UPDATE financial_statements
                    SET buyback_amount = %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE stock_code = %s AND report_year = %s
                """
                cur.execute(update_sql, (buyback_amount, code, year))

                if cur.rowcount > 0:
                    years_updated += 1

            conn.commit()

            if years_updated > 0:
                updated += 1
                print(f"✓ 记录 {years_updated} 年回购数据")
            else:
                print("无回购记录可更新")

            time.sleep(0.5)  # 避免请求过快

        except Exception as e:
            print(f"✗ 失败: {e}")
            continue

    cur.close()
    conn.close()

    print(f"✅ 更新 {updated} 只港股的回购数据")


def calculate_cancellation_ratio(code):
    """计算股票的回购注销比例

    通过对比回购公告股数和股本实际减少量来估算注销比例

    Args:
        code: 股票代码（6位）

    Returns:
        float: 注销比例（0-1），None表示无法计算
    """
    market = 'SH' if code.startswith('6') else 'SZ'
    symbol = f'{code}.{market}'

    try:
        # 1. 获取回购公告的总回购股数
        df_repurchase = ak.stock_repurchase_em()
        completed = df_repurchase[
            (df_repurchase['股票代码'] == code) &
            (df_repurchase['实施进度'].isin(['完成实施', '实施中']))
        ]

        if len(completed) == 0:
            return None

        total_announced_shares = completed['已回购股份数量'].sum()
        if pd.isna(total_announced_shares) or total_announced_shares <= 0:
            return None

        # 2. 获取股本结构变动数据（优先东财，更新及时）
        cancellation_shares = 0

        try:
            df_em = ak.stock_zh_a_gbjg_em(symbol=symbol)
            if df_em is not None and len(df_em) > 0:
                buyback_records = df_em[df_em['变动原因'].str.contains('回购', na=False)]
                for idx in buyback_records.index:
                    if idx + 1 < len(df_em):
                        current = df_em.loc[idx, '总股本']
                        prev = df_em.iloc[idx + 1]['总股本']
                        change = prev - current  # 正值=股本减少=注销
                        if change > 0:
                            cancellation_shares += change
        except Exception:
            pass

        # 3. 如果东财没数据，尝试巨潮
        if cancellation_shares == 0:
            try:
                df_cninfo = ak.stock_share_change_cninfo(symbol=code)
                if df_cninfo is not None and len(df_cninfo) > 0:
                    df_cninfo = df_cninfo.sort_values('变动日期').reset_index(drop=True)

                    # 计算每条记录的变动
                    for i in range(1, len(df_cninfo)):
                        df_cninfo.loc[df_cninfo.index[i], '变动'] = (
                            df_cninfo.iloc[i]['总股本'] - df_cninfo.iloc[i-1]['总股本']
                        )

                    # 含回购记录的股本净减少
                    buyback_mask = df_cninfo['变动原因'].str.contains('回购', na=False)
                    buyback_change = df_cninfo.loc[buyback_mask, '变动'].sum() if '变动' in df_cninfo.columns else 0

                    if buyback_change < 0:
                        cancellation_shares = abs(buyback_change) * 1e4  # 巨潮单位是万股
            except Exception:
                pass

        # 4. 计算注销比例
        if cancellation_shares > 0:
            ratio = cancellation_shares / total_announced_shares
            return min(ratio, 1.0)  # 上限100%

        return 0.0

    except Exception as e:
        print(f"    计算 {code} 注销比例失败: {e}")
        return None


def import_a_stock_buyback_data():
    """导入A股回购数据（综合回购公告+股本变动，只统计注销型）

    算法:
    1. 从回购公告API获取准确的回购金额和股数
    2. 从股本结构API计算实际股本减少量
    3. 注销比例 = 股本减少 / 公告回购股数
    4. 注销型回购金额 = 公告金额 × 注销比例

    数据源:
    - stock_repurchase_em(): 回购公告（金额准确）
    - stock_zh_a_gbjg_em(): 股本结构变动（验证注销）
    """
    print("\n=== 获取A股回购数据（注销型）===")

    conn = get_db_connection()
    cur = conn.cursor()

    # 获取全市场回购公告数据
    print("  获取回购公告数据...", end=' ')
    try:
        df_repurchase = ak.stock_repurchase_em()
        print(f"共 {len(df_repurchase)} 条记录")
    except Exception as e:
        print(f"✗ 获取失败: {e}")
        cur.close()
        conn.close()
        return

    # 获取样本股票代码列表
    sample_codes = set(A_STOCKS.keys())

    # 筛选样本股票的回购记录
    df_sample = df_repurchase[df_repurchase['股票代码'].isin(sample_codes)].copy()
    print(f"  样本股票回购记录: {len(df_sample)} 条")

    if len(df_sample) == 0:
        print("✅ 无回购记录")
        cur.close()
        conn.close()
        return

    # 先清空现有回购数据，避免重复累加
    cur.execute("""
        UPDATE financial_statements
        SET buyback_amount = NULL
        WHERE stock_code IN %s
    """, (tuple(sample_codes),))
    conn.commit()

    # 计算每只股票的注销比例
    print("  计算各股票注销比例...")
    cancellation_ratios = {}
    for code in df_sample['股票代码'].unique():
        ratio = calculate_cancellation_ratio(code)
        if ratio is not None:
            cancellation_ratios[code] = ratio
            stock_name = A_STOCKS.get(code, {}).get('name', code)
            print(f"    {code} {stock_name}: 注销比例 {ratio*100:.1f}%")
        time.sleep(0.3)  # 避免请求过快

    updated_stocks = set()
    current_year = datetime.now().year

    # 处理每条回购记录
    for _, row in df_sample.iterrows():
        code = row['股票代码']
        status = row['实施进度']

        # 跳过停止/否决的记录
        if status in ['停止实施', '股东大会否决']:
            continue

        # 获取注销比例
        cancellation_ratio = cancellation_ratios.get(code)
        if cancellation_ratio is None or cancellation_ratio == 0:
            # 无法计算注销比例或注销比例为0，跳过
            continue

        # 确定回购金额
        announced_amount = None

        if status in ['完成实施', '实施中']:
            # 已完成或进行中：优先使用"已回购金额"，否则用"计划回购金额区间-下限"
            amount = row.get('已回购金额')
            if pd.notna(amount) and amount > 0:
                announced_amount = float(amount)
            else:
                # 很多记录没有"已回购金额"，使用计划金额作为替代
                amount = row.get('计划回购金额区间-下限')
                if pd.notna(amount) and amount > 0:
                    announced_amount = float(amount)
        elif status in ['股东大会通过', '董事会预案']:
            # 计划中：使用"计划回购金额区间-下限"（保守估算）
            amount = row.get('计划回购金额区间-下限')
            if pd.notna(amount) and amount > 0:
                announced_amount = float(amount)

        if announced_amount is None or announced_amount <= 0:
            continue

        # 计算注销型回购金额（确保转换为Python原生float类型）
        buyback_amount = float(announced_amount * cancellation_ratio)

        # 确定年份：按回购实际完成年份存储（TTM口径）
        # 业界标准：回购收益率 = 过去12个月回购金额 / 当前市值
        if status in ['完成实施', '实施中']:
            date_str = str(row.get('最新公告日期', ''))
            if date_str and len(date_str) >= 4:
                year = int(date_str[:4])  # 按实际公告年份存储
            else:
                year = current_year
        else:
            # 计划中/股东大会通过的回购，归属当前年度
            year = current_year

        # 更新或插入到 financial_statements 表
        # 先尝试更新
        update_sql = """
            UPDATE financial_statements
            SET buyback_amount = COALESCE(buyback_amount, 0) + %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE stock_code = %s AND report_year = %s
        """
        cur.execute(update_sql, (buyback_amount, code, year))

        # 如果没有对应年份的记录，插入一条只有回购数据的记录
        if cur.rowcount == 0:
            insert_sql = """
                INSERT INTO financial_statements (stock_code, report_year, report_type, buyback_amount)
                VALUES (%s, %s, 'annual', %s)
                ON CONFLICT (stock_code, report_year, report_type)
                DO UPDATE SET buyback_amount = COALESCE(financial_statements.buyback_amount, 0) + EXCLUDED.buyback_amount
            """
            cur.execute(insert_sql, (code, year, buyback_amount))

        updated_stocks.add(code)
        stock_name = A_STOCKS.get(code, {}).get('name', code)
        print(f"  {code} {stock_name}: {status}, {year}年, "
              f"公告{announced_amount/1e8:.2f}亿 × {cancellation_ratio*100:.0f}% = "
              f"注销{buyback_amount/1e8:.2f}亿元")

    conn.commit()
    cur.close()
    conn.close()

    print(f"✅ 更新 {len(updated_stocks)} 只A股的注销型回购数据")


def update_sync_status(sync_type, status, records=0, error=None):
    """更新同步状态"""
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        UPDATE sync_status SET
            last_sync_time = CURRENT_TIMESTAMP,
            last_sync_status = %s,
            records_synced = %s,
            error_message = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE sync_type = %s
    """, (status, records, error, sync_type))

    conn.commit()
    cur.close()
    conn.close()


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description='龟龟投资 - 数据导入脚本',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python data_import.py              # 增量更新（默认，只获取缺失/过期数据）
  python data_import.py --force      # 强制全量刷新所有数据
  python data_import.py --missing    # 只更新缺少数据的股票
  python data_import.py --stock 600519       # 只更新指定A股
  python data_import.py --stock 00001        # 只更新指定港股
  python data_import.py --stock 600519,00001 # 更新多只股票
        """
    )
    parser.add_argument('--force', '-f', action='store_true',
                        help='强制全量刷新所有数据（忽略增量更新逻辑）')
    parser.add_argument('--missing', '-m', action='store_true',
                        help='只更新缺少数据的股票（行情或财务数据为0的）')
    parser.add_argument('--stock', '-s', type=str,
                        help='只更新指定股票代码（多个用逗号分隔）')
    parser.add_argument('--no-realtime', action='store_true',
                        help='跳过实时行情更新')
    parser.add_argument('--no-fallback', action='store_true',
                        help='禁用后备数据源（财报API）')
    parser.add_argument('--validate', action='store_true',
                        help='启用数据交叉校验（对比akshare和财报API）')
    parser.add_argument('--validate-only', action='store_true',
                        help='仅执行数据校验，不导入数据')
    return parser.parse_args()


def main():
    """主函数"""
    args = parse_args()

    print("=" * 60)
    print("龟龟投资 - 数据导入脚本")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # 确定更新模式
    if args.force:
        mode = "强制全量刷新"
        incremental = False
    elif args.missing:
        mode = "只更新缺失数据"
        incremental = True
    else:
        mode = "增量更新"
        incremental = True

    print(f"更新模式: {mode}")

    # 后备数据源和校验配置
    enable_fallback = not args.no_fallback
    enable_validation = args.validate or args.validate_only

    if enable_fallback:
        # 检查财报API是否可用
        client = get_report_client()
        if client.is_available():
            print("后备数据源: ✅ 财报API可用")
        else:
            print("后备数据源: ⚠️ 财报API不可用，将仅使用akshare")
            enable_fallback = False
    else:
        print("后备数据源: 已禁用")

    if enable_validation:
        print("数据校验: ✅ 已启用")
    if args.validate_only:
        print("⚠️ 仅校验模式，不导入数据")

    # 确定要更新的股票
    if args.stock:
        # 只更新指定股票
        stock_codes = [s.strip() for s in args.stock.split(',')]
        a_stocks_to_update = {k: v for k, v in A_STOCKS.items() if k in stock_codes}
        hk_stocks_to_update = {k: v for k, v in HK_STOCKS.items() if k in stock_codes}
        print(f"指定股票: {', '.join(stock_codes)}")
    elif args.missing:
        # 只更新缺失数据的股票
        update_info = get_stocks_needing_update(force=False)
        a_stocks_to_update = {k: v for k, v in update_info['needs_quotes'].items() if k in A_STOCKS}
        hk_stocks_to_update = {k: v for k, v in update_info['needs_quotes'].items() if k in HK_STOCKS}
        print(f"缺失行情数据: A股 {len(a_stocks_to_update)} 只, 港股 {len(hk_stocks_to_update)} 只")
    else:
        # 增量或全量更新
        if args.force:
            a_stocks_to_update = A_STOCKS
            hk_stocks_to_update = HK_STOCKS
        else:
            # 增量模式：根据数据状态决定更新哪些
            update_info = get_stocks_needing_update(force=False)
            a_stocks_to_update = {k: v for k, v in update_info['needs_quotes'].items() if k in A_STOCKS}
            hk_stocks_to_update = {k: v for k, v in update_info['needs_quotes'].items() if k in HK_STOCKS}

    print(f"待更新: A股 {len(a_stocks_to_update)} 只, 港股 {len(hk_stocks_to_update)} 只")
    print(f"总计: {len(a_stocks_to_update) + len(hk_stocks_to_update)} 只")

    # 1. 导入股票基础信息（始终执行）
    import_stocks()
    update_sync_status('stock_list', 'success', len(A_STOCKS) + len(HK_STOCKS))

    quotes_count = 0
    financial_count = 0
    dividend_count = 0

    # ========== A股数据导入 ==========
    if a_stocks_to_update:
        print("\n" + "=" * 40)
        print(f"A股数据导入 ({len(a_stocks_to_update)} 只)")
        print("=" * 40)

        # 2. 导入A股行情数据
        print("\n=== 导入A股历史行情数据 ===")
        for code, info in a_stocks_to_update.items():
            count = import_daily_quotes(code, info['name'], incremental=incremental)
            quotes_count += count
            time.sleep(0.5)

        # 3. 导入A股财务数据（只对缺少财务数据的股票）
        if args.force or args.missing:
            print("\n=== 导入A股财务报表数据 ===")
            for code, info in a_stocks_to_update.items():
                if not args.validate_only:
                    count = import_financial_statements(
                        code, info['name'],
                        enable_fallback=enable_fallback,
                        enable_validation=enable_validation
                    )
                    financial_count += count
                    time.sleep(0.5)
                elif enable_validation:
                    # 仅校验模式：只执行校验
                    print(f"  校验 {code} {info['name']}...")
                    fallback_data = get_fallback_financial_data(code, 'CN', enable_fallback=True)
                    if fallback_data:
                        validate_financial_data({}, fallback_data, code, fallback_data.report_year, enable_validation=True)

        # 4. 导入A股分红数据
        if args.force or args.missing:
            print("\n=== 导入A股分红记录 ===")
            for code, info in a_stocks_to_update.items():
                count = import_dividend_records(code, info['name'])
                dividend_count += count
                time.sleep(0.5)

        # 5. 获取A股实时行情更新市值
        if not args.no_realtime:
            import_realtime_quotes()

        # 5.1 导入A股回购数据
        if args.force or args.missing:
            import_a_stock_buyback_data()
    else:
        print("\n✓ A股数据已是最新，无需更新")

    # ========== 港股数据导入 ==========
    if hk_stocks_to_update:
        print("\n" + "=" * 40)
        print(f"港股数据导入 ({len(hk_stocks_to_update)} 只)")
        print("=" * 40)

        # 6. 导入港股行情数据
        print("\n=== 导入港股历史行情数据 ===")
        for code, info in hk_stocks_to_update.items():
            count = import_hk_daily_quotes(code, info['name'], incremental=incremental)
            quotes_count += count
            time.sleep(0.5)

        # 7. 导入港股财务数据
        if args.force or args.missing:
            print("\n=== 导入港股财务数据 ===")
            for code, info in hk_stocks_to_update.items():
                if not args.validate_only:
                    count = import_hk_financial(
                        code, info['name'],
                        enable_fallback=enable_fallback,
                        enable_validation=enable_validation
                    )
                    financial_count += count
                elif enable_validation:
                    # 仅校验模式：只执行校验
                    print(f"  校验 {code} {info['name']}...")
                    fallback_data = get_fallback_financial_data(code, 'HK', enable_fallback=True)
                    if fallback_data:
                        validate_financial_data({}, fallback_data, code, fallback_data.report_year, enable_validation=True)
                time.sleep(0.5)

        # 8. 导入港股分红数据
        if args.force or args.missing:
            print("\n=== 导入港股分红记录 ===")
            for code, info in hk_stocks_to_update.items():
                count = import_hk_dividend(code, info['name'])
                dividend_count += count
                time.sleep(0.5)

        # 9. 获取港股实时行情更新市值
        if not args.no_realtime:
            import_hk_realtime_quotes()

        # 9.1 导入港股回购数据
        if args.force or args.missing:
            import_hk_buyback_data()
    else:
        print("\n✓ 港股数据已是最新，无需更新")

    # 更新同步状态
    update_sync_status('daily_quotes', 'success', quotes_count)
    update_sync_status('financial_statements', 'success', financial_count)
    update_sync_status('dividend_records', 'success', dividend_count)

    print("\n" + "=" * 60)
    print("数据导入完成!")
    print(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"行情数据: {quotes_count} 条")
    print(f"财务数据: {financial_count} 期")
    print(f"分红数据: {dividend_count} 次")
    print("=" * 60)


if __name__ == '__main__':
    main()
