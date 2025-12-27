"""
财报API客户端

封装与财报收集服务的所有交互，包括：
- 搜索财报PDF
- 下载财报PDF
- 提取结构化财务数据

使用示例:
    client = ReportAPIClient()
    data = client.get_financial_data("600519", Market.CN, 2024)
"""

import requests
import time
import logging
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class Market(Enum):
    """市场类型"""
    CN = "cn"  # A股
    HK = "hk"  # 港股


class ReportType(Enum):
    """报告类型"""
    ANNUAL = "annual"           # 年报
    SEMI_ANNUAL = "semi_annual" # 半年报
    QUARTERLY = "quarterly"     # 季报


@dataclass
class FinancialData:
    """结构化财务数据"""
    report_year: int
    report_type: str = "annual"

    # 利润表
    revenue: Optional[float] = None
    net_profit: Optional[float] = None
    net_profit_deducted: Optional[float] = None
    gross_profit: Optional[float] = None
    operating_profit: Optional[float] = None
    rd_expense: Optional[float] = None
    interest_expense: Optional[float] = None
    selling_expense: Optional[float] = None
    admin_expense: Optional[float] = None

    # 资产负债表
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    total_equity: Optional[float] = None
    accounts_receivable: Optional[float] = None
    inventory: Optional[float] = None
    cash_and_equivalents: Optional[float] = None
    short_term_debt: Optional[float] = None
    long_term_debt: Optional[float] = None

    # 现金流量表
    operating_cash_flow: Optional[float] = None
    investing_cash_flow: Optional[float] = None
    financing_cash_flow: Optional[float] = None
    capital_expenditure: Optional[float] = None
    free_cash_flow: Optional[float] = None

    # 财务指标
    eps: Optional[float] = None
    roe: Optional[float] = None
    roa: Optional[float] = None
    debt_ratio: Optional[float] = None
    current_ratio: Optional[float] = None
    gross_margin: Optional[float] = None
    net_margin: Optional[float] = None
    total_shares: Optional[int] = None

    # 元数据
    source: str = "report_api"
    extracted_at: Optional[str] = None
    from_cache: bool = False

    def to_db_dict(self) -> Dict[str, Any]:
        """转换为数据库字段格式"""
        return {
            'report_year': self.report_year,
            'report_type': self.report_type,
            'revenue': self.revenue,
            'net_profit': self.net_profit,
            'net_profit_deducted': self.net_profit_deducted,
            'gross_profit_margin': self.gross_margin,
            'net_profit_margin': self.net_margin,
            'total_assets': self.total_assets,
            'total_liabilities': self.total_liabilities,
            'total_equity': self.total_equity,
            'operating_cash_flow': self.operating_cash_flow,
            'investing_cash_flow': self.investing_cash_flow,
            'financing_cash_flow': self.financing_cash_flow,
            'free_cash_flow': self.free_cash_flow,
            'roe': self.roe,
            'roa': self.roa,
            'asset_liability_ratio': self.debt_ratio,
            'current_ratio': self.current_ratio,
            'eps': self.eps,
            'cash_and_equivalents': self.cash_and_equivalents,
            'short_term_debt': self.short_term_debt,
            'long_term_debt': self.long_term_debt,
            'accounts_receivable': self.accounts_receivable,
            'inventory': self.inventory,
            'rd_expense': self.rd_expense,
            'selling_expense': self.selling_expense,
            'admin_expense': self.admin_expense,
            'interest_expense': self.interest_expense,
        }


