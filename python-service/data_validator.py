"""
数据校验器

用于交叉验证akshare和财报API提取的数据准确性。

使用示例:
    validator = DataValidator()
    report = validator.validate(akshare_data, report_api_data, "600519")
    if report.has_issues:
        validator.save_report(report)
"""

import os
import json
import logging
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class FieldComparison:
    """单个字段的对比结果"""
    field_name: str
    akshare_value: Optional[float]
    report_api_value: Optional[float]
    difference: Optional[float] = None      # 绝对差异
    difference_pct: Optional[float] = None  # 百分比差异
    tolerance: float = 0.05                 # 容差
    passed: bool = True                     # 是否通过
    note: str = ""                          # 备注


@dataclass
class ValidationReport:
    """校验报告"""
    stock_code: str
    report_year: int
    validated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    # 统计
    total_fields: int = 0
    matched_fields: int = 0      # 两个源都有值
    passed_fields: int = 0       # 通过校验
    failed_fields: int = 0       # 未通过校验
    missing_akshare: int = 0     # akshare缺失
    missing_report_api: int = 0  # report_api缺失

    # 详细对比
    comparisons: List[FieldComparison] = field(default_factory=list)

    # 汇总
    has_issues: bool = False
    summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于JSON序列化）"""
        return {
            "stock_code": self.stock_code,
            "report_year": self.report_year,
            "validated_at": self.validated_at,
            "statistics": {
                "total_fields": self.total_fields,
                "matched_fields": self.matched_fields,
                "passed_fields": self.passed_fields,
                "failed_fields": self.failed_fields,
                "missing_akshare": self.missing_akshare,
                "missing_report_api": self.missing_report_api
            },
            "comparisons": [asdict(c) for c in self.comparisons],
            "has_issues": self.has_issues,
            "summary": self.summary
        }


class DataValidator:
    """数据校验器

    比较akshare和财报API提取的财务数据，检测差异并生成报告。

    Attributes:
        tolerances: 各字段容差配置
        report_dir: 校验报告保存目录
    """

    # 字段容差配置（百分比）
    # 核心财务数据要求更严格的容差
    DEFAULT_TOLERANCES = {
        # 核心指标 - 1%容差
        "revenue": 0.01,
        "total_assets": 0.01,
        "total_liabilities": 0.01,
        "total_equity": 0.01,

        # 利润指标 - 2%容差（利润表项目波动较大）
        "net_profit": 0.02,
        "net_profit_deducted": 0.02,
        "gross_profit": 0.02,
        "operating_profit": 0.02,

        # 现金流 - 3%容差
        "operating_cash_flow": 0.03,
        "investing_cash_flow": 0.03,
        "financing_cash_flow": 0.03,
        "free_cash_flow": 0.03,

        # 其他项目 - 5%默认容差
        "default": 0.05
    }

    # 需要校验的字段列表
    VALIDATION_FIELDS = [
        # 利润表
        "revenue",
        "net_profit",
        "net_profit_deducted",
        "rd_expense",

        # 资产负债表
        "total_assets",
        "total_liabilities",
        "total_equity",
        "accounts_receivable",
        "inventory",
        "cash_and_equivalents",

        # 现金流量表
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "free_cash_flow",

        # 财务指标
        "eps",
        "roe",
    ]

    def __init__(
        self,
        tolerances: Dict[str, float] = None,
        report_dir: str = None
    ):
        self.tolerances = {**self.DEFAULT_TOLERANCES}
        if tolerances:
            self.tolerances.update(tolerances)

        self.report_dir = report_dir or os.path.join(
            os.path.dirname(__file__),
            "validation_reports"
        )

    def get_tolerance(self, field_name: str) -> float:
        """获取字段的容差配置"""
        return self.tolerances.get(field_name, self.tolerances["default"])

    def validate(
        self,
        akshare_data: Dict[str, Any],
        report_api_data: Dict[str, Any],
        stock_code: str,
        report_year: int = None
    ) -> ValidationReport:
        """执行数据校验

        Args:
            akshare_data: akshare获取的数据（字典格式）
            report_api_data: 财报API提取的数据（字典格式）
            stock_code: 股票代码
            report_year: 报告年份

        Returns:
            ValidationReport 校验报告
        """
        report = ValidationReport(
            stock_code=stock_code,
            report_year=report_year or datetime.now().year
        )

        comparisons = []

        for field_name in self.VALIDATION_FIELDS:
            comparison = self._compare_field(
                field_name,
                akshare_data.get(field_name),
                report_api_data.get(field_name)
            )
            comparisons.append(comparison)

            report.total_fields += 1

            if comparison.akshare_value is None and comparison.report_api_value is None:
                # 两个源都没有数据
                pass
            elif comparison.akshare_value is None:
                report.missing_akshare += 1
            elif comparison.report_api_value is None:
                report.missing_report_api += 1
            else:
                # 两个源都有数据
                report.matched_fields += 1
                if comparison.passed:
                    report.passed_fields += 1
                else:
                    report.failed_fields += 1

        report.comparisons = comparisons
        report.has_issues = report.failed_fields > 0
        report.summary = self._generate_summary(report)

        return report

    def _compare_field(
        self,
        field_name: str,
        akshare_value: Any,
        report_api_value: Any
    ) -> FieldComparison:
        """比较单个字段"""
        comparison = FieldComparison(
            field_name=field_name,
            akshare_value=self._to_float(akshare_value),
            report_api_value=self._to_float(report_api_value),
            tolerance=self.get_tolerance(field_name)
        )

        ak_val = comparison.akshare_value
        api_val = comparison.report_api_value

        # 两个都为空：通过
        if ak_val is None and api_val is None:
            comparison.passed = True
            comparison.note = "两个数据源均无数据"
            return comparison

        # 只有一个为空：视情况处理
        if ak_val is None:
            comparison.passed = True  # akshare缺失不算失败
            comparison.note = "akshare无数据"
            return comparison

        if api_val is None:
            comparison.passed = True  # report_api缺失不算失败
            comparison.note = "财报API无数据"
            return comparison

        # 计算差异
        comparison.difference = abs(ak_val - api_val)

        # 计算百分比差异（以akshare为基准）
        if ak_val != 0:
            comparison.difference_pct = comparison.difference / abs(ak_val)
        elif api_val != 0:
            comparison.difference_pct = comparison.difference / abs(api_val)
        else:
            comparison.difference_pct = 0  # 两个都是0

        # 判断是否通过
        comparison.passed = comparison.difference_pct <= comparison.tolerance

        if not comparison.passed:
            comparison.note = f"差异 {comparison.difference_pct*100:.2f}% 超过容差 {comparison.tolerance*100:.1f}%"
        else:
            comparison.note = f"差异 {comparison.difference_pct*100:.2f}% 在容差内"

        return comparison

    def _to_float(self, value: Any) -> Optional[float]:
        """安全转换为浮点数"""
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    def _generate_summary(self, report: ValidationReport) -> str:
        """生成校验摘要"""
        lines = [f"{report.stock_code} {report.report_year}年报数据校验:"]

        if report.matched_fields == 0:
            lines.append("  无可对比数据")
        else:
            lines.append(f"  可对比字段: {report.matched_fields}/{report.total_fields}")
            lines.append(f"  通过: {report.passed_fields}, 未通过: {report.failed_fields}")

        if report.missing_akshare > 0:
            lines.append(f"  akshare缺失: {report.missing_akshare}项")
        if report.missing_report_api > 0:
            lines.append(f"  财报API缺失: {report.missing_report_api}项")

        if report.failed_fields > 0:
            lines.append("  差异字段:")
            for comp in report.comparisons:
                if not comp.passed and comp.akshare_value is not None and comp.report_api_value is not None:
                    lines.append(f"    - {comp.field_name}: akshare={comp.akshare_value:,.2f}, "
                                f"API={comp.report_api_value:,.2f} ({comp.note})")

        return "\n".join(lines)

    def log_report(self, report: ValidationReport):
        """输出校验报告到日志"""
        if report.has_issues:
            logger.warning(report.summary)
        else:
            logger.info(report.summary)

    def save_report(self, report: ValidationReport) -> str:
        """保存校验报告到JSON文件

        Args:
            report: 校验报告

        Returns:
            保存的文件路径
        """
        # 确保目录存在
        os.makedirs(self.report_dir, exist_ok=True)

        # 生成文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{report.stock_code}_{report.report_year}_{timestamp}.json"
        filepath = os.path.join(self.report_dir, filename)

        # 写入JSON
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report.to_dict(), f, ensure_ascii=False, indent=2)

        logger.info(f"校验报告已保存: {filepath}")
        return filepath

    def batch_validate(
        self,
        data_pairs: List[Dict[str, Any]]
    ) -> List[ValidationReport]:
        """批量校验

        Args:
            data_pairs: 数据对列表，每项包含:
                - stock_code: 股票代码
                - report_year: 报告年份
                - akshare_data: akshare数据
                - report_api_data: 财报API数据

        Returns:
            校验报告列表
        """
        reports = []
        for pair in data_pairs:
            report = self.validate(
                akshare_data=pair.get("akshare_data", {}),
                report_api_data=pair.get("report_api_data", {}),
                stock_code=pair["stock_code"],
                report_year=pair.get("report_year")
            )
            reports.append(report)
            self.log_report(report)

        return reports


# 模块级别单例
_default_validator: Optional[DataValidator] = None


def get_validator() -> DataValidator:
    """获取默认校验器（单例）"""
    global _default_validator
    if _default_validator is None:
        _default_validator = DataValidator()
    return _default_validator


def reset_validator():
    """重置默认校验器"""
    global _default_validator
    _default_validator = None
