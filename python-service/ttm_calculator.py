"""
TTM (Trailing Twelve Months) 计算模块

实现滚动12个月财务数据计算，用于获取更及时的财务指标。

核心概念：
- TTM = 最新年报 + (最新季报累计 - 上年同期累计)
- 保守TTM = min(最新TTM, TTM中位数) × 行业保守系数

使用示例:
    calculator = TTMCalculator()
    ttm_data = calculator.get_conservative_ttm("600519")
"""

import logging
from typing import Optional, Dict, List, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from statistics import median

logger = logging.getLogger(__name__)


@dataclass
class TTMData:
    """单期TTM数据"""
    stock_code: str
    period_end: str           # 计算截止期，如 "2025Q3"
    base_annual_year: int     # 基准年报年份
    interim_type: str         # 季报类型: q1, semi_annual, q3
    interim_year: int         # 季报年份

    # TTM财务数据
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    operating_cash_flow: Optional[float] = None
    free_cash_flow: Optional[float] = None

    # 计算来源
    calculation_method: str = "ttm"  # ttm 或 annual_fallback

    def to_dict(self) -> Dict[str, Any]:
        return {
            'stock_code': self.stock_code,
            'period_end': self.period_end,
            'base_annual_year': self.base_annual_year,
            'interim_type': self.interim_type,
            'interim_year': self.interim_year,
            'revenue': self.revenue,
            'net_profit': self.net_profit,
            'operating_cash_flow': self.operating_cash_flow,
            'free_cash_flow': self.free_cash_flow,
            'calculation_method': self.calculation_method
        }


@dataclass
class ConservativeTTMResult:
    """保守TTM计算结果"""
    stock_code: str
    n_cons: float                      # 保守净利润
    method: str                        # 使用的方法: 单期口径 或 多期口径
    factor: float                      # 行业保守系数
    latest_ttm: Optional[float]        # 最新TTM净利润
    ttm_median: Optional[float]        # TTM中位数
    ttm_series: List[float]            # TTM序列
    data_source: str                   # 数据来源: ttm 或 annual_fallback

    def to_dict(self) -> Dict[str, Any]:
        return {
            'stock_code': self.stock_code,
            'n_cons': self.n_cons,
            'method': self.method,
            'factor': self.factor,
            'latest_ttm': self.latest_ttm,
            'ttm_median': self.ttm_median,
            'ttm_series': self.ttm_series,
            'data_source': self.data_source
        }


