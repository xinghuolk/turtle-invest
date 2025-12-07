#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
穿透回报率计算服务
计算核心指标并写入 calculated_indicators 表
"""

import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime
from decimal import Decimal
import sys

DB_CONFIG = {
    'host': 'localhost',
    'port': 5435,
    'database': 'stock_screening',
    'user': 'postgres',
    'password': 'dev_password_2025'
}


def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)


def calculate_penetrating_yield(stock_code):
    """
    计算单只股票的穿透回报率

    穿透回报率 = 所有者盈余 / 市值
    所有者盈余 = 净利润 + 折旧摊销 - 资本支出

    简化版本（MVP）：所有者盈余 ≈ 经营现金流 - 资本支出 = 自由现金流
    """
    conn = get_db_connection()
    cur = conn.cursor()

    # 获取最新市值
    cur.execute("""
        SELECT close_price, total_market_cap, trade_date
        FROM daily_quotes
        WHERE stock_code = %s
        ORDER BY trade_date DESC
        LIMIT 1
    """, (stock_code,))

    quote_row = cur.fetchone()
    if not quote_row:
        cur.close()
        conn.close()
        return None

    close_price, market_cap, trade_date = quote_row

    # 如果没有市值数据，通过股价估算（假设10亿股）
    if not market_cap and close_price:
        market_cap = float(close_price) * 1000000000  # 临时估算

    # 获取近3年财务数据
    cur.execute("""
        SELECT report_year, net_profit, operating_cash_flow, free_cash_flow, roe
        FROM financial_statements
        WHERE stock_code = %s AND report_type = 'annual'
        ORDER BY report_year DESC
        LIMIT 3
    """, (stock_code,))

    financial_rows = cur.fetchall()

    # 获取分红数据
    cur.execute("""
        SELECT dividend_year, cash_dividend
        FROM dividend_records
        WHERE stock_code = %s
        ORDER BY dividend_year DESC
    """, (stock_code,))

    dividend_rows = cur.fetchall()

    cur.close()
    conn.close()

    # 计算指标
    result = {
        'stock_code': stock_code,
        'calc_date': datetime.now().strftime('%Y-%m-%d'),
        'close_price': close_price,
        'total_market_cap': market_cap,
    }

    # === 穿透回报率计算 ===
    if financial_rows:
        # 计算3年平均净利润
        net_profits = [row[1] for row in financial_rows if row[1]]
        if net_profits:
            result['net_profit_avg_3y'] = sum(net_profits) / len(net_profits)

        # 计算所有者盈余（使用自由现金流近似）
        fcfs = [row[3] for row in financial_rows if row[3]]
        if fcfs:
            owner_earnings = sum(fcfs) / len(fcfs)
            result['owner_earnings'] = owner_earnings

            # 穿透回报率 = 所有者盈余 / 市值
            if market_cap and market_cap > 0:
                result['penetrating_yield'] = (owner_earnings / market_cap) * 100

        # ROE
        roes = [row[4] for row in financial_rows if row[4]]
        if roes:
            result['roe_avg_3y'] = sum(roes) / len(roes)

    # === 股息率计算 ===
    if dividend_rows and close_price:
        recent_dividends = [float(row[1]) for row in dividend_rows[:5] if row[1]]
        if recent_dividends:
            avg_dividend = sum(recent_dividends) / len(recent_dividends)
            result['dividend_yield'] = (avg_dividend / float(close_price)) * 100
            result['dividend_yield_avg_3y'] = result['dividend_yield']
            result['consecutive_dividend_years'] = len([r for r in dividend_rows if r[1] and float(r[1]) > 0])

    return result


def calculate_health_score(indicators):
    """
    计算财务健康5维度评分 (0-100)

    1. 盈利能力: ROE, 利润质量
    2. 偿债能力: 资产负债率, 流动比率
    3. 成长能力: 营收增长, 利润增长
    4. 运营能力: 资产周转率
    5. 现金流能力: 自由现金流收益率
    """
    scores = {
        'profitability': 50,  # 默认中等
        'solvency': 50,
        'growth': 50,
        'operation': 50,
        'cashflow': 50,
    }

    # 1. 盈利能力评分
    roe = indicators.get('roe_avg_3y')
    if roe:
        if roe >= 20:
            scores['profitability'] = 100
        elif roe >= 15:
            scores['profitability'] = 80
        elif roe >= 10:
            scores['profitability'] = 60
        elif roe >= 5:
            scores['profitability'] = 40
        else:
            scores['profitability'] = 20

    # 2. 偿债能力评分 (暂时使用默认值，需要资产负债率数据)
    # TODO: 添加资产负债率数据后完善

    # 3. 成长能力评分 (暂时使用默认值)
    # TODO: 需要多年数据计算增长率

    # 4. 运营能力评分 (暂时使用默认值)
    # TODO: 需要周转率数据

    # 5. 现金流能力评分
    py = indicators.get('penetrating_yield')
    if py:
        if py >= 10:
            scores['cashflow'] = 100
        elif py >= 7:
            scores['cashflow'] = 80
        elif py >= 5:
            scores['cashflow'] = 60
        elif py >= 3:
            scores['cashflow'] = 40
        else:
            scores['cashflow'] = 20

    # 计算综合得分
    total = sum(scores.values()) / len(scores)

    return {
        'health_score_profitability': scores['profitability'],
        'health_score_solvency': scores['solvency'],
        'health_score_growth': scores['growth'],
        'health_score_operation': scores['operation'],
        'health_score_cashflow': scores['cashflow'],
        'health_score_total': int(total),
    }


def generate_health_flags(indicators):
    """
    生成健康标志数组
    """
    flags = []

    roe = indicators.get('roe_avg_3y')
    if roe and roe >= 15:
        flags.append('high_roe')

    consecutive_years = indicators.get('consecutive_dividend_years', 0)
    if consecutive_years >= 5:
        flags.append('stable_dividend')

    py = indicators.get('penetrating_yield')
    if py and py >= 5:
        flags.append('high_penetrating_yield')

    dividend_yield = indicators.get('dividend_yield')
    if dividend_yield and dividend_yield >= 3:
        flags.append('high_dividend_yield')

    return flags


def save_indicators(indicators, health_scores, health_flags):
    """
    保存计算结果到数据库
    """
    conn = get_db_connection()
    cur = conn.cursor()

    # 合并所有数据
    data = {**indicators, **health_scores, 'health_flags': health_flags}

    insert_sql = """
        INSERT INTO calculated_indicators (
            stock_code, calc_date,
            penetrating_yield, owner_earnings,
            net_profit_avg_3y,
            dividend_yield, dividend_yield_avg_3y, consecutive_dividend_years,
            roe_avg_3y,
            health_score_profitability, health_score_solvency, health_score_growth,
            health_score_operation, health_score_cashflow, health_score_total,
            health_flags
        ) VALUES (
            %(stock_code)s, %(calc_date)s,
            %(penetrating_yield)s, %(owner_earnings)s,
            %(net_profit_avg_3y)s,
            %(dividend_yield)s, %(dividend_yield_avg_3y)s, %(consecutive_dividend_years)s,
            %(roe_avg_3y)s,
            %(health_score_profitability)s, %(health_score_solvency)s, %(health_score_growth)s,
            %(health_score_operation)s, %(health_score_cashflow)s, %(health_score_total)s,
            %(health_flags)s
        )
        ON CONFLICT (stock_code, calc_date) DO UPDATE SET
            penetrating_yield = EXCLUDED.penetrating_yield,
            owner_earnings = EXCLUDED.owner_earnings,
            dividend_yield = EXCLUDED.dividend_yield,
            health_score_total = EXCLUDED.health_score_total,
            health_flags = EXCLUDED.health_flags,
            updated_at = CURRENT_TIMESTAMP
    """

    # 填充缺失值为None
    for key in ['penetrating_yield', 'owner_earnings', 'net_profit_avg_3y',
                'dividend_yield', 'dividend_yield_avg_3y', 'consecutive_dividend_years',
                'roe_avg_3y']:
        if key not in data:
            data[key] = None

    cur.execute(insert_sql, data)
    conn.commit()
    cur.close()
    conn.close()


def calculate_all_stocks():
    """
    计算所有股票的指标
    """
    print("=" * 60)
    print("穿透回报率计算服务")
    print("=" * 60)
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    conn = get_db_connection()
    cur = conn.cursor()

    # 获取所有活跃股票
    cur.execute("SELECT stock_code, stock_name FROM stocks WHERE status = 'active'")
    stocks = cur.fetchall()
    cur.close()
    conn.close()

    print(f"待计算股票: {len(stocks)} 只\n")

    success_count = 0
    for code, name in stocks:
        print(f"  计算 {code} {name}...", end=' ')

        try:
            # 计算穿透回报率
            indicators = calculate_penetrating_yield(code)

            if not indicators:
                print("❌ 数据不足")
                continue

            # 计算健康评分
            health_scores = calculate_health_score(indicators)

            # 生成健康标志
            health_flags = generate_health_flags(indicators)

            # 保存结果
            save_indicators(indicators, health_scores, health_flags)

            py = indicators.get('penetrating_yield', 'N/A')
            dy = indicators.get('dividend_yield', 'N/A')
            hs = health_scores.get('health_score_total', 'N/A')

            py_str = f"{py:.2f}%" if isinstance(py, (int, float)) else py
            dy_str = f"{dy:.2f}%" if isinstance(dy, (int, float)) else dy

            print(f"✅ 穿透率:{py_str} 股息率:{dy_str} 健康分:{hs}")
            success_count += 1

        except Exception as e:
            print(f"❌ 错误: {e}")

    print("\n" + "=" * 60)
    print(f"计算完成! 成功: {success_count}/{len(stocks)}")
    print(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)


def refresh_materialized_view():
    """
    刷新物化视图
    """
    print("\n刷新物化视图...")
    conn = get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("REFRESH MATERIALIZED VIEW latest_indicators_view")
        conn.commit()
        print("✅ 物化视图刷新成功")
    except Exception as e:
        print(f"❌ 物化视图刷新失败: {e}")

    cur.close()
    conn.close()


if __name__ == '__main__':
    calculate_all_stocks()
    refresh_materialized_view()
