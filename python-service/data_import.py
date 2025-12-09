#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入脚本 - 获取样本股票数据并导入数据库
支持A股和港股
"""

import akshare as ak
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
import time
from datetime import datetime, timedelta
import sys
import re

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
}

# 港股样本股票 (8只)
HK_STOCKS = {
    '00001': {'name': '长和', 'industry_l1': '综合企业', 'industry_l2': '多元化控股'},
    '01113': {'name': '长实集团', 'industry_l1': '房地产', 'industry_l2': '房地产开发'},
    '02319': {'name': '蒙牛乳业', 'industry_l1': '食品饮料', 'industry_l2': '乳制品'},
    '02648': {'name': '安井食品', 'industry_l1': '食品饮料', 'industry_l2': '速冻食品'},
    '01810': {'name': '小米集团', 'industry_l1': '科技', 'industry_l2': '消费电子'},
    '06862': {'name': '海底捞', 'industry_l1': '餐饮', 'industry_l2': '火锅连锁'},
    '01448': {'name': '福寿园', 'industry_l1': '殡葬服务', 'industry_l2': '墓园运营'},
    '00696': {'name': '中国民航信息网络', 'industry_l1': '信息技术', 'industry_l2': '航空信息服务'},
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


def import_daily_quotes(code, name, years=3):
    """导入历史行情数据"""
    print(f"  获取 {code} {name} 行情数据...", end=' ')

    try:
        end_date = datetime.now().strftime("%Y%m%d")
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


def import_financial_statements(code, name):
    """导入财务报表数据"""
    print(f"  获取 {code} {name} 财务数据...", end=' ')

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

        # 只取年报数据（12-31结尾）
        financial_data = []
        for i in range(min(len(income_df), 10)):  # 最近10期
            try:
                report_date = income_df.iloc[i]['报告日']
                # 格式是 20241231 或 2024-12-31
                report_date_str = str(report_date).replace('-', '')
                if not report_date_str.endswith('1231'):
                    continue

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
                    'annual',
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
                    to_decimal(interest_expense)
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
                    bonds_payable, current_portion_of_long_term_debt, interest_expense
                ) VALUES %s
                ON CONFLICT (stock_code, report_year, report_type) DO UPDATE SET
                    revenue = EXCLUDED.revenue,
                    net_profit = EXCLUDED.net_profit,
                    total_assets = EXCLUDED.total_assets,
                    cash_and_equivalents = EXCLUDED.cash_and_equivalents,
                    short_term_debt = EXCLUDED.short_term_debt,
                    long_term_debt = EXCLUDED.long_term_debt,
                    bonds_payable = EXCLUDED.bonds_payable,
                    current_portion_of_long_term_debt = EXCLUDED.current_portion_of_long_term_debt,
                    interest_expense = EXCLUDED.interest_expense,
                    updated_at = CURRENT_TIMESTAMP
            """
            execute_values(cur, insert_sql, financial_data)
            conn.commit()

        cur.close()
        conn.close()

        print(f"✅ {len(financial_data)} 期")
        return len(financial_data)

    except Exception as e:
        print(f"❌ 错误: {e}")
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
                report_date = row.get('报告日期', '')
                dividend_year = int(str(report_date)[:4]) if report_date else None

                # 每股派息（每10股转换为每股）
                cash_dividend = row.get('每股派息', 0)
                if cash_dividend and not pd.isna(cash_dividend):
                    cash_dividend = float(cash_dividend) / 10
                else:
                    cash_dividend = None

                ex_date = row.get('除权除息日', None)
                if pd.isna(ex_date):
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

def import_hk_daily_quotes(code, name, years=3):
    """导入港股历史行情数据"""
    print(f"  获取 {code} {name} 行情数据...", end=' ')

    try:
        df = ak.stock_hk_daily(symbol=code, adjust="qfq")

        if df is None or len(df) == 0:
            print("❌ 无数据")
            return 0

        # 只取最近N年的数据，处理日期格式
        cutoff_date = datetime.now() - timedelta(days=365*years)
        df['date'] = pd.to_datetime(df['date'])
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


