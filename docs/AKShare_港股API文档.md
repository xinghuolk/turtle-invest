# AKShare 港股数据API接口文档

**文档版本**: v1.0  
**更新日期**: 2025-12-07  
**数据来源**: AKShare (https://akshare.akfamily.xyz)  
**测试状态**: ✅ 已验证可用  

---

## 目录

1. [港股通成份股](#1-港股通成份股)
2. [实时行情数据](#2-实时行情数据)
3. [历史行情数据](#3-历史行情数据)
4. [财务指标](#4-财务指标)
5. [分红派息](#5-分红派息)
6. [证券资料](#6-证券资料)
7. [公司资料](#7-公司资料)
8. [行业对比](#8-行业对比)
9. [使用示例](#9-使用示例)

---

## 1. 港股通成份股

### 接口: `stock_hk_ggt_components_em()`

**功能描述**: 获取港股通成份股列表（沪港通+深港通）

**数据来源**: 东方财富  

**输入参数**: 无

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 序号 | int64 | 排序序号 |
| 代码 | object | 股票代码（5位数字，如00700） |
| 名称 | object | 股票名称 |
| 最新价 | float64 | 最新价格（港元） |
| 涨跌额 | float64 | 涨跌金额（港元） |
| 涨跌幅 | float64 | 涨跌幅度（%） |
| 今开 | float64 | 今日开盘价 |
| 最高 | float64 | 今日最高价 |
| 最低 | float64 | 今日最低价 |
| 昨收 | float64 | 昨日收盘价 |
| 成交量 | float64 | 成交量（股） |
| 成交额 | float64 | 成交金额（港元） |

**使用示例**:

```python
import akshare as ak

# 获取所有港股通成份股
df = ak.stock_hk_ggt_components_em()
print(f"港股通标的数量: {len(df)}")
print(df.head())

# 筛选腾讯控股
tencent = df[df['代码'] == '00700']
print(tencent)
```

**测试结果**: ✅ 558只港股通标的

**注意事项**:
- 该接口返回所有港股通标的（沪港通+深港通）
- 数据更新频率：实时
- 建议在交易时段调用以获取最新数据

---

## 2. 实时行情数据

### 接口: `stock_hk_spot_em()`

**功能描述**: 获取港股主板实时行情数据

**数据来源**: 东方财富

**输入参数**: 无

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 序号 | int64 | 排序序号 |
| 代码 | object | 股票代码 |
| 名称 | object | 股票名称 |
| 最新价 | float64 | 最新价格（港元） |
| 涨跌额 | float64 | 涨跌金额 |
| 涨跌幅 | float64 | 涨跌幅度（%） |
| 今开 | float64 | 今日开盘价 |
| 最高 | float64 | 今日最高价 |
| 最低 | float64 | 今日最低价 |
| 昨收 | float64 | 昨日收盘价 |
| 成交量 | float64 | 成交量（股） |
| 成交额 | float64 | 成交金额（港元） |
| 振幅 | float64 | 振幅（%） |
| 换手率 | float64 | 换手率（%） |
| 市盈率 | float64 | 市盈率（动态） |
| 量比 | float64 | 量比 |

**使用示例**:

```python
import akshare as ak

# 获取所有港股实时行情
df = ak.stock_hk_spot_em()
print(df.head(10))

# 查找特定股票
tencent = df[df['代码'] == '00700']
print(f"腾讯控股最新价: {tencent['最新价'].values[0]} 港元")
```

**注意事项**:
- 返回港股主板所有股票的实时行情
- 某些时段可能因网络原因导致连接不稳定
- 建议增加重试机制

---

## 3. 历史行情数据

### 接口: `stock_hk_daily(symbol, adjust="")`

**功能描述**: 获取指定港股的历史日K线数据

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例 |
|--------|------|------|------|------|
| symbol | str | 是 | 股票代码（5位数字） | "00700" |
| adjust | str | 否 | 复权类型：""不复权/"qfq"前复权/"hfq"后复权 | "" |

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| date | object | 交易日期 |
| open | float64 | 开盘价（港元） |
| high | float64 | 最高价（港元） |
| low | float64 | 最低价（港元） |
| close | float64 | 收盘价（港元） |
| volume | float64 | 成交量（股） |

**使用示例**:

```python
import akshare as ak

# 获取腾讯控股历史行情（不复权）
df = ak.stock_hk_daily(symbol="00700", adjust="")
print(f"数据条数: {len(df)}")
print(df.tail(10))  # 最近10个交易日

# 获取前复权数据
df_qfq = ak.stock_hk_daily(symbol="00700", adjust="qfq")
print(df_qfq.tail())

# 计算涨跌幅
df['pct_change'] = df['close'].pct_change() * 100
print(df[['date', 'close', 'pct_change']].tail(10))
```

**测试结果**: 
- ✅ 腾讯控股(00700): 5,283条历史数据
- ✅ 中国移动(00941): 6,766条历史数据
- ✅ 友邦保险(01299): 3,722条历史数据

**注意事项**:
- 该接口返回从上市日期至今的所有历史数据
- 数据更新：每日收盘后更新
- 复权数据适用于计算真实收益率

---

## 4. 财务指标

### 接口: `stock_hk_financial_indicator_em(symbol)`

**功能描述**: 获取港股公司最新财务指标

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例 |
|--------|------|------|------|------|
| symbol | str | 是 | 股票代码（5位数字） | "00700" |

**输出参数**:

| 字段名 | 类型 | 描述 | 单位 |
|--------|------|------|------|
| 基本每股收益(元) | float64 | 基本每股收益(EPS) | 元 |
| 每股净资产(元) | float64 | 每股净资产(BPS) | 元 |
| 法定股本(股) | float64 | 法定股本 | 股 |
| 每手股 | int64 | 每手股数 | 股 |
| 每股股息TTM(港元) | float64 | 每股股息(滚动12个月) | 港元 |
| 派息比率(%) | float64 | 派息比率 | % |
| 已发行股本(股) | float64 | 已发行股本 | 股 |
| 已发行股本-H股(股) | float64 | H股已发行股本 | 股 |
| 每股经营现金流(元) | float64 | 每股经营现金流 | 元 |
| 股息率TTM(%) | float64 | 股息率(滚动12个月) | % |
| 总市值(港元) | float64 | 总市值 | 港元 |
| 港股市值(港元) | float64 | 港股市值 | 港元 |
| 营业总收入 | float64 | 营业总收入 | 元 |
| 营业总收入滚动环比增长(%) | float64 | 收入环比增长率 | % |
| 销售净利率(%) | float64 | 销售净利率 | % |
| 净利润 | float64 | 净利润 | 元 |
| 净利润滚动环比增长(%) | float64 | 净利润环比增长率 | % |
| 股东权益回报率(%) | float64 | ROE | % |
| 市盈率 | float64 | 市盈率(PE) | 倍 |
| 市净率 | float64 | 市净率(PB) | 倍 |
| 总资产回报率(%) | float64 | ROA | % |

**使用示例**:

```python
import akshare as ak

# 获取腾讯控股财务指标
df = ak.stock_hk_financial_indicator_em(symbol="00700")
print(df.T)  # 转置显示

# 提取关键指标
print(f"ROE: {df['股东权益回报率(%)'].values[0]}%")
print(f"市盈率: {df['市盈率'].values[0]}")
print(f"股息率: {df['股息率TTM(%)'].values[0]}%")
print(f"派息比率: {df['派息比率(%)'].values[0]}%")
```

**测试结果**: 
- ✅ 腾讯控股: ROE 15.53%, PE 23.87, 股息率 0.74%
- ✅ 中国移动: 完整21项财务指标
- ✅ 友邦保险: 完整21项财务指标

**注意事项**:
- 返回单行DataFrame，包含21个关键财务指标
- 数据基于最近一期财报（通常滞后1-2个季度）
- TTM表示滚动12个月数据

---

### 接口: `stock_financial_hk_report_em(stock, symbol)`

**功能描述**: 获取港股公司完整财务报表数据（利润表、资产负债表、现金流量表），支持多年历史数据

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 可选值 |
|--------|------|------|------|--------|
| stock | str | 是 | 股票代码（5位数字） | "00700" |
| symbol | str | 是 | 报表类型 | "利润表"/"资产负债表"/"现金流量表" |

**输出参数**（长表格式，每行一个指标项）:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| SECUCODE | object | 证券代码 |
| SECURITY_CODE | object | 股票代码 |
| SECURITY_NAME_ABBR | object | 股票简称 |
| REPORT_DATE | object | 报告期 (YYYY-MM-DD) |
| FISCAL_YEAR | object | 财政年度 |
| STD_ITEM_CODE | object | 指标代码 |
| STD_ITEM_NAME | object | 指标名称 |
| AMOUNT | float64 | 金额（元） |

**资产负债表关键指标 (STD_ITEM_NAME)**:

| 指标名称 | 用途 |
|---------|------|
| 现金及等价物 | 现金储备计算 |
| 短期存款 | 现金储备计算 |
| 受限制存款及现金 | 受限现金 |
| 短期贷款 | 有息负债计算 |
| 长期贷款 | 有息负债计算 |
| 融资租赁负债(流动) | 有息负债计算 |
| 融资租赁负债(非流动) | 有息负债计算 |
| 总资产 | 资产总额 |
| 总负债 | 负债总额 |
| 净资产 | 股东权益 |

**现金流量表关键指标 (STD_ITEM_NAME)**:

| 指标名称 | 用途 |
|---------|------|
| 经营业务现金净额 | CFO (经营现金流) |
| 购建固定资产 | CapEx (资本支出) |
| 购建无形资产及其他资产 | CapEx补充 |
| 利息支出 | 财务费用 |
| 已付利息(融资) | 利息支出 |
| 已付股息(融资) | 分红支出 |
| 投资业务现金净额 | 投资现金流 |
| 融资业务现金净额 | 融资现金流 |

**利润表关键指标 (STD_ITEM_NAME)**:

| 指标名称 | 用途 |
|---------|------|
| 营业总收入 | 营业收入 |
| 归属股东溢利 | 归母净利润 |
| 利息收入 | 利息收入 |
| 利息支出 | 利息支出 |

**使用示例**:

```python
import akshare as ak
import pandas as pd

# 1. 获取资产负债表
balance_df = ak.stock_financial_hk_report_em(stock="00700", symbol="资产负债表")
print(f"资产负债表记录数: {len(balance_df)}")

# 2. 提取特定指标（长表转宽表）
def extract_item(df, item_name, latest_only=True):
    """提取指定指标的数据"""
    item_df = df[df['STD_ITEM_NAME'] == item_name][['REPORT_DATE', 'AMOUNT']].copy()
    item_df = item_df.sort_values('REPORT_DATE', ascending=False)
    if latest_only:
        return item_df.iloc[0]['AMOUNT'] if len(item_df) > 0 else None
    return item_df

# 获取最新现金数据
cash = extract_item(balance_df, '现金及等价物')
short_deposit = extract_item(balance_df, '短期存款')
short_loan = extract_item(balance_df, '短期贷款')
long_loan = extract_item(balance_df, '长期贷款')

print(f"现金及等价物: {cash/1e8:.2f}亿")
print(f"短期存款: {short_deposit/1e8:.2f}亿")
print(f"短期贷款: {short_loan/1e8:.2f}亿")
print(f"长期贷款: {long_loan/1e8:.2f}亿")

# 3. 计算现金储备和有息负债
total_cash = (cash or 0) + (short_deposit or 0)
interest_bearing_debt = (short_loan or 0) + (long_loan or 0)
cash_reserve = total_cash - interest_bearing_debt
print(f"\n总现金: {total_cash/1e8:.2f}亿")
print(f"有息负债: {interest_bearing_debt/1e8:.2f}亿")
print(f"现金储备: {cash_reserve/1e8:.2f}亿")

# 4. 获取现金流量表计算RCF
cf_df = ak.stock_financial_hk_report_em(stock="00700", symbol="现金流量表")
cfo = extract_item(cf_df, '经营业务现金净额')
capex = extract_item(cf_df, '购建固定资产')
interest_paid = extract_item(cf_df, '已付利息(融资)')

rcf = (cfo or 0) - abs(capex or 0) - abs(interest_paid or 0)
print(f"\nCFO: {cfo/1e8:.2f}亿")
print(f"CapEx: {capex/1e8:.2f}亿")
print(f"RCF (真实可支配现金流): {rcf/1e8:.2f}亿")
```

**测试结果**:
- ✅ 腾讯控股: 资产负债表1069条记录，24期历史数据
- ✅ 现金及等价物: 1325亿 (2024)
- ✅ 短期贷款: 529亿, 长期贷款: 1465亿 (2024)
- ✅ 经营现金流: 2585亿 (2024)

**注意事项**:
- 数据为长表格式，每行一个指标项，需要按STD_ITEM_NAME筛选
- 金额单位为"元"，需除以1e8转换为"亿元"
- 包含约24期历史数据（5年+）
- 该接口弥补了`stock_hk_financial_indicator_em`只能获取最新一期摘要数据的不足
- 推荐用于健康度计算所需的现金、负债、现金流等详细数据

---

## 5. 分红派息

### 接口: `stock_hk_dividend_payout_em(symbol)`

**功能描述**: 获取港股公司历史分红派息记录

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例 |
|--------|------|------|------|------|
| symbol | str | 是 | 股票代码（5位数字） | "00700" |

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 最新公告日期 | object | 分红公告日期 |
| 财政年度 | int64 | 对应财政年度 |
| 分红方案 | object | 分红方案详情 |
| 分配类型 | object | 年度分配/中期分配/特别分配 |
| 除净日 | object | 除权除息日 |
| 截至过户日 | object | 股权登记日 |
| 发放日 | object | 派息发放日 |

**使用示例**:

```python
import akshare as ak

# 获取腾讯控股分红记录
df = ak.stock_hk_dividend_payout_em(symbol="00700")
print(f"历史分红次数: {len(df)}")
print(df.head(10))

# 计算总分红
import re
total_dividend = 0
for idx, row in df.iterrows():
    方案 = row['分红方案']
    if '每股派' in 方案:
        # 提取分红金额
        match = re.search(r'每股派港币([\d.]+)元', 方案)
        if match:
            amount = float(match.group(1))
            total_dividend += amount
            print(f"{row['财政年度']}年: {amount}港元")

print(f"累计每股分红: {total_dividend}港元")
```

**测试结果**:
- ✅ 腾讯控股: 26条分红记录
- ✅ 中国移动: 50条分红记录
- ✅ 香港交易所: 52条分红记录

**注意事项**:
- 返回该公司上市以来所有分红记录
- 包括年度分红、中期分红和特别分红
- 分红方案字段为文本，需要解析提取具体金额

---

## 6. 证券资料

### 接口: `stock_hk_security_profile_em(symbol)`

**功能描述**: 获取港股证券基本资料

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例 |
|--------|------|------|------|------|
| symbol | str | 是 | 股票代码（5位数字） | "00700" |

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 证券代码 | object | 股票代码（含交易所后缀） |
| 证券简称 | object | 证券简称 |
| 上市日期 | object | 上市日期 |
| 证券类型 | object | 证券类型（H股/非H股） |
| 发行价 | float64 | IPO发行价格（港元） |
| 发行量(股) | int64 | IPO发行股数 |
| 每手股数 | int64 | 每手交易股数 |
| 每股面值 | object | 股票面值 |
| 交易所 | object | 上市交易所 |
| 板块 | object | 主板/创业板 |
| 年结日 | object | 财政年度结束日 |
| ISIN（国际证券识别编码） | object | ISIN代码 |
| 是否沪港通标的 | object | 是/否 |
| 是否深港通标的 | object | 是/否 |

**使用示例**:

```python
import akshare as ak

# 获取腾讯控股证券资料
df = ak.stock_hk_security_profile_em(symbol="00700")
print(df.T)  # 转置显示

# 判断是否港股通标的
is_hgt = df['是否沪港通标的'].values[0]
is_sgt = df['是否深港通标的'].values[0]
print(f"沪港通: {is_hgt}, 深港通: {is_sgt}")
```

**测试结果**: ✅ 已验证可用

---

## 7. 公司资料

### 接口: `stock_hk_company_profile_em(symbol)`

**功能描述**: 获取港股公司详细资料

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例 |
|--------|------|------|------|------|
| symbol | str | 是 | 股票代码（5位数字） | "00700" |

**输出参数**:

返回包含以下信息的DataFrame：
- 公司名称、英文名称
- 注册地、注册地址
- 公司成立日期
- 所属行业
- 董事长、公司秘书
- 员工人数
- 办公地址、公司网址
- E-MAIL、联系电话、传真
- 年结日、核数师
- 公司介绍

**使用示例**:

```python
import akshare as ak

# 获取腾讯控股公司资料
df = ak.stock_hk_company_profile_em(symbol="00700")
print(df)

# 提取公司简介
if '公司介绍' in df.columns:
    print(df['公司介绍'].values[0])
```

**测试结果**: ✅ 已验证可用

---

## 8. 行业对比

### 8.1 成长性对比

**接口**: `stock_hk_growth_comparison_em(symbol)`

**功能描述**: 获取港股公司成长性行业对比数据

**输入参数**:
- `symbol`: 股票代码（5位数字）

**输出参数**: 包含营收增长率、净利润增长率等成长性指标的行业对比

### 8.2 估值对比

**接口**: `stock_hk_valuation_comparison_em(symbol)`

**功能描述**: 获取港股公司估值行业对比数据

**输入参数**:
- `symbol`: 股票代码（5位数字）

**输出参数**: 包含PE、PB、PS等估值指标的行业对比

### 8.3 规模对比

**接口**: `stock_hk_scale_comparison_em(symbol)`

**功能描述**: 获取港股公司规模行业对比数据

**输入参数**:
- `symbol`: 股票代码（5位数字）

**输出参数**: 包含总资产、营业收入、员工人数等规模指标的行业对比

**使用示例**:

```python
import akshare as ak

# 获取腾讯控股的行业对比数据
symbol = "00700"

# 成长性对比
growth_df = ak.stock_hk_growth_comparison_em(symbol=symbol)
print("成长性对比:")
print(growth_df)

# 估值对比
valuation_df = ak.stock_hk_valuation_comparison_em(symbol=symbol)
print("\n估值对比:")
print(valuation_df)

# 规模对比
scale_df = ak.stock_hk_scale_comparison_em(symbol=symbol)
print("\n规模对比:")
print(scale_df)
```

---

## 9. 使用示例

### 9.1 批量获取港股通标的财务数据

```python
import akshare as ak
import pandas as pd
import time

# 1. 获取港股通成份股列表
components = ak.stock_hk_ggt_components_em()
print(f"港股通标的总数: {len(components)}")

# 2. 选择前10只股票批量获取数据
sample_stocks = components.head(10)

results = []
for idx, row in sample_stocks.iterrows():
    code = row['代码']
    name = row['名称']
    
    try:
        # 获取财务指标
        financial = ak.stock_hk_financial_indicator_em(symbol=code)
        
        # 获取分红数据
        dividend = ak.stock_hk_dividend_payout_em(symbol=code)
        
        results.append({
            '代码': code,
            '名称': name,
            'ROE': financial['股东权益回报率(%)'].values[0],
            '市盈率': financial['市盈率'].values[0],
            '股息率': financial['股息率TTM(%)'].values[0],
            '分红次数': len(dividend)
        })
        
        print(f"✅ {code} {name} 数据获取成功")
        time.sleep(0.5)  # 避免请求过快
        
    except Exception as e:
        print(f"❌ {code} {name} 数据获取失败: {e}")

# 3. 转换为DataFrame
result_df = pd.DataFrame(results)
print("\n批量数据汇总:")
print(result_df)

# 4. 按ROE排序
result_df_sorted = result_df.sort_values('ROE', ascending=False)
print("\nROE排名:")
print(result_df_sorted)
```

### 9.2 单股深度分析

```python
import akshare as ak
import pandas as pd

def analyze_hk_stock(symbol, name=None):
    """
    港股单股深度分析
    
    Parameters:
    -----------
    symbol : str
        股票代码（5位数字）
    name : str, optional
        股票名称
    
    Returns:
    --------
    dict : 包含完整分析数据的字典
    """
    
    print(f"\n{'='*60}")
    print(f"港股分析报告: {symbol} {name if name else ''}")
    print(f"{'='*60}\n")
    
    analysis = {}
    
    # 1. 基本信息
    try:
        security = ak.stock_hk_security_profile_em(symbol=symbol)
        analysis['security'] = security
        print(f"【证券资料】")
        print(f"  上市日期: {security['上市日期'].values[0]}")
        print(f"  每手股数: {security['每手股数'].values[0]}")
        print(f"  沪港通: {security['是否沪港通标的'].values[0]}")
        print(f"  深港通: {security['是否深港通标的'].values[0]}")
    except Exception as e:
        print(f"❌ 证券资料获取失败: {e}")
    
    # 2. 财务指标
    try:
        financial = ak.stock_hk_financial_indicator_em(symbol=symbol)
        analysis['financial'] = financial
        print(f"\n【核心财务指标】")
        print(f"  基本每股收益: {financial['基本每股收益(元)'].values[0]:.2f} 元")
        print(f"  每股净资产: {financial['每股净资产(元)'].values[0]:.2f} 元")
        print(f"  ROE: {financial['股东权益回报率(%)'].values[0]:.2f}%")
        print(f"  ROA: {financial['总资产回报率(%)'].values[0]:.2f}%")
        print(f"  销售净利率: {financial['销售净利率(%)'].values[0]:.2f}%")
        print(f"  市盈率: {financial['市盈率'].values[0]:.2f}")
        print(f"  市净率: {financial['市净率'].values[0]:.2f}")
    except Exception as e:
        print(f"❌ 财务指标获取失败: {e}")
    
    # 3. 分红情况
    try:
        dividend = ak.stock_hk_dividend_payout_em(symbol=symbol)
        analysis['dividend'] = dividend
        print(f"\n【分红派息】")
        print(f"  历史分红次数: {len(dividend)}")
        print(f"  股息率TTM: {financial['股息率TTM(%)'].values[0]:.2f}%")
        print(f"  派息比率: {financial['派息比率(%)'].values[0]:.2f}%")
        print(f"\n  近期分红记录:")
        print(dividend.head(5)[['财政年度', '分红方案', '除净日']])
    except Exception as e:
        print(f"❌ 分红数据获取失败: {e}")
    
    # 4. 历史行情
    try:
        daily = ak.stock_hk_daily(symbol=symbol, adjust="")
        analysis['daily'] = daily
        print(f"\n【行情数据】")
        print(f"  历史数据条数: {len(daily)}")
        latest = daily.tail(1)
        print(f"  最新收盘价: {latest['close'].values[0]:.2f} 港元")
        print(f"  最近交易日: {latest['date'].values[0]}")
        
        # 计算涨跌幅
        daily['pct_change'] = daily['close'].pct_change() * 100
        ytd_return = ((daily['close'].iloc[-1] / daily['close'].iloc[0]) - 1) * 100
        print(f"  年初至今涨跌: {ytd_return:.2f}%")
    except Exception as e:
        print(f"❌ 行情数据获取失败: {e}")
    
    print(f"\n{'='*60}\n")
    
    return analysis

# 使用示例
if __name__ == "__main__":
    # 分析腾讯控股
    tencent = analyze_hk_stock("00700", "腾讯控股")
    
    # 分析多只港股
    stocks = [
        ("00700", "腾讯控股"),
        ("00941", "中国移动"),
        ("01299", "友邦保险")
    ]
    
    for code, name in stocks:
        analyze_hk_stock(code, name)
```

### 9.3 数据导出到CSV

```python
import akshare as ak
import pandas as pd
from datetime import datetime

def export_hk_stock_data(symbol, output_dir="./data"):
    """
    导出港股数据到CSV文件
    
    Parameters:
    -----------
    symbol : str
        股票代码
    output_dir : str
        输出目录
    """
    import os
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d")
    
    # 1. 导出历史行情
    try:
        daily = ak.stock_hk_daily(symbol=symbol, adjust="qfq")
        filename = f"{output_dir}/{symbol}_daily_{timestamp}.csv"
        daily.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"✅ 历史行情已导出: {filename}")
    except Exception as e:
        print(f"❌ 历史行情导出失败: {e}")
    
    # 2. 导出财务指标
    try:
        financial = ak.stock_hk_financial_indicator_em(symbol=symbol)
        filename = f"{output_dir}/{symbol}_financial_{timestamp}.csv"
        financial.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"✅ 财务指标已导出: {filename}")
    except Exception as e:
        print(f"❌ 财务指标导出失败: {e}")
    
    # 3. 导出分红记录
    try:
        dividend = ak.stock_hk_dividend_payout_em(symbol=symbol)
        filename = f"{output_dir}/{symbol}_dividend_{timestamp}.csv"
        dividend.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"✅ 分红记录已导出: {filename}")
    except Exception as e:
        print(f"❌ 分红记录导出失败: {e}")

# 使用示例
export_hk_stock_data("00700", output_dir="./data/hk_stocks")
```

---

## 10. 注意事项

### 10.1 数据更新频率

| 数据类型 | 更新频率 | 延迟 |
|---------|---------|------|
| 实时行情 | 实时 | <1秒 |
| 历史行情 | 每日 | 收盘后15-30分钟 |
| 财务指标 | 季度 | 财报发布后1-2天 |
| 分红数据 | 实时 | 公告发布后即时更新 |

### 10.2 接口调用限制

- 建议添加请求间隔（0.5-1秒），避免请求过快被限流
- 批量请求时建议分批处理，每批不超过50只股票
- 网络异常时建议添加重试机制（最多3次）

### 10.3 数据质量

- 财务数据来源于公司财报，存在1-2个季度的滞后
- 分红数据基于公司公告，注意区分公告日和除净日
- 行情数据建议使用前复权进行收益率计算
- 某些小市值股票可能存在数据缺失

### 10.4 错误处理建议

```python
import time
from functools import wraps

def retry_on_error(max_retries=3, delay=1):
    """
    装饰器：失败自动重试
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise
                    print(f"⚠️ 第{attempt+1}次尝试失败: {e}, {delay}秒后重试...")
                    time.sleep(delay)
        return wrapper
    return decorator

# 使用示例
@retry_on_error(max_retries=3, delay=2)
def get_hk_financial(symbol):
    return ak.stock_hk_financial_indicator_em(symbol=symbol)
```

---

## 11. 常见问题

### Q1: 港股代码格式是什么？
**A**: 港股代码为5位数字，如腾讯控股是"00700"（前面的0不能省略）

### Q2: 如何判断一只港股是否为港股通标的？
**A**: 使用`stock_hk_security_profile_em()`接口，查看"是否沪港通标的"和"是否深港通标的"字段

### Q3: 财务数据滞后多久？
**A**: 通常滞后1-2个季度，基于公司最新发布的财报

### Q4: 如何获取实时价格？
**A**: 使用`stock_hk_spot_em()`获取实时行情数据

### Q5: 分红数据中的"特别分配"是什么？
**A**: 除常规年度/中期分红外的额外分红，可能是现金分红或股份分红

---

## 12. 更新日志

### v1.0 (2025-12-07)
- ✅ 初始版本创建
- ✅ 验证所有核心接口可用性
- ✅ 添加完整使用示例
- ✅ 测试558只港股通标的

---

## 13. 相关资源

- **AKShare官方文档**: https://akshare.akfamily.xyz
- **港股数据章节**: https://akshare.akfamily.xyz/data/stock/stock.html#id82
- **GitHub仓库**: https://github.com/akfamily/akshare
- **问题反馈**: https://github.com/akfamily/akshare/issues

---

**文档维护**: 开发团队  
**测试环境**: Python 3.8+, AKShare 1.14.0+  
**最后测试日期**: 2025-12-07