class ReportAPIClient:
    """财报API客户端

    封装与财报API服务的所有交互。

    Attributes:
        base_url: API服务地址
        timeout: 请求超时时间（秒）
    """

    DEFAULT_BASE_URL = "http://localhost:8001"
    DEFAULT_TIMEOUT = 120  # PDF提取可能需要较长时间

    def __init__(self, base_url: str = None, timeout: int = None):
        self.base_url = base_url or self.DEFAULT_BASE_URL
        self.timeout = timeout or self.DEFAULT_TIMEOUT
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        })
        self._api_available = None

    def health_check(self) -> bool:
        """检查API服务是否可用

        Returns:
            True if API is available, False otherwise
        """
        try:
            resp = self.session.get(
                f"{self.base_url}/health",
                timeout=5
            )
            self._api_available = resp.status_code == 200
            return self._api_available
        except Exception as e:
            logger.debug(f"财报API健康检查失败: {e}")
            self._api_available = False
            return False

    def is_available(self, force_check: bool = False) -> bool:
        """检查API是否可用（带缓存）"""
        if self._api_available is None or force_check:
            return self.health_check()
        return self._api_available

    def search_reports(
        self,
        stock_code: str,
        market: Market,
        report_type: ReportType = ReportType.ANNUAL,
        max_count: int = 5
    ) -> List[Dict[str, Any]]:
        """搜索可用的财报PDF

        Args:
            stock_code: 股票代码 (A股6位, 港股5位)
            market: 市场类型
            report_type: 报告类型
            max_count: 最大返回数量

        Returns:
            财报列表，每个包含 title, pdf_url, year 等信息
        """
        endpoint = f"/api/v1/reports/{market.value}/search"
        params = {
            "stock_code": stock_code,
            "report_type": report_type.value,
            "max_count": max_count
        }

        try:
            resp = self.session.get(
                f"{self.base_url}{endpoint}",
                params=params,
                timeout=30
            )
            resp.raise_for_status()
            result = resp.json()

            if result.get("success"):
                data = result.get("data", {})
                # API返回格式: {success, data: {reports: [...]}}
                if isinstance(data, dict):
                    return data.get("reports", [])
                elif isinstance(data, list):
                    return data
                else:
                    return []
            else:
                logger.warning(f"搜索财报失败: {result.get('error')}")
                return []
        except Exception as e:
            logger.error(f"搜索财报异常 {stock_code}: {e}")
            return []

    def download_report(
        self,
        stock_code: str,
        market: Market,
        report_type: ReportType = ReportType.ANNUAL,
        max_count: int = 1
    ) -> Optional[Dict[str, Any]]:
        """下载财报PDF

        Args:
            stock_code: 股票代码
            market: 市场类型
            report_type: 报告类型
            max_count: 最大下载数量

        Returns:
            下载结果，包含 pdf_ids, files 等
        """
        endpoint = f"/api/v1/reports/{market.value}/batch-download"
        payload = {
            "stock_code": stock_code,
            "report_type": report_type.value,
            "max_count": max_count
        }

        try:
            resp = self.session.post(
                f"{self.base_url}{endpoint}",
                json=payload,
                timeout=180  # 下载可能较慢
            )
            resp.raise_for_status()
            result = resp.json()

            if result.get("success"):
                return result.get("data", {})
            else:
                logger.warning(f"下载财报失败: {result.get('error')}")
                return None
        except Exception as e:
            logger.error(f"下载财报异常 {stock_code}: {e}")
            return None

    def extract_content(
        self,
        pdf_id: int = None,
        pdf_path: str = None,
        force_refresh: bool = False
    ) -> Optional[Dict[str, Any]]:
        """提取PDF中的结构化财务数据

        注意: 首次提取需要约20秒，后续从缓存返回约1秒

        Args:
            pdf_id: PDF记录ID (二选一)
            pdf_path: PDF文件路径 (二选一)
            force_refresh: 强制重新提取 (忽略缓存)

        Returns:
            结构化财务数据，包含 income_statement, balance_sheet,
            cash_flow_statement, financial_metrics 等
        """
        if not pdf_id and not pdf_path:
            raise ValueError("必须提供 pdf_id 或 pdf_path")

        endpoint = "/api/v1/extract/content"
        payload = {"force_refresh": force_refresh}

        if pdf_id:
            payload["pdf_id"] = pdf_id
        if pdf_path:
            payload["pdf_path"] = pdf_path

        try:
            resp = self.session.post(
                f"{self.base_url}{endpoint}",
                json=payload,
                timeout=self.timeout
            )
            resp.raise_for_status()
            result = resp.json()

            if result.get("success"):
                return result.get("data", {})
            else:
                logger.warning(f"提取财务数据失败: {result.get('error')}")
                return None
        except Exception as e:
            logger.error(f"提取财务数据异常: {e}")
            return None

    def get_financial_data(
        self,
        stock_code: str,
        market: Market,
        year: int = None,
        report_type: ReportType = ReportType.ANNUAL
    ) -> Optional[FinancialData]:
        """一站式获取结构化财务数据

        自动完成: 搜索 -> 下载 -> 提取 -> 转换

        Args:
            stock_code: 股票代码
            market: 市场类型
            year: 报告年份 (可选，不指定则获取最新)
            report_type: 报告类型

        Returns:
            FinancialData 对象，包含所有财务数据
        """
        # 1. 检查API可用性
        if not self.is_available():
            logger.warning("财报API不可用")
            return None

        # 2. 搜索报告
        logger.info(f"搜索 {stock_code} 财报...")
        reports = self.search_reports(stock_code, market, report_type, max_count=3)
        if not reports:
            logger.warning(f"未找到 {stock_code} 的财报")
            return None

        # 3. 选择目标报告
        target_report = None
        for report in reports:
            report_year = report.get("year")
            if year and report_year == year:
                target_report = report
                break
        if not target_report:
            target_report = reports[0]  # 使用最新的

        target_year = target_report.get("year", year)
        logger.info(f"选择 {stock_code} {target_year}年报")

        # 4. 下载报告
        logger.info(f"下载 {stock_code} 财报PDF...")
        download_result = self.download_report(stock_code, market, report_type, max_count=1)
        if not download_result:
            logger.error(f"下载 {stock_code} 财报失败")
            return None

        # API返回 files 数组（文件路径）或 pdf_ids 数组
        pdf_files = download_result.get("files", [])
        pdf_ids = download_result.get("pdf_ids", [])

        if not pdf_files and not pdf_ids:
            logger.error(f"下载 {stock_code} 财报未返回文件")
            return None

        # 5. 提取数据
        logger.info(f"提取 {stock_code} 财务数据 (可能需要20秒)...")
        if pdf_files:
            extracted = self.extract_content(pdf_path=pdf_files[0])
        else:
            extracted = self.extract_content(pdf_id=pdf_ids[0])
        if not extracted:
            logger.error(f"提取 {stock_code} 财务数据失败")
            return None

        # 6. 转换为 FinancialData
        return self._convert_to_financial_data(extracted, target_year)

    def _convert_to_financial_data(
        self,
        extracted: Dict[str, Any],
        report_year: int
    ) -> FinancialData:
        """将API返回数据转换为 FinancialData 对象"""
        income = extracted.get("income_statement", {}) or {}
        balance = extracted.get("balance_sheet", {}) or {}
        cashflow = extracted.get("cash_flow_statement", {}) or {}
        metrics = extracted.get("financial_metrics", {}) or {}
        cache_info = extracted.get("_cache_info", {}) or {}

        return FinancialData(
            report_year=report_year,
            report_type="annual",

            # 利润表
            revenue=income.get("revenue"),
            net_profit=income.get("net_profit"),
            net_profit_deducted=income.get("net_profit_deducted"),
            gross_profit=income.get("gross_profit"),
            operating_profit=income.get("operating_profit"),
            rd_expense=income.get("rd_expense"),
            interest_expense=income.get("interest_expense"),
            gross_margin=income.get("gross_margin"),
            net_margin=income.get("net_margin"),

            # 资产负债表
            total_assets=balance.get("total_assets"),
            total_liabilities=balance.get("total_liabilities"),
            total_equity=balance.get("total_equity"),
            accounts_receivable=balance.get("accounts_receivable"),
            inventory=balance.get("inventory"),
            cash_and_equivalents=balance.get("cash_and_equivalents"),
            short_term_debt=balance.get("short_term_debt"),
            long_term_debt=balance.get("long_term_debt"),

            # 现金流量表
            operating_cash_flow=cashflow.get("operating_cash_flow"),
            investing_cash_flow=cashflow.get("investing_cash_flow"),
            financing_cash_flow=cashflow.get("financing_cash_flow"),
            capital_expenditure=cashflow.get("capital_expenditure"),
            free_cash_flow=cashflow.get("free_cash_flow"),

            # 财务指标
            eps=metrics.get("eps"),
            roe=metrics.get("roe"),
            roa=metrics.get("roa"),
            debt_ratio=metrics.get("debt_ratio"),
            current_ratio=metrics.get("current_ratio"),
            total_shares=metrics.get("total_shares"),

            # 元数据
            source="report_api",
            extracted_at=cache_info.get("extracted_at"),
            from_cache=cache_info.get("from_cache", False)
        )

    def batch_get_financial_data(
        self,
        stock_codes: List[str],
        market: Market,
        year: int = None,
        delay: float = 1.0
    ) -> Dict[str, Optional[FinancialData]]:
        """批量获取财务数据

        Args:
            stock_codes: 股票代码列表
            market: 市场类型
            year: 报告年份
            delay: 请求间隔（秒）

        Returns:
            {stock_code: FinancialData} 字典
        """
        results = {}
        for i, code in enumerate(stock_codes):
            try:
                logger.info(f"[{i+1}/{len(stock_codes)}] 获取 {code} 财务数据...")
                data = self.get_financial_data(code, market, year)
                results[code] = data

                if i < len(stock_codes) - 1:
                    time.sleep(delay)
            except Exception as e:
                logger.error(f"获取 {code} 失败: {e}")
                results[code] = None

        return results


# 模块级别的单例客户端
_default_client: Optional[ReportAPIClient] = None


def get_report_client() -> ReportAPIClient:
    """获取默认的财报API客户端（单例）"""
    global _default_client
    if _default_client is None:
        _default_client = ReportAPIClient()
    return _default_client


def reset_report_client():
    """重置默认客户端"""
    global _default_client
    _default_client = None