def import_hk_financial(code, name):
    """导入港股财务数据（使用完整财务报表接口）"""
    print(f"  获取 {code} {name} 财务数据...", end=' ')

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

        # 获取所有可用的报告期（年报）
        report_dates = balance_df[balance_df['REPORT_DATE'].str.contains('12-31', na=False)]['REPORT_DATE'].unique()
        report_dates = sorted(report_dates, reverse=True)[:5]  # 最近5年

        count = 0
        for report_date in report_dates:
            try:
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
                    code, report_year, 'annual',
                    revenue, net_profit, total_assets, total_liabilities, total_equity,
                    operating_cash_flow, investing_cash_flow, financing_cash_flow,
                    free_cash_flow, roe, asset_liability_ratio,
                    cash_and_equivalents, short_term_debt, long_term_debt,
                    interest_expense
                ))
                count += 1
            except Exception as e:
                print(f"\n    {report_date} 处理失败: {e}")
                continue

        conn.commit()
        cur.close()
        conn.close()

        print(f"✅ {count} 期")
        return count

    except Exception as e:
        print(f"❌ 错误: {e}")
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
                    match = re.search(r'每股派[港币人民币]*(\d+\.?\d*)', str(scheme))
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
    """导入港股注销型回购数据

    验证方法：
    1. 从现金流量表获取"回购股份"支出
    2. 从资产负债表获取"股本"数据
    3. 验证股本是否减少（注销型回购会导致股本减少）
    4. 只记录确认为注销型的回购（股本减少）
    """
    print("\n=== 获取港股注销型回购数据 ===")

    conn = get_db_connection()
    cur = conn.cursor()

    updated = 0

    for code, info in HK_STOCKS.items():
        try:
            print(f"  获取 {code} {info['name']} 回购数据...", end=' ')

            # 1. 从现金流量表获取回购支出
            cashflow_df = ak.stock_financial_hk_report_em(stock=code, symbol='现金流量表')

            if cashflow_df is None or len(cashflow_df) == 0:
                print("无数据")
                continue

            # 提取回购股份数据
            buyback_df = cashflow_df[cashflow_df['STD_ITEM_NAME'] == '回购股份'][['REPORT_DATE', 'AMOUNT']].copy()

            if len(buyback_df) == 0:
                print("无回购记录")
                continue

            # 2. 从资产负债表获取股本数据
            balance_df = ak.stock_financial_hk_report_em(stock=code, symbol='资产负债表')
            share_capital_df = balance_df[balance_df['STD_ITEM_NAME'] == '股本'][['REPORT_DATE', 'AMOUNT']].copy()

            if len(share_capital_df) == 0:
                print("无股本数据，无法验证")
                continue

            # 按日期排序
            share_capital_df = share_capital_df.sort_values('REPORT_DATE')

            # 3. 验证每笔回购是否为注销型
            years_updated = 0
            cancellation_count = 0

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

                # 验证股本是否减少（注销型回购）
                # 获取当年年末和前一年年末的股本（按日期降序取最新）
                current_year_capital = share_capital_df[
                    share_capital_df['REPORT_DATE'].astype(str).str.startswith(str(year))
                ].sort_values('REPORT_DATE', ascending=False)

                prev_year_capital = share_capital_df[
                    share_capital_df['REPORT_DATE'].astype(str).str.startswith(str(year - 1))
                ].sort_values('REPORT_DATE', ascending=False)

                if len(current_year_capital) > 0 and len(prev_year_capital) > 0:
                    current_capital = to_python_type(current_year_capital.iloc[0]['AMOUNT'])
                    prev_capital = to_python_type(prev_year_capital.iloc[0]['AMOUNT'])

                    # 检查股本是否减少（带容差和最小减少量验证）
                    TOLERANCE = 0.001  # 0.1%容差
                    MIN_DECREASE_RATIO = 0.001  # 至少减少0.1%才认为是注销型回购

                    if current_capital and prev_capital and prev_capital > 0:
                        decrease_ratio = (prev_capital - current_capital) / prev_capital

                        # 股本减少且超过最小阈值
                        if decrease_ratio > MIN_DECREASE_RATIO and decrease_ratio > TOLERANCE:
                            # 确认为注销型回购
                            cancellation_count += 1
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
                        # else: 股本减少不足，可能是库存股回购或误差，不记录

            conn.commit()

            if years_updated > 0:
                updated += 1
                print(f"✓ 确认 {cancellation_count} 次注销型回购，更新 {years_updated} 年数据")
            else:
                print("无注销型回购")

            time.sleep(0.5)  # 避免请求过快

        except Exception as e:
            print(f"✗ 失败: {e}")
            continue

    cur.close()
    conn.close()

    print(f"✅ 更新 {updated} 只港股的注销型回购数据")


