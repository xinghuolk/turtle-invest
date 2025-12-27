#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
穿透回报率计算服务
基于《核心算法与开发计划分析.md》实现完整算法：
- 保守净利润计算器 (ConservativeNetProfitCalculator)
- 有效支付率计算器 (EffectivePayoutRatioCalculator)
- 现金健康度计算器 (CashHealthCalculator)
- 健康评分5维度评分
"""

import os
import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime
from decimal import Decimal
from statistics import median
import logging
import akshare as ak
from utils import parse_percentage, validate_payout_ratio
from ttm_calculator import TTMCalculator, get_ttm_calculator

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 数据库配置 - 从环境变量读取
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'port': int(os.environ.get('DB_PORT', 5435)),
    'database': os.environ.get('DB_NAME', 'stock_screening'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', 'dev_password_2025')
}

# 行业保守系数配置 (可从配置表读取)
INDUSTRY_CONSERVATIVE_FACTOR = {
    '公用事业': 0.8,
    '银行': 0.8,
    '消费': 0.8,
    '医药': 0.8,
    '周期': 0.65,  # 强周期行业更保守
    '钢铁': 0.6,
    '煤炭': 0.6,
    '有色': 0.6,
    'default': 0.8
}

# 行业健康度阈值配置
INDUSTRY_HEALTH_THRESHOLDS = {
    '公用事业': {'cov_div_min': 1.0, 'buffer_months_min': 12},
    '银行': {'cov_div_min': 1.0, 'buffer_months_min': 12},
    '消费': {'cov_div_min': 1.2, 'buffer_months_min': 18},
    '医药': {'cov_div_min': 1.2, 'buffer_months_min': 18},
    '周期': {'cov_div_min': 1.5, 'buffer_months_min': 24},
    'default': {'cov_div_min': 1.0, 'buffer_months_min': 12}
}


def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)


def get_conservative_factor(industry):
    """获取行业保守系数"""
    return INDUSTRY_CONSERVATIVE_FACTOR.get(industry, INDUSTRY_CONSERVATIVE_FACTOR['default'])


def get_health_thresholds(industry):
    """获取行业健康度阈值"""
    return INDUSTRY_HEALTH_THRESHOLDS.get(industry, INDUSTRY_HEALTH_THRESHOLDS['default'])


# ============================================================
# 1. 保守净利润计算器 (ConservativeNetProfitCalculator)
# ============================================================
def calculate_conservative_net_profit(net_profits, industry='default'):
    """
    计算保守净利润 N_cons

    算法:
    - 单期口径: N_1 = N_last × conservative_factor (剔除一次性损益)
    - 多期口径: N_2 = Median(近5年净利) × conservative_factor
    - 取低: N_cons = min(N_1, N_2)

    Args:
        net_profits: list of float, 按时间倒序排列的净利润列表 [最新, 次新, ...]
        industry: str, 行业分类

    Returns:
        dict: {
            'n_cons': float,  # 保守净利润
            'n_1': float,     # 单期口径
            'n_2': float,     # 多期口径
            'method': str,    # 使用的口径 (单期/多期)
            'factor': float   # 使用的保守系数
        }
    """
    if not net_profits or len(net_profits) == 0:
        return None

    factor = get_conservative_factor(industry)

    # 过滤None值
    valid_profits = [p for p in net_profits if p is not None]
    if not valid_profits:
        return None

    # 单期口径: 最新一期净利润 × 保守系数
    n_last = valid_profits[0]
    n_1 = float(n_last) * factor if n_last else None

    # 多期口径: 近5年中位数 × 保守系数
    n_2 = None
    if len(valid_profits) >= 3:  # 至少3年数据才计算多期口径
        profits_for_median = valid_profits[:5]  # 取最近5年
        median_profit = median(profits_for_median)
        n_2 = float(median_profit) * factor

    # 取低
    if n_1 is not None and n_2 is not None:
        n_cons = min(n_1, n_2)
        method = '单期口径' if n_cons == n_1 else '多期口径'
    elif n_1 is not None:
        n_cons = n_1
        method = '单期口径'
    elif n_2 is not None:
        n_cons = n_2
        method = '多期口径'
    else:
        return None

    return {
        'n_cons': n_cons,
        'n_1': n_1,
        'n_2': n_2,
        'method': method,
        'factor': factor
    }


# ============================================================
# 2. 有效支付率计算器 (EffectivePayoutRatioCalculator)
# ============================================================
def fetch_official_payout_ratio_from_tonghuashun(stock_code):
    """
    从同花顺获取官方股利支付率（仅A股）

    Args:
        stock_code: str, 股票代码（如: 600519）

    Returns:
        float or None: 最近3年平均支付率（0-1之间），失败返回None
    """
    import time

    # 重试机制
    max_retries = 3
    retry_delay = 1.0

    for attempt in range(max_retries):
        try:
            # 速率限制：每次调用间隔300ms
            time.sleep(0.3)

            # 获取同花顺分红情况
            df = ak.stock_fhps_detail_ths(symbol=stock_code)

            # 筛选年报数据（不包括中报）
            annual = df[df['报告期'].str.contains('年报', na=False)].copy()

            # 过滤掉无效数据（'--'表示无数据）
            valid_annual = annual[annual['股利支付率'] != '--'].copy()

            if len(valid_annual) == 0:
                return None

            # 提取最近3年的支付率
            recent_3y = valid_annual.tail(3).copy()

            recent_3y['支付率_数值'] = recent_3y['股利支付率'].apply(parse_percentage)

            # 过滤None值
            valid_ratios = recent_3y['支付率_数值'].dropna()

            if len(valid_ratios) == 0:
                return None

            # 计算3年平均值
            avg_3y = float(valid_ratios.mean())

            # 数据合理性验证
            if avg_3y < 0 or avg_3y > 2.0:
                logger.warning(f"{stock_code}从同花顺获取的支付率异常: {avg_3y:.2%}")
                return None

            logger.info(f"从同花顺获取到{stock_code}的支付率: {avg_3y:.4f} (最近{len(valid_ratios)}年平均)")
            return avg_3y

        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(f"同花顺API调用失败 (尝试 {attempt+1}/{max_retries}): {e}")
                time.sleep(retry_delay * (2 ** attempt))  # 指数退避
                continue
            else:
                logger.debug(f"无法从同花顺获取{stock_code}的支付率: {e}")
                return None

    return None


def calculate_effective_payout_ratio(dividend_records, n_cons, fcf, policy_ratio=None):
    """
    计算有效支付率 r_eff

    算法:
    - 优先级: 公告下限 > 历史中位×0.8 > 已有数据平均×0.8 > 0%
    - 资金约束: r_eff = min(r_policy, FCF/N_cons)

    Args:
        dividend_records: list of dict, 分红记录 [{cash_dividend, payout_ratio}, ...]
        n_cons: float, 保守净利润
        fcf: float, 自由现金流
        policy_ratio: float, 公告的分红政策下限(如有)

    Returns:
        dict: {
            'r_eff': float,      # 有效支付率
            'r_policy': float,   # 政策支付率
            'r_fcf_limit': float,# FCF约束的上限
            'source': str        # 来源 (公告/历史外推/同业参考)
        }
    """
    if not n_cons or n_cons <= 0:
        return None

    # 1. 确定政策支付率 r_policy
    r_policy = None
    source = None

    # 优先级1: 公告下限
    if policy_ratio is not None and policy_ratio > 0:
        r_policy = policy_ratio
        source = '公告'
    else:
        # 优先级2: 历史中位数 × 0.8
        if dividend_records and len(dividend_records) >= 2:
            payout_ratios = [r.get('payout_ratio') for r in dividend_records
                           if r.get('payout_ratio') and r.get('payout_ratio') > 0]
            if payout_ratios:
                historical_median = median(payout_ratios)
                r_policy = historical_median * 0.8
                source = '历史外推'

        # 优先级3: 如果没有分红历史，返回0（不使用假设值）
        if r_policy is None:
            # 检查是否有任何有效的分红记录（即使只有1年）
            valid_payouts = []
            if dividend_records:
                for r in dividend_records:
                    payout = r.get('payout_ratio')
                    if payout and payout > 0:
                        valid_payouts.append(payout)

            if valid_payouts:
                # 有分红但数据不足2年，使用已有数据平均值×0.8
                avg_payout = sum(valid_payouts) / len(valid_payouts)
                r_policy = avg_payout * 0.8
                source = f'历史平均({len(valid_payouts)}年)'
            else:
                # 完全没有有效支付率数据，返回0
                r_policy = 0.0
                source = '无分红历史'

    # 2. 计算FCF约束的上限
    r_fcf_limit = None
    if fcf and fcf > 0 and n_cons > 0:
        r_fcf_limit = fcf / n_cons

    # 3. 资金约束: r_eff = min(r_policy, FCF/N_cons)
    if r_fcf_limit is not None:
        r_eff = min(r_policy, r_fcf_limit)
    else:
        r_eff = r_policy

    # 上限为100%
    r_eff = min(r_eff, 1.0)

    return {
        'r_eff': r_eff,
        'r_policy': r_policy,
        'r_fcf_limit': r_fcf_limit,
        'source': source
    }


# ============================================================
# 3. 现金健康度计算器 (CashHealthCalculator)
# ============================================================
def calculate_cash_health(cfo, capex, interest_expense, cash_and_equivalents,
                         interest_bearing_debt, expected_dividend, industry='default'):
    """
    计算现金健康度

    算法 (来自原始龟龟投资法):
    - RCF = CFO - CapEx - 财务费用
    - 现金储备 = 总现金 - 有息负债
    - 覆盖率: Cov_div = RCF / 预期分红现金
    - 缓冲: Buffer_months = 现金储备 / (分红现金/12)
    - 健康度: 稳健/健康/警示/不健康

    Args:
        cfo: float, 经营活动现金流
        capex: float, 资本支出 (正数)
        interest_expense: float, 财务费用 (正数为支出，负数为收入)
        cash_and_equivalents: float, 货币资金
        interest_bearing_debt: float, 有息负债 (短期借款+长期借款+应付债券+一年内到期长债)
        expected_dividend: float, 预期分红金额
        industry: str, 行业分类

    Returns:
        dict: {
            'rcf': float,           # 剩余现金流 (真实可支配现金流)
            'cash_reserve': float,  # 现金储备 (总现金 - 有息负债)
            'cov_div': float,       # 覆盖率
            'buffer_months': float, # 缓冲月数
            'health_flag': str      # 健康度标志
        }
    """
    thresholds = get_health_thresholds(industry)
    cov_div_min = thresholds['cov_div_min']
    buffer_months_min = thresholds['buffer_months_min']

    # 计算 RCF (真实可支配现金流) = CFO - CapEx - 财务费用
    rcf = None
    if cfo is not None:
        rcf = float(cfo)
        if capex:
            rcf -= abs(float(capex))
        # 财务费用：正数为支出，负数为利息收入
        if interest_expense:
            rcf -= float(interest_expense)  # 不取绝对值，因为负数表示利息收入

    # 计算现金储备 = 总现金 - 有息负债
    cash_reserve = None
    if cash_and_equivalents is not None:
        cash_reserve = float(cash_and_equivalents)
        if interest_bearing_debt:
            cash_reserve -= float(interest_bearing_debt)

    # 计算覆盖率 Cov_div = RCF / 预期分红
    cov_div = None
    if rcf is not None and expected_dividend and expected_dividend > 0:
        cov_div = rcf / expected_dividend

    # 计算缓冲月数 Buffer_months = 现金储备 / (月分红)
    buffer_months = None
    if cash_reserve is not None and expected_dividend and expected_dividend > 0:
        monthly_dividend = expected_dividend / 12
        buffer_months = cash_reserve / monthly_dividend if monthly_dividend > 0 else None

    # 判断健康度
    health_flag = '不健康'
    if cov_div is not None and buffer_months is not None:
        if cov_div >= cov_div_min * 1.2 and buffer_months >= buffer_months_min * 1.5:
            health_flag = '稳健'
        elif cov_div >= cov_div_min and buffer_months >= buffer_months_min:
            health_flag = '健康'
        elif cov_div >= cov_div_min * 0.8 or buffer_months >= buffer_months_min * 0.8:
            health_flag = '警示'
    elif cov_div is not None:
        # 只有覆盖率数据
        if cov_div >= cov_div_min * 1.2:
            health_flag = '稳健'
        elif cov_div >= cov_div_min:
            health_flag = '健康'
        elif cov_div >= cov_div_min * 0.8:
            health_flag = '警示'
    elif cash_reserve is not None:
        # 只有现金储备数据
        if cash_reserve > 0:
            health_flag = '警示'  # 有现金但无覆盖率数据

    return {
        'rcf': rcf,
        'cash_reserve': cash_reserve,
        'cov_div': cov_div,
        'buffer_months': buffer_months,
        'health_flag': health_flag
    }


# ============================================================
# 4. 健康评分5维度计算
# ============================================================
def calculate_health_score(indicators, financials):
    """
    计算财务健康5维度评分 (0-100)

    1. 盈利能力: ROE, 利润质量
    2. 偿债能力: 资产负债率, 流动比率
    3. 成长能力: 营收增长, 利润增长
    4. 运营能力: 资产周转率
    5. 现金流能力: 自由现金流收益率
    """
    scores = {
        'profitability': 50,
        'solvency': 50,
        'growth': 50,
        'operation': 50,
        'cashflow': 50,
    }

    # ===== 1. 盈利能力评分 =====
    roe = indicators.get('roe_avg_3y')
    profit_quality = indicators.get('profit_quality')  # CFO/净利润

    roe_score = 50
    if roe:
        if roe >= 20:
            roe_score = 100
        elif roe >= 15:
            roe_score = 80
        elif roe >= 10:
            roe_score = 60
        elif roe >= 5:
            roe_score = 40
        else:
            roe_score = 20

    quality_score = 50
    if profit_quality:
        if profit_quality >= 1.0:
            quality_score = 100
        elif profit_quality >= 0.8:
            quality_score = 80
        elif profit_quality >= 0.6:
            quality_score = 60
        elif profit_quality >= 0.4:
            quality_score = 40
        else:
            quality_score = 20

    scores['profitability'] = int(roe_score * 0.6 + quality_score * 0.4)

    # ===== 2. 偿债能力评分 =====
    debt_ratio = None
    current_ratio = None

    if financials and len(financials) > 0:
        latest = financials[0]
        debt_ratio = latest.get('asset_liability_ratio')
        current_ratio = latest.get('current_ratio')

    debt_score = 50
    if debt_ratio is not None:
        debt_ratio_pct = float(debt_ratio) * 100 if debt_ratio < 1 else float(debt_ratio)
        if debt_ratio_pct <= 30:
            debt_score = 100
        elif debt_ratio_pct <= 40:
            debt_score = 80
        elif debt_ratio_pct <= 50:
            debt_score = 60
        elif debt_ratio_pct <= 60:
            debt_score = 40
        else:
            debt_score = 20

    liquidity_score = 50
    if current_ratio is not None:
        cr = float(current_ratio)
        if cr >= 2.0:
            liquidity_score = 100
        elif cr >= 1.5:
            liquidity_score = 80
        elif cr >= 1.0:
            liquidity_score = 60
        elif cr >= 0.8:
            liquidity_score = 40
        else:
            liquidity_score = 20

    scores['solvency'] = int(debt_score * 0.6 + liquidity_score * 0.4)

    # ===== 3. 成长能力评分 =====
    revenue_growth = indicators.get('revenue_growth_3y')
    profit_growth = indicators.get('profit_growth_3y')

    # 如果没有预计算的增长率，从财务数据计算
    if revenue_growth is None and financials and len(financials) >= 3:
        revenues = [float(f.get('revenue')) for f in financials[:3] if f.get('revenue')]
        if len(revenues) >= 2 and revenues[-1] and revenues[-1] > 0:
            revenue_growth = (revenues[0] / revenues[-1]) ** (1 / (len(revenues) - 1)) - 1

    if profit_growth is None and financials and len(financials) >= 3:
        profits = [float(f.get('net_profit')) for f in financials[:3] if f.get('net_profit')]
        if len(profits) >= 2 and profits[-1] and profits[-1] > 0 and profits[0] and profits[0] > 0:
            profit_growth = (profits[0] / profits[-1]) ** (1 / (len(profits) - 1)) - 1

    rev_growth_score = 50
    if revenue_growth is not None:
        rg = float(revenue_growth) * 100  # 转为百分比
        if rg >= 20:
            rev_growth_score = 100
        elif rg >= 10:
            rev_growth_score = 80
        elif rg >= 5:
            rev_growth_score = 60
        elif rg >= 0:
            rev_growth_score = 40
        else:
            rev_growth_score = 20

    profit_growth_score = 50
    if profit_growth is not None:
        pg = float(profit_growth) * 100
        if pg >= 20:
            profit_growth_score = 100
        elif pg >= 10:
            profit_growth_score = 80
        elif pg >= 5:
            profit_growth_score = 60
        elif pg >= 0:
            profit_growth_score = 40
        else:
            profit_growth_score = 20

    scores['growth'] = int(rev_growth_score * 0.4 + profit_growth_score * 0.6)

    # ===== 4. 运营能力评分 =====
    asset_turnover = indicators.get('asset_turnover')

    # 从财务数据估算资产周转率
    if asset_turnover is None and financials and len(financials) > 0:
        latest = financials[0]
        revenue = latest.get('revenue')
        total_assets = latest.get('total_assets')
        if revenue and total_assets and total_assets > 0:
            asset_turnover = float(revenue) / float(total_assets)

    turnover_score = 50
    if asset_turnover is not None:
        at = float(asset_turnover)
        if at >= 1.0:
            turnover_score = 100
        elif at >= 0.7:
            turnover_score = 80
        elif at >= 0.5:
            turnover_score = 60
        elif at >= 0.3:
            turnover_score = 40
        else:
            turnover_score = 30

    scores['operation'] = turnover_score

    # ===== 5. 现金流能力评分 =====
    py = indicators.get('penetrating_yield')
    fcf_yield = indicators.get('fcf_yield')

    py_score = 50
    if py:
        py_pct = float(py)
        if py_pct >= 10:
            py_score = 100
        elif py_pct >= 7:
            py_score = 80
        elif py_pct >= 5:
            py_score = 60
        elif py_pct >= 3:
            py_score = 40
        else:
            py_score = 20

    fcf_score = 50
    if fcf_yield is not None:
        fy = float(fcf_yield) * 100
        if fy >= 8:
            fcf_score = 100
        elif fy >= 5:
            fcf_score = 80
        elif fy >= 3:
            fcf_score = 60
        elif fy >= 0:
            fcf_score = 40
        else:
            fcf_score = 20

    scores['cashflow'] = int(py_score * 0.6 + fcf_score * 0.4)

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


def generate_health_flags(indicators, cash_health):
    """生成健康标志数组"""
    flags = []

    roe = indicators.get('roe_avg_3y')
    if roe and roe >= 15:
        flags.append('high_roe')

    consecutive_years = indicators.get('consecutive_dividend_years', 0)
    if consecutive_years and consecutive_years >= 5:
        flags.append('stable_dividend')

    debt_ratio = indicators.get('debt_ratio')
    if debt_ratio is not None and debt_ratio < 0.5:
        flags.append('low_debt')

    fcf_yield = indicators.get('fcf_yield')
    if fcf_yield is not None and fcf_yield > 0:
        flags.append('positive_fcf')

    profit_quality = indicators.get('profit_quality')
    if profit_quality and profit_quality >= 0.8:
        flags.append('profit_quality')

    py = indicators.get('penetrating_yield')
    if py and py >= 5:
        flags.append('high_penetrating_yield')

    dividend_yield = indicators.get('dividend_yield')
    if dividend_yield and dividend_yield >= 3:
        flags.append('high_dividend_yield')

    if cash_health and cash_health.get('health_flag') in ['稳健', '健康']:
        flags.append('cash_healthy')

    return flags


# ============================================================
# 主计算流程
# ============================================================
def calculate_penetrating_yield(stock_code):
    """
    计算单只股票的穿透回报率及所有指标

    完整算法流程:
    1. 获取财务数据和分红数据
    2. 计算保守净利润 N_cons
    3. 计算有效支付率 r_eff
    4. 计算现金健康度
    5. 计算穿透回报率 y_pen = (N_cons × r_eff) / 市值
    """
    import re

    # 验证股票代码格式
    # A股：6位数字 + 可选的.SH/.SZ后缀
    # 港股：5位数字（可能带前导0）+ 可选的.HK后缀
    if not re.match(r'^[\dA-Z]{5,6}(\.?(SH|SZ|HK))?$', stock_code, re.IGNORECASE):
        raise ValueError(f"Invalid stock code format: {stock_code}")

    conn = get_db_connection()
    cur = conn.cursor()

    # 获取股票基础信息
    cur.execute("""
        SELECT stock_code, stock_name, industry_l1, market
        FROM stocks WHERE stock_code = %s
    """, (stock_code,))
    stock_info = cur.fetchone()
    industry = stock_info[2] if stock_info and stock_info[2] else 'default'
    market = stock_info[3] if stock_info and stock_info[3] else None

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

    # 转换为 float
    close_price = float(close_price) if close_price else None
    market_cap = float(market_cap) if market_cap else None

    # 估算市值 (如果没有市值数据)
    if not market_cap and close_price:
        market_cap = close_price * 1000000000

    # 获取近5年财务数据
    cur.execute("""
        SELECT report_year, net_profit, net_profit_deducted, operating_cash_flow,
               free_cash_flow, roe, revenue, total_assets, total_liabilities,
               asset_liability_ratio, current_ratio,
               cash_and_equivalents, short_term_debt, long_term_debt,
               bonds_payable, current_portion_of_long_term_debt, interest_expense,
               buyback_amount
        FROM financial_statements
        WHERE stock_code = %s AND report_type = 'annual'
        ORDER BY report_year DESC
        LIMIT 5
    """, (stock_code,))
    financial_rows = cur.fetchall()

    # 转换为字典列表
    financials = []
    for row in financial_rows:
        financials.append({
            'report_year': row[0],
            'net_profit': row[1],
            'net_profit_deducted': row[2],
            'operating_cash_flow': row[3],
            'free_cash_flow': row[4],
            'roe': row[5],
            'revenue': row[6],
            'total_assets': row[7],
            'total_liabilities': row[8],
            'asset_liability_ratio': row[9],
            'current_ratio': row[10],
            'cash_and_equivalents': row[11],
            'short_term_debt': row[12],
            'long_term_debt': row[13],
            'bonds_payable': row[14],
            'current_portion_of_long_term_debt': row[15],
            'interest_expense': row[16],
            'buyback_amount': row[17]
        })

    # 获取分红数据（如果dividend_ratio为NULL，从cash_dividend计算）
    cur.execute("""
        SELECT
            d.dividend_year,
            d.cash_dividend,
            d.dividend_ratio,
            s.total_shares,
            f.net_profit
        FROM dividend_records d
        JOIN stocks s ON d.stock_code = s.stock_code
        LEFT JOIN financial_statements f ON d.stock_code = f.stock_code
            AND d.dividend_year = f.report_year
        WHERE d.stock_code = %s
        ORDER BY d.dividend_year DESC
    """, (stock_code,))
    dividend_rows = cur.fetchall()

    # 合并同一年的多次分红（港股有中期+末期分红）
    # 保存total_shares和net_profit用于重新计算支付率
    yearly_dividends = {}

    for r in dividend_rows:
        year = r[0]
        cash_div = r[1]
        div_ratio = r[2]
        total_shares = r[3]
        net_profit = r[4]

        # 转换Decimal类型为float
        if net_profit is not None:
            net_profit = float(net_profit)
        if total_shares is not None:
            total_shares = float(total_shares)

        if year not in yearly_dividends:
            yearly_dividends[year] = {
                'year': year,
                'cash_dividend': 0,
                'total_shares': total_shares,  # 保存该年的总股本
                'net_profit': net_profit,      # 保存该年的净利润
                'has_official_ratio': False     # 是否有官方支付率
            }

        # 累加每股分红
        if cash_div:
            yearly_dividends[year]['cash_dividend'] += float(cash_div)

        # 如果有官方支付率，优先使用（但只取一次）
        if div_ratio is not None and div_ratio > 0 and not yearly_dividends[year]['has_official_ratio']:
            yearly_dividends[year]['official_ratio'] = float(div_ratio)
            yearly_dividends[year]['has_official_ratio'] = True

    # 重新计算年度支付率
    dividend_records = []
    for year, data in yearly_dividends.items():
        payout_ratio = None

        # 优先使用官方支付率
        if data.get('has_official_ratio'):
            payout_ratio = data['official_ratio']
        # 否则从累计分红计算
        elif data['cash_dividend'] > 0 and data['total_shares'] and data['net_profit'] and data['net_profit'] > 0:
            try:
                total_dividend = data['cash_dividend'] * data['total_shares']
                payout_ratio = float(total_dividend / data['net_profit'])

                # 数据合理性验证
                if payout_ratio > 2.0:
                    logger.warning(f"{stock_code} {year}年支付率异常高: {payout_ratio:.2%}")
            except (ZeroDivisionError, TypeError, ValueError) as e:
                logger.debug(f"无法计算{stock_code} {year}年支付率: {e}")
                payout_ratio = None

        dividend_records.append({
            'year': year,
            'cash_dividend': data['cash_dividend'],
            'payout_ratio': payout_ratio
        })

    cur.close()
    conn.close()

    # ===== 开始计算 =====
    result = {
        'stock_code': stock_code,
        'calc_date': datetime.now().strftime('%Y-%m-%d'),
        'close_price': close_price,
        'total_market_cap': market_cap,
    }

    if not financials:
        return result, [], None

    # 1. 计算保守净利润（优先使用TTM数据）
    # 先提取年报净利润（后续计算需要）
    net_profits = [float(f['net_profit']) for f in financials if f.get('net_profit')]

    ttm_calc = get_ttm_calculator()
    ttm_result = ttm_calc.get_conservative_ttm(stock_code, industry)

    if ttm_result:
        # 使用TTM数据
        result['n_cons'] = ttm_result.n_cons
        result['n_cons_method'] = f'{ttm_result.method}({ttm_result.data_source})'
        result['ttm_latest'] = ttm_result.latest_ttm
        result['ttm_median'] = ttm_result.ttm_median
        logger.info(f"{stock_code} 使用{ttm_result.data_source}数据: 保守净利润={ttm_result.n_cons/1e8:.2f}亿 ({ttm_result.method})")
        n_cons_result = {'n_cons': ttm_result.n_cons, 'method': ttm_result.method}
    else:
        # 回退到年报数据
        n_cons_result = calculate_conservative_net_profit(net_profits, industry)
        if n_cons_result:
            result['n_cons'] = n_cons_result['n_cons']
            result['n_cons_method'] = n_cons_result['method']
            logger.info(f"{stock_code} 回退到年报数据: 保守净利润={n_cons_result['n_cons']/1e8:.2f}亿")

    # 2. 计算有效支付率
    fcf = float(financials[0].get('free_cash_flow')) if financials and financials[0].get('free_cash_flow') else None
    n_cons = n_cons_result['n_cons'] if n_cons_result else None

    # 优先：A股从同花顺获取官方支付率（最准确）
    official_ratio = None
    if market in ['SH', 'SZ']:  # A股
        # 去掉后缀（如 '600519.SH' -> '600519'）
        pure_code = stock_code.split('.')[0]
        official_ratio = fetch_official_payout_ratio_from_tonghuashun(pure_code)

    if official_ratio is not None and official_ratio > 0:
        # 使用同花顺官方数据
        result['r_eff'] = official_ratio
        result['r_eff_source'] = '同花顺官方数据'
        result['payout_ratio'] = official_ratio
        logger.info(f"{stock_code} 使用同花顺官方支付率: {official_ratio:.4f}")
    else:
        # Fallback: 使用原有算法计算
        r_eff_result = calculate_effective_payout_ratio(dividend_records, n_cons, fcf)
        if r_eff_result:
            result['r_eff'] = r_eff_result['r_eff']
            result['r_eff_source'] = r_eff_result['source']
            result['payout_ratio'] = r_eff_result['r_eff']
            logger.info(f"{stock_code} 使用计算支付率: {r_eff_result['r_eff']:.4f} (来源: {r_eff_result['source']})")

    # 保持向后兼容：仍然使用r_eff_result处理后续逻辑
    if official_ratio:
        r_eff_result = {'r_eff': official_ratio, 'source': '同花顺官方数据'}
    elif not result.get('r_eff'):
        r_eff_result = None

    # 3. 计算预期分红和现金健康度
    expected_dividend = None
    if n_cons and r_eff_result:
        expected_dividend = n_cons * r_eff_result['r_eff']

    cfo = float(financials[0].get('operating_cash_flow')) if financials and financials[0].get('operating_cash_flow') else None
    capex = None  # 需要从投资现金流中估算
    if financials and financials[0].get('free_cash_flow') and cfo:
        capex = float(cfo) - float(financials[0].get('free_cash_flow'))

    # 获取现金和有息负债数据
    cash_and_equivalents = None
    interest_bearing_debt = None
    interest_expense = None
    if financials:
        f = financials[0]
        cash_and_equivalents = float(f.get('cash_and_equivalents')) if f.get('cash_and_equivalents') else None
        interest_expense = float(f.get('interest_expense')) if f.get('interest_expense') else None
        # 有息负债 = 短期借款 + 长期借款 + 应付债券 + 一年内到期长债
        debt_components = [
            float(f.get('short_term_debt')) if f.get('short_term_debt') else 0,
            float(f.get('long_term_debt')) if f.get('long_term_debt') else 0,
            float(f.get('bonds_payable')) if f.get('bonds_payable') else 0,
            float(f.get('current_portion_of_long_term_debt')) if f.get('current_portion_of_long_term_debt') else 0,
        ]
        interest_bearing_debt = sum(debt_components)

    cash_health = calculate_cash_health(
        cfo=cfo,
        capex=capex,
        interest_expense=interest_expense,
        cash_and_equivalents=cash_and_equivalents,
        interest_bearing_debt=interest_bearing_debt,
        expected_dividend=expected_dividend,
        industry=industry
    )

    if cash_health:
        result['rcf'] = cash_health['rcf']
        result['cash_reserve'] = cash_health['cash_reserve']
        result['cov_div'] = cash_health['cov_div']
        result['buffer_months'] = cash_health['buffer_months']
        result['cash_health_flag'] = cash_health['health_flag']

    # 4. 计算穿透回报率
    # 初始化默认值
    result['buyback_yield'] = 0

    # 获取最新年度的回购金额
    buyback_amount = None
    if financials and financials[0].get('buyback_amount'):
        buyback_amount = float(financials[0]['buyback_amount'])

    # 分红收益率 y_div = (N_cons × r_eff) / M
    if n_cons and r_eff_result and market_cap and float(market_cap) > 0:
        dividend_income = float(n_cons) * float(r_eff_result['r_eff'])
        result['dividend_yield'] = (dividend_income / float(market_cap)) * 100

        # 回购收益率 y_buyback = buyback_amount / M
        buyback_income = buyback_amount if buyback_amount else 0
        result['buyback_yield'] = (buyback_income / float(market_cap)) * 100 if buyback_income > 0 else 0

        # 穿透回报率 = 分红收益率 + 回购收益率
        result['penetrating_yield'] = result['dividend_yield'] + result['buyback_yield']

        logger.info(f"{stock_code} 穿透回报率: {result['penetrating_yield']:.2f}% = 分红 {result['dividend_yield']:.2f}% + 回购 {result['buyback_yield']:.2f}%")

    # 5. 计算其他指标
    # 3年平均净利润
    if net_profits:
        result['net_profit_avg_3y'] = sum(net_profits[:3]) / min(len(net_profits), 3)

    # 平均ROE
    roes = [float(f['roe']) for f in financials if f.get('roe')]
    if roes:
        result['roe_avg_3y'] = sum(roes[:3]) / min(len(roes), 3)

    # 利润质量 (CFO/净利润)
    if financials and financials[0].get('operating_cash_flow') and financials[0].get('net_profit'):
        np = financials[0]['net_profit']
        if np and np > 0:
            result['profit_quality'] = float(financials[0]['operating_cash_flow']) / float(np)

    # FCF收益率
    if fcf and market_cap and market_cap > 0:
        result['fcf_yield'] = (float(fcf) / market_cap) * 100

    # 资产负债率
    if financials and financials[0].get('asset_liability_ratio'):
        result['debt_ratio'] = float(financials[0]['asset_liability_ratio'])

    # 连续分红年数
    dividend_years = [r['year'] for r in dividend_records if r.get('cash_dividend') and float(r['cash_dividend']) > 0]
    result['consecutive_dividend_years'] = len(dividend_years)

    # 6. 计算扣除现金后的PE (PE_ex_cash)
    # PE_ex_cash = (市值 - 净现金) / 净利润
    # 净现金 = 现金及等价物 - 有息负债
    if market_cap and market_cap > 0 and n_cons and n_cons > 0:
        net_cash = 0
        if cash_and_equivalents:
            net_cash = cash_and_equivalents
        if interest_bearing_debt:
            net_cash -= interest_bearing_debt

        result['net_cash'] = net_cash

        # 扣除现金后的企业价值
        enterprise_value = float(market_cap) - net_cash
        if enterprise_value > 0:
            result['pe_ex_cash'] = enterprise_value / n_cons
            logger.info(f"{stock_code} PE_ex_cash: {result['pe_ex_cash']:.2f} (市值={market_cap/1e8:.0f}亿, 净现金={net_cash/1e8:.0f}亿)")

    # 7. 计算增长率 (3年复合增长率)
    if financials and len(financials) >= 3:
        # 营收增长率
        revenues = [float(f.get('revenue')) for f in financials[:4] if f.get('revenue')]
        if len(revenues) >= 2 and revenues[-1] and revenues[-1] > 0:
            years = len(revenues) - 1
            result['revenue_growth_3y'] = (revenues[0] / revenues[-1]) ** (1 / years) - 1

        # 利润增长率
        profits = [float(f.get('net_profit')) for f in financials[:4] if f.get('net_profit') and float(f.get('net_profit')) > 0]
        if len(profits) >= 2 and profits[-1] and profits[-1] > 0:
            years = len(profits) - 1
            result['profit_growth_3y'] = (profits[0] / profits[-1]) ** (1 / years) - 1

    return result, financials, cash_health


def save_indicators(indicators, health_scores, health_flags):
    """保存计算结果到数据库"""
    conn = get_db_connection()
    cur = conn.cursor()

    data = {**indicators, **health_scores, 'health_flags': health_flags}

    insert_sql = """
        INSERT INTO calculated_indicators (
            stock_code, calc_date,
            penetrating_yield, owner_earnings,
            net_profit_avg_3y,
            dividend_yield, buyback_yield, dividend_yield_avg_3y, consecutive_dividend_years,
            payout_ratio, payout_ratio_avg_3y,
            roe_avg_3y, profit_quality, debt_ratio, fcf_yield,
            health_score_profitability, health_score_solvency, health_score_growth,
            health_score_operation, health_score_cashflow, health_score_total,
            health_flags,
            rcf, cash_reserve, cov_div, buffer_months, cash_health_flag,
            pe_ex_cash, net_cash, revenue_growth_3y, profit_growth_3y
        ) VALUES (
            %(stock_code)s, %(calc_date)s,
            %(penetrating_yield)s, %(owner_earnings)s,
            %(net_profit_avg_3y)s,
            %(dividend_yield)s, %(buyback_yield)s, %(dividend_yield_avg_3y)s, %(consecutive_dividend_years)s,
            %(payout_ratio)s, %(payout_ratio_avg_3y)s,
            %(roe_avg_3y)s, %(profit_quality)s, %(debt_ratio)s, %(fcf_yield)s,
            %(health_score_profitability)s, %(health_score_solvency)s, %(health_score_growth)s,
            %(health_score_operation)s, %(health_score_cashflow)s, %(health_score_total)s,
            %(health_flags)s,
            %(rcf)s, %(cash_reserve)s, %(cov_div)s, %(buffer_months)s, %(cash_health_flag)s,
            %(pe_ex_cash)s, %(net_cash)s, %(revenue_growth_3y)s, %(profit_growth_3y)s
        )
        ON CONFLICT (stock_code, calc_date) DO UPDATE SET
            penetrating_yield = EXCLUDED.penetrating_yield,
            owner_earnings = EXCLUDED.owner_earnings,
            dividend_yield = EXCLUDED.dividend_yield,
            buyback_yield = EXCLUDED.buyback_yield,
            payout_ratio = EXCLUDED.payout_ratio,
            roe_avg_3y = EXCLUDED.roe_avg_3y,
            profit_quality = EXCLUDED.profit_quality,
            debt_ratio = EXCLUDED.debt_ratio,
            fcf_yield = EXCLUDED.fcf_yield,
            health_score_profitability = EXCLUDED.health_score_profitability,
            health_score_solvency = EXCLUDED.health_score_solvency,
            health_score_growth = EXCLUDED.health_score_growth,
            health_score_operation = EXCLUDED.health_score_operation,
            health_score_cashflow = EXCLUDED.health_score_cashflow,
            health_score_total = EXCLUDED.health_score_total,
            health_flags = EXCLUDED.health_flags,
            rcf = EXCLUDED.rcf,
            cash_reserve = EXCLUDED.cash_reserve,
            cov_div = EXCLUDED.cov_div,
            buffer_months = EXCLUDED.buffer_months,
            cash_health_flag = EXCLUDED.cash_health_flag,
            pe_ex_cash = EXCLUDED.pe_ex_cash,
            net_cash = EXCLUDED.net_cash,
            revenue_growth_3y = EXCLUDED.revenue_growth_3y,
            profit_growth_3y = EXCLUDED.profit_growth_3y,
            updated_at = CURRENT_TIMESTAMP
    """

    # 填充缺失值为None
    default_fields = [
        'penetrating_yield', 'owner_earnings', 'net_profit_avg_3y',
        'dividend_yield', 'dividend_yield_avg_3y', 'consecutive_dividend_years',
        'payout_ratio', 'payout_ratio_avg_3y',
        'roe_avg_3y', 'profit_quality', 'debt_ratio', 'fcf_yield',
        'rcf', 'cash_reserve', 'cov_div', 'buffer_months', 'cash_health_flag',
        'pe_ex_cash', 'net_cash', 'revenue_growth_3y', 'profit_growth_3y'
    ]
    for key in default_fields:
        if key not in data:
            data[key] = None

    cur.execute(insert_sql, data)
    conn.commit()
    cur.close()
    conn.close()


def calculate_all_stocks():
    """计算所有股票的指标"""
    logger.info("=" * 60)
    logger.info("穿透回报率计算服务 (完整算法版)")
    logger.info("=" * 60)
    logger.info(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("SELECT stock_code, stock_name FROM stocks WHERE status = 'active'")
    stocks = cur.fetchall()
    cur.close()
    conn.close()

    logger.info(f"待计算股票: {len(stocks)} 只\n")

    success_count = 0
    for code, name in stocks:
        logger.info(f"  计算 {code} {name}...")

        try:
            calc_result = calculate_penetrating_yield(code)

            if calc_result is None:
                logger.warning(f"  {code} 数据不足，跳过")
                continue

            indicators, financials, cash_health = calc_result

            if not indicators:
                logger.warning(f"  {code} 数据不足，跳过")
                continue

            # 计算健康评分
            health_scores = calculate_health_score(indicators, financials)

            # 生成健康标志
            health_flags = generate_health_flags(indicators, cash_health)

            # 保存结果
            save_indicators(indicators, health_scores, health_flags)

            py = indicators.get('penetrating_yield', 'N/A')
            dy = indicators.get('dividend_yield', 'N/A')
            hs = health_scores.get('health_score_total', 'N/A')

            py_str = f"{py:.2f}%" if isinstance(py, (int, float)) else py
            dy_str = f"{dy:.2f}%" if isinstance(dy, (int, float)) else dy

            logger.info(f"    ✅ 穿透率:{py_str} 股息率:{dy_str} 健康分:{hs}")
            success_count += 1

        except Exception as e:
            logger.error(f"    ❌ 错误: {e}")

    logger.info("\n" + "=" * 60)
    logger.info(f"计算完成! 成功: {success_count}/{len(stocks)}")
    logger.info(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 60)


def refresh_materialized_view():
    """刷新物化视图"""
    logger.info("\n刷新物化视图...")
    conn = get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("REFRESH MATERIALIZED VIEW latest_indicators_view")
        conn.commit()
        logger.info("✅ 物化视图刷新成功")
    except Exception as e:
        logger.error(f"❌ 物化视图刷新失败: {e}")

    cur.close()
    conn.close()


if __name__ == '__main__':
    calculate_all_stocks()
    refresh_materialized_view()