class TTMCalculator:
    """TTM计算器

    计算滚动12个月财务数据，支持：
    - 单期TTM计算
    - 历史TTM序列计算
    - 保守TTM（多期中位数）

    Attributes:
        conn: 数据库连接
    """

    # 报告期类型权重（用于确定最新季报）
    PERIOD_ORDER = {
        'q3': 3,       # 三季报 (1-9月累计)
        'semi_annual': 2,  # 半年报 (1-6月累计)
        'q1': 1        # 一季报 (1-3月累计)
    }

    # 行业保守系数
    INDUSTRY_FACTORS = {
        'default': 0.85,
        '白酒': 0.9,
        '公用事业': 0.8,
        '周期': 0.65,
        '科技': 0.75,
        '金融': 0.8,
        '地产': 0.6,
        'REIT': 0.85
    }

    def __init__(self, db_connection=None):
        self.conn = db_connection

    def _get_connection(self):
        """获取数据库连接"""
        if self.conn:
            return self.conn
        # 使用 data_import 中的连接函数
        from data_import import get_db_connection
        return get_db_connection()

    def get_conservative_factor(self, industry: str = 'default') -> float:
        """获取行业保守系数"""
        return self.INDUSTRY_FACTORS.get(industry, self.INDUSTRY_FACTORS['default'])

    def calculate_single_ttm(
        self,
        annual_data: Dict[str, Any],
        current_interim: Dict[str, Any],
        prev_year_interim: Dict[str, Any]
    ) -> Optional[TTMData]:
        """计算单期TTM

        TTM = 年报 + (当期累计 - 上年同期累计)

        Args:
            annual_data: 年报数据
            current_interim: 当年季报/半年报数据
            prev_year_interim: 上年同期数据

        Returns:
            TTMData 或 None（数据不足）
        """
        if not annual_data or not current_interim or not prev_year_interim:
            return None

        stock_code = annual_data.get('stock_code', '')
        annual_year = annual_data.get('report_year')
        interim_type = current_interim.get('report_type')
        interim_year = current_interim.get('report_year')

        # 计算TTM净利润
        annual_profit = annual_data.get('net_profit')
        current_profit = current_interim.get('net_profit')
        prev_profit = prev_year_interim.get('net_profit')

        ttm_profit = None
        if all(v is not None for v in [annual_profit, current_profit, prev_profit]):
            ttm_profit = float(annual_profit) + (float(current_profit) - float(prev_profit))

        # 计算TTM营收
        annual_revenue = annual_data.get('revenue')
        current_revenue = current_interim.get('revenue')
        prev_revenue = prev_year_interim.get('revenue')

        ttm_revenue = None
        if all(v is not None for v in [annual_revenue, current_revenue, prev_revenue]):
            ttm_revenue = float(annual_revenue) + (float(current_revenue) - float(prev_revenue))

        # 计算TTM经营现金流
        annual_ocf = annual_data.get('operating_cash_flow')
        current_ocf = current_interim.get('operating_cash_flow')
        prev_ocf = prev_year_interim.get('operating_cash_flow')

        ttm_ocf = None
        if all(v is not None for v in [annual_ocf, current_ocf, prev_ocf]):
            ttm_ocf = float(annual_ocf) + (float(current_ocf) - float(prev_ocf))

        # 计算TTM自由现金流
        annual_fcf = annual_data.get('free_cash_flow')
        current_fcf = current_interim.get('free_cash_flow')
        prev_fcf = prev_year_interim.get('free_cash_flow')

        ttm_fcf = None
        if all(v is not None for v in [annual_fcf, current_fcf, prev_fcf]):
            ttm_fcf = float(annual_fcf) + (float(current_fcf) - float(prev_fcf))

        period_end = f"{interim_year}{interim_type.upper()}"

        return TTMData(
            stock_code=stock_code,
            period_end=period_end,
            base_annual_year=annual_year,
            interim_type=interim_type,
            interim_year=interim_year,
            revenue=ttm_revenue,
            net_profit=ttm_profit,
            operating_cash_flow=ttm_ocf,
            free_cash_flow=ttm_fcf,
            calculation_method='ttm'
        )

    def get_financial_data(self, stock_code: str) -> Dict[str, List[Dict]]:
        """从数据库获取财务数据

        Returns:
            {
                'annual': [...],      # 年报数据（按年份倒序）
                'q3': [...],          # 三季报
                'semi_annual': [...], # 半年报
                'q1': [...]           # 一季报
            }
        """
        conn = self._get_connection()
        cur = conn.cursor()

        query = """
            SELECT stock_code, report_year, report_type,
                   revenue, net_profit, operating_cash_flow, free_cash_flow
            FROM financial_statements
            WHERE stock_code = %s
            ORDER BY report_year DESC,
                     CASE report_type
                         WHEN 'annual' THEN 4
                         WHEN 'q3' THEN 3
                         WHEN 'semi_annual' THEN 2
                         WHEN 'q1' THEN 1
                     END DESC
        """
        cur.execute(query, (stock_code,))
        rows = cur.fetchall()
        cur.close()

        result = {
            'annual': [],
            'q3': [],
            'semi_annual': [],
            'q1': []
        }

        columns = ['stock_code', 'report_year', 'report_type',
                   'revenue', 'net_profit', 'operating_cash_flow', 'free_cash_flow']

        for row in rows:
            data = dict(zip(columns, row))
            report_type = data['report_type']
            if report_type in result:
                result[report_type].append(data)

        return result

    def calculate_ttm_series(self, stock_code: str) -> List[TTMData]:
        """计算历史TTM序列

        为每个可用的季报计算对应的TTM值。

        Args:
            stock_code: 股票代码

        Returns:
            TTM数据列表（按时间倒序）
        """
        data = self.get_financial_data(stock_code)

        annuals = {d['report_year']: d for d in data['annual']}
        ttm_list = []

        # 遍历每个季报类型
        for period_type in ['q3', 'semi_annual', 'q1']:
            for interim in data[period_type]:
                year = interim['report_year']

                # 找对应的年报（上一年）
                annual = annuals.get(year - 1)
                if not annual:
                    continue

                # 找上年同期季报
                prev_year_interims = [d for d in data[period_type]
                                     if d['report_year'] == year - 1]
                if not prev_year_interims:
                    continue

                prev_interim = prev_year_interims[0]

                # 计算TTM
                ttm = self.calculate_single_ttm(annual, interim, prev_interim)
                if ttm and ttm.net_profit is not None:
                    ttm_list.append(ttm)

        return ttm_list

    def get_latest_ttm(self, stock_code: str) -> Optional[TTMData]:
        """获取最新的TTM数据

        优先级：Q3 > 半年报 > Q1

        Args:
            stock_code: 股票代码

        Returns:
            最新TTM数据或None
        """
        ttm_series = self.calculate_ttm_series(stock_code)
        if ttm_series:
            return ttm_series[0]
        return None

    def get_conservative_ttm(
        self,
        stock_code: str,
        industry: str = 'default'
    ) -> Optional[ConservativeTTMResult]:
        """计算保守TTM净利润

        策略：
        - 单期口径：最新TTM × 保守系数
        - 多期口径：TTM中位数 × 保守系数
        - 取低值

        如果无法计算TTM，回退到年报数据。

        Args:
            stock_code: 股票代码
            industry: 行业类型

        Returns:
            ConservativeTTMResult 或 None
        """
        factor = self.get_conservative_factor(industry)

        # 尝试计算TTM序列
        ttm_series = self.calculate_ttm_series(stock_code)
        ttm_profits = [t.net_profit for t in ttm_series if t.net_profit is not None]

        if ttm_profits:
            # TTM数据可用
            latest_ttm = ttm_profits[0]
            n_1 = latest_ttm * factor  # 单期口径

            # 多期口径（需要至少3期）
            n_2 = None
            ttm_med = None
            if len(ttm_profits) >= 3:
                ttm_med = median(ttm_profits[:4])  # 最近4期
                n_2 = ttm_med * factor

            # 取低值
            if n_1 is not None and n_2 is not None:
                n_cons = min(n_1, n_2)
                method = '单期口径' if n_cons == n_1 else '多期口径'
            elif n_1 is not None:
                n_cons = n_1
                method = '单期口径'
            else:
                n_cons = n_2
                method = '多期口径'

            return ConservativeTTMResult(
                stock_code=stock_code,
                n_cons=n_cons,
                method=method,
                factor=factor,
                latest_ttm=latest_ttm,
                ttm_median=ttm_med,
                ttm_series=ttm_profits,
                data_source='ttm'
            )

        # 回退到年报数据
        logger.info(f"{stock_code}: 无法计算TTM，回退到年报数据")
        data = self.get_financial_data(stock_code)
        annual_profits = [d['net_profit'] for d in data['annual']
                         if d.get('net_profit') is not None]

        if not annual_profits:
            return None

        latest_annual = float(annual_profits[0])
        n_1 = latest_annual * factor

        n_2 = None
        annual_med = None
        if len(annual_profits) >= 3:
            annual_med = median([float(p) for p in annual_profits[:5]])
            n_2 = annual_med * factor

        if n_1 is not None and n_2 is not None:
            n_cons = min(n_1, n_2)
            method = '单期口径' if n_cons == n_1 else '多期口径'
        elif n_1 is not None:
            n_cons = n_1
            method = '单期口径'
        else:
            n_cons = n_2
            method = '多期口径'

        return ConservativeTTMResult(
            stock_code=stock_code,
            n_cons=n_cons,
            method=method,
            factor=factor,
            latest_ttm=None,
            ttm_median=annual_med,
            ttm_series=[float(p) for p in annual_profits],
            data_source='annual_fallback'
        )


# 模块级便捷函数
_calculator: Optional[TTMCalculator] = None


def get_ttm_calculator() -> TTMCalculator:
    """获取TTM计算器单例"""
    global _calculator
    if _calculator is None:
        _calculator = TTMCalculator()
    return _calculator


def reset_ttm_calculator():
    """重置TTM计算器"""
    global _calculator
    _calculator = None