def import_a_stock_buyback_data():
    """导入A股回购数据（从股本结构变动获取历史回购记录）

    数据来源: stock_zh_a_gbjg_em (股本结构)
    计算方法: 回购股数 = 上期总股本 - 本期总股本
              回购金额 = 回购股数 × 当日股价
    """
    print("\n=== 获取A股回购数据 ===")

    conn = get_db_connection()
    cur = conn.cursor()

    updated = 0

    for code, info in A_STOCKS.items():
        try:
            # 构造股票代码格式
            market = 'SH' if code.startswith('6') else 'SZ'
            symbol = f"{code}.{market}"

            print(f"  获取 {code} {info['name']} 股本结构...", end=' ')

            # 获取股本结构数据
            df = ak.stock_zh_a_gbjg_em(symbol=symbol)

            if df is None or len(df) == 0:
                print("无数据")
                continue

            # 筛选回购记录
            buyback_records = df[df['变动原因'].str.contains('回购', na=False)]

            if len(buyback_records) == 0:
                print("无回购记录")
                continue

            years_updated = 0
            for idx in buyback_records.index:
                row = df.loc[idx]
                date_str = str(row['变更日期'])
                current_shares = row['总股本']

                # 找到上一条记录计算回购股数
                prev_idx = idx + 1
                if prev_idx >= len(df):
                    continue

                prev_shares = to_python_type(df.iloc[prev_idx]['总股本'])
                current_shares = to_python_type(current_shares)
                buyback_shares = prev_shares - current_shares

                if buyback_shares is None or buyback_shares <= 0:
                    continue

                # 提取年份
                year = int(date_str[:4])

                # 从数据库获取当日或最近的股价
                cur.execute("""
                    SELECT close_price FROM daily_quotes
                    WHERE stock_code = %s AND trade_date <= %s
                    ORDER BY trade_date DESC LIMIT 1
                """, (code, date_str))

                price_row = cur.fetchone()
                if price_row and price_row[0]:
                    price = float(price_row[0])
                    buyback_amount = buyback_shares * price
                else:
                    # 如果没有股价数据，使用估算（假设每股30元）
                    buyback_amount = buyback_shares * 30

                # 更新到 financial_statements 表
                update_sql = """
                    UPDATE financial_statements
                    SET buyback_amount = COALESCE(buyback_amount, 0) + %s,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE stock_code = %s AND report_year = %s
                """
                cur.execute(update_sql, (buyback_amount, code, year))

                if cur.rowcount > 0:
                    years_updated += 1

            conn.commit()

            if years_updated > 0:
                updated += 1
                print(f"✓ 更新 {years_updated} 年回购数据")
            else:
                print("无匹配财务年份")

            time.sleep(0.5)  # 避免请求过快

        except Exception as e:
            print(f"✗ 失败: {e}")
            continue

    cur.close()
    conn.close()

    print(f"✅ 更新 {updated} 只A股的回购数据")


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


def main():
    """主函数"""
    print("=" * 60)
    print("龟龟投资 - 数据导入脚本")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"A股样本: {len(A_STOCKS)} 只")
    print(f"港股样本: {len(HK_STOCKS)} 只")
    print(f"总计: {len(A_STOCKS) + len(HK_STOCKS)} 只")

    # 1. 导入股票基础信息
    import_stocks()
    update_sync_status('stock_list', 'success', len(A_STOCKS) + len(HK_STOCKS))

    # ========== A股数据导入 ==========
    print("\n" + "=" * 40)
    print("A股数据导入")
    print("=" * 40)

    # 2. 导入A股行情数据
    print("\n=== 导入A股历史行情数据 ===")
    quotes_count = 0
    for code, info in A_STOCKS.items():
        count = import_daily_quotes(code, info['name'])
        quotes_count += count
        time.sleep(0.5)

    # 3. 导入A股财务数据
    print("\n=== 导入A股财务报表数据 ===")
    financial_count = 0
    for code, info in A_STOCKS.items():
        count = import_financial_statements(code, info['name'])
        financial_count += count
        time.sleep(0.5)

    # 4. 导入A股分红数据
    print("\n=== 导入A股分红记录 ===")
    dividend_count = 0
    for code, info in A_STOCKS.items():
        count = import_dividend_records(code, info['name'])
        dividend_count += count
        time.sleep(0.5)

    # 5. 获取A股实时行情更新市值
    import_realtime_quotes()

    # ========== 港股数据导入 ==========
    print("\n" + "=" * 40)
    print("港股数据导入")
    print("=" * 40)

    # 6. 导入港股行情数据
    print("\n=== 导入港股历史行情数据 ===")
    for code, info in HK_STOCKS.items():
        count = import_hk_daily_quotes(code, info['name'])
        quotes_count += count
        time.sleep(0.5)

    # 7. 导入港股财务数据
    print("\n=== 导入港股财务数据 ===")
    for code, info in HK_STOCKS.items():
        count = import_hk_financial(code, info['name'])
        financial_count += count
        time.sleep(0.5)

    # 8. 导入港股分红数据
    print("\n=== 导入港股分红记录 ===")
    for code, info in HK_STOCKS.items():
        count = import_hk_dividend(code, info['name'])
        dividend_count += count
        time.sleep(0.5)

    # 9. 获取港股实时行情更新市值
    import_hk_realtime_quotes()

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
