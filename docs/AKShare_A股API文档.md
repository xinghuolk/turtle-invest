# AKShare A股数据API接口文档

**文档版本**: v1.0  
**更新日期**: 2025-12-07  
**数据来源**: AKShare (https://akshare.akfamily.xyz)  
**适用范围**: 本文档用于"龟龟投资-穿透回报率股票筛选系统"项目  

---

## 目录

1. [股票列表](#1-股票列表)
2. [历史行情数据](#2-历史行情数据)
3. [财务报表数据](#3-财务报表数据)
4. [分红数据](#4-分红数据)
5. [实时行情](#5-实时行情)
6. [使用示例](#6-使用示例)

---

## 1. 股票列表

### 接口: `stock_info_a_code_name()`

**功能描述**: 获取A股所有股票的代码和名称列表

**数据来源**: AKShare内置数据

**输入参数**: 无

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| code | object | 股票代码（6位数字） |
| name | object | 股票名称 |

**使用示例**:

```python
import akshare as ak

# 获取所有A股列表
df = ak.stock_info_a_code_name()
print(f"A股总数: {len(df)}")
print(df.head(10))

# 查找特定股票
icbc = df[df['name'] == '工商银行']
print(f"工商银行代码: {icbc['code'].values[0]}")

# 筛选特定股票
target_stocks = ['601398', '600900', '600887']
selected = df[df['code'].isin(target_stocks)]
print(selected)
```

**数据示例**:

```
    code  name
0  000001  平安银行
1  000002  万科A
2  000004  国华网安
3  000005  ST星源
4  000006  深振业A
```

**注意事项**:
- 该接口返回所有A股（沪深两市+北交所）
- 包括主板、创业板、科创板、北交所
- 不包括已退市股票

---

## 2. 历史行情数据

### 接口: `stock_zh_a_hist(symbol, period, start_date, end_date, adjust)`

**功能描述**: 获取A股历史行情数据

**数据来源**: 东方财富

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例/可选值 |
|--------|------|------|------|------------|
| symbol | str | 是 | 股票代码（6位数字） | "601398" |
| period | str | 否 | K线周期 | "daily"/"weekly"/"monthly" |
| start_date | str | 否 | 开始日期 | "20200101" |
| end_date | str | 否 | 结束日期 | "20241231" |
| adjust | str | 否 | 复权类型 | ""/"qfq"/"hfq" |

**复权类型说明**:
- `""` (空字符串): 不复权
- `"qfq"`: 前复权（推荐用于计算收益率）
- `"hfq"`: 后复权

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 日期 | object | 交易日期 |
| 开盘 | float64 | 开盘价（元） |
| 收盘 | float64 | 收盘价（元） |
| 最高 | float64 | 最高价（元） |
| 最低 | float64 | 最低价（元） |
| 成交量 | float64 | 成交量（手） |
| 成交额 | float64 | 成交额（元） |
| 振幅 | float64 | 振幅（%） |
| 涨跌幅 | float64 | 涨跌幅（%） |
| 涨跌额 | float64 | 涨跌额（元） |
| 换手率 | float64 | 换手率（%） |

**使用示例**:

```python
import akshare as ak
import pandas as pd

# 1. 获取工商银行近3年日K线数据（前复权）
df = ak.stock_zh_a_hist(
    symbol="601398",
    period="daily",
    start_date="20220101",
    end_date="20241231",
    adjust="qfq"
)
print(df.tail(10))

# 2. 计算年化收益率
start_price = df.iloc[0]['收盘']
end_price = df.iloc[-1]['收盘']
years = (pd.to_datetime(df.iloc[-1]['日期']) - pd.to_datetime(df.iloc[0]['日期'])).days / 365.25
annual_return = ((end_price / start_price) ** (1/years) - 1) * 100
print(f"年化收益率: {annual_return:.2f}%")

# 3. 计算移动平均线
df['MA5'] = df['收盘'].rolling(window=5).mean()
df['MA20'] = df['收盘'].rolling(window=20).mean()

# 4. 获取周K线
weekly_df = ak.stock_zh_a_hist(
    symbol="601398",
    period="weekly",
    start_date="20220101",
    end_date="20241231",
    adjust="qfq"
)
print(f"周K线数据: {len(weekly_df)}条")
```

**注意事项**:
- 建议使用前复权数据进行收益率计算
- 成交量单位为"手"（1手=100股）
- 数据更新时间：每日收盘后15-30分钟

---

## 3. 财务报表数据

### 接口: `stock_financial_report_sina(stock, symbol)`

**功能描述**: 获取A股财务报表数据（利润表、现金流量表、资产负债表）

**数据来源**: 新浪财经

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 可选值 |
|--------|------|------|------|--------|
| stock | str | 是 | 股票代码（6位数字） | "601398" |
| symbol | str | 是 | 报表类型 | "利润表"/"现金流量表"/"资产负债表" |

**输出参数**（利润表）:

| 字段名 | 类型 | 描述 | 单位 |
|--------|------|------|------|
| 报告日期 | object | 财报日期 | YYYY-MM-DD |
| 营业总收入 | float64 | 营业总收入 | 万元 |
| 营业收入 | float64 | 营业收入 | 万元 |
| 营业成本 | float64 | 营业成本 | 万元 |
| 营业利润 | float64 | 营业利润 | 万元 |
| 利润总额 | float64 | 利润总额 | 万元 |
| 净利润 | float64 | 净利润 | 万元 |
| 归属于母公司股东的净利润 | float64 | 归母净利润 | 万元 |

**输出参数**（现金流量表）:

| 字段名 | 类型 | 描述 | 单位 |
|--------|------|------|------|
| 报告日期 | object | 财报日期 | YYYY-MM-DD |
| 经营活动现金流入小计 | float64 | 经营现金流入 | 万元 |
| 经营活动现金流出小计 | float64 | 经营现金流出 | 万元 |
| 经营活动产生的现金流量净额 | float64 | 经营现金流净额(CFO) | 万元 |
| 投资活动产生的现金流量净额 | float64 | 投资现金流净额 | 万元 |
| 购建固定资产、无形资产和其他长期资产支付的现金 | float64 | 资本支出(CapEx) | 万元 |
| 筹资活动产生的现金流量净额 | float64 | 筹资现金流净额 | 万元 |

**使用示例**:

```python
import akshare as ak
import pandas as pd

# 1. 获取利润表数据
income_df = ak.stock_financial_report_sina(stock="601398", symbol="利润表")
print("利润表:")
print(income_df.head())

# 2. 获取现金流量表数据
cashflow_df = ak.stock_financial_report_sina(stock="601398", symbol="现金流量表")
print("\n现金流量表:")
print(cashflow_df.head())

# 3. 获取资产负债表数据
balance_df = ak.stock_financial_report_sina(stock="601398", symbol="资产负债表")
print("\n资产负债表:")
print(balance_df.head())

# 4. 计算关键指标
# 提取最近一期数据
latest = income_df.iloc[0]
print(f"\n最近一期财报: {latest['报告日期']}")
print(f"营业收入: {latest['营业收入']/10000:.2f}亿元")
print(f"净利润: {latest['净利润']/10000:.2f}亿元")
print(f"销售净利率: {(latest['净利润']/latest['营业收入']*100):.2f}%")

# 5. 计算自由现金流（FCF = CFO - CapEx）
latest_cf = cashflow_df.iloc[0]
cfo = latest_cf['经营活动产生的现金流量净额']
capex = latest_cf['购建固定资产、无形资产和其他长期资产支付的现金']
fcf = cfo - capex
print(f"\nCFO: {cfo/10000:.2f}亿元")
print(f"CapEx: {capex/10000:.2f}亿元")
print(f"自由现金流: {fcf/10000:.2f}亿元")
```

**注意事项**:
- 数据单位为"万元"，需要除以10000转换为"亿元"
- 报告日期为财报正式日期（非截止日期）
- 通常返回近5-10期的财报数据
- 年报通常在次年4月30日前发布
- 季报在季度结束后45天内发布

---

## 4. 分红数据

### 接口: `stock_dividend_cninfo(symbol)`

**功能描述**: 获取A股历史分红数据

**数据来源**: 巨潮资讯

**输入参数**:

| 参数名 | 类型 | 必填 | 描述 | 示例 |
|--------|------|------|------|------|
| symbol | str | 是 | 股票代码（6位数字） | "601398" |

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 报告日期 | object | 分红对应的年度 |
| 公告日期 | object | 分红方案公告日期 |
| 股权登记日 | object | 股权登记日 |
| 除权除息日 | object | 除权除息日 |
| 派息日 | object | 现金派息日 |
| 分红方案 | object | 分红方案说明 |
| 每股送转 | float64 | 每10股送转股数 |
| 每股派息 | float64 | 每10股派息金额（元） |

**使用示例**:

```python
import akshare as ak
import pandas as pd

# 1. 获取工商银行分红数据
df = ak.stock_dividend_cninfo(symbol="601398")
print(f"历史分红次数: {len(df)}")
print(df.head(10))

# 2. 计算近5年平均分红
recent_5y = df.head(5)
avg_dividend = recent_5y['每股派息'].mean() / 10  # 转换为每股
print(f"\n近5年平均每股派息: {avg_dividend:.2f}元")

# 3. 计算派息比率（需要结合净利润数据）
# 假设最近一期EPS为0.8元
eps = 0.8
latest_dividend = df.iloc[0]['每股派息'] / 10
payout_ratio = (latest_dividend / eps) * 100
print(f"最新派息比率: {payout_ratio:.2f}%")

# 4. 计算股息率（需要当前股价）
current_price = 5.50  # 假设当前股价
dividend_yield = (latest_dividend / current_price) * 100
print(f"当前股息率: {dividend_yield:.2f}%")

# 5. 统计分红频率
print(f"\n分红频率分析:")
print(f"总分红次数: {len(df)}")
print(f"最早分红年份: {df.iloc[-1]['报告日期']}")
print(f"最近分红年份: {df.iloc[0]['报告日期']}")
```

**注意事项**:
- 每股派息单位为"每10股派息金额"，需要除以10得到每股派息
- 除权除息日当天股价会相应调整
- 部分股票可能有中期分红，注意区分年度和中期
- ST股票通常不分红

---

## 5. 实时行情

### 接口: `stock_zh_a_spot_em()`

**功能描述**: 获取A股实时行情数据

**数据来源**: 东方财富

**输入参数**: 无

**输出参数**:

| 字段名 | 类型 | 描述 |
|--------|------|------|
| 序号 | int64 | 排序序号 |
| 代码 | object | 股票代码 |
| 名称 | object | 股票名称 |
| 最新价 | float64 | 最新价格（元） |
| 涨跌幅 | float64 | 涨跌幅（%） |
| 涨跌额 | float64 | 涨跌额（元） |
| 成交量 | float64 | 成交量（手） |
| 成交额 | float64 | 成交额（元） |
| 振幅 | float64 | 振幅（%） |
| 最高 | float64 | 最高价（元） |
| 最低 | float64 | 最低价（元） |
| 今开 | float64 | 开盘价（元） |
| 昨收 | float64 | 昨日收盘价（元） |
| 换手率 | float64 | 换手率（%） |
| 市盈率 | float64 | 市盈率（动态） |
| 市净率 | float64 | 市净率 |
| 总市值 | float64 | 总市值（元） |
| 流通市值 | float64 | 流通市值（元） |

**使用示例**:

```python
import akshare as ak

# 1. 获取所有A股实时行情
df = ak.stock_zh_a_spot_em()
print(f"A股总数: {len(df)}")

# 2. 查找特定股票
icbc = df[df['代码'] == '601398']
print(f"工商银行最新价: {icbc['最新价'].values[0]}元")

# 3. 筛选涨幅前10
top_gainers = df.nlargest(10, '涨跌幅')
print("\n涨幅榜前10:")
print(top_gainers[['代码', '名称', '最新价', '涨跌幅']])

# 4. 筛选市值大于1000亿的股票
large_cap = df[df['总市值'] > 100000000000]
print(f"\n市值>1000亿的股票数量: {len(large_cap)}")
```

**注意事项**:
- 数据实时更新（交易时段内）
- 非交易时段返回最近一次收盘数据
- 总市值和流通市值单位为"元"

---

## 6. 使用示例

### 6.1 批量获取30只样本股票数据

```python
import akshare as ak
import pandas as pd
import time
from datetime import datetime

# 定义30只样本股票
sample_stocks = {
    # 银行
    '601398': '工商银行',
    '601939': '建设银行',
    '600036': '招商银行',
    # 公用事业
    '600900': '长江电力',
    '600011': '华能国际',
    # 消费
    '600887': '伊利股份',
    '603288': '海天味业',
    '600519': '贵州茅台',
    # 医药
    '600276': '恒瑞医药',
    '603259': '药明康德',
    # 科技
    '002415': '海康威视',
    '002475': '立讯精密',
    # ... 更多股票
}

def fetch_stock_data(code, name, years=3):
    """
    获取单只股票的完整数据
    
    Parameters:
    -----------
    code : str
        股票代码
    name : str
        股票名称
    years : int
        获取几年的数据
    
    Returns:
    --------
    dict : 包含所有数据的字典
    """
    print(f"\n获取 {code} {name} 数据...")
    
    data = {
        'code': code,
        'name': name
    }
    
    try:
        # 1. 历史行情数据（近3年）
        end_date = datetime.now().strftime("%Y%m%d")
        start_date = (datetime.now().replace(year=datetime.now().year - years)).strftime("%Y%m%d")
        
        daily_df = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="qfq"
        )
        data['daily'] = daily_df
        print(f"  ✅ 行情数据: {len(daily_df)}条")
        
    except Exception as e:
        print(f"  ❌ 行情数据失败: {e}")
    
    try:
        # 2. 利润表
        income_df = ak.stock_financial_report_sina(stock=code, symbol="利润表")
        data['income'] = income_df
        print(f"  ✅ 利润表: {len(income_df)}期")
        
    except Exception as e:
        print(f"  ❌ 利润表失败: {e}")
    
    try:
        # 3. 现金流量表
        cashflow_df = ak.stock_financial_report_sina(stock=code, symbol="现金流量表")
        data['cashflow'] = cashflow_df
        print(f"  ✅ 现金流量表: {len(cashflow_df)}期")
        
    except Exception as e:
        print(f"  ❌ 现金流量表失败: {e}")
    
    try:
        # 4. 资产负债表
        balance_df = ak.stock_financial_report_sina(stock=code, symbol="资产负债表")
        data['balance'] = balance_df
        print(f"  ✅ 资产负债表: {len(balance_df)}期")
        
    except Exception as e:
        print(f"  ❌ 资产负债表失败: {e}")
    
    try:
        # 5. 分红数据
        dividend_df = ak.stock_dividend_cninfo(symbol=code)
        data['dividend'] = dividend_df
        print(f"  ✅ 分红数据: {len(dividend_df)}次")
        
    except Exception as e:
        print(f"  ❌ 分红数据失败: {e}")
    
    return data

# 批量获取所有样本股票数据
all_data = {}
for code, name in sample_stocks.items():
    try:
        data = fetch_stock_data(code, name, years=3)
        all_data[code] = data
        time.sleep(1)  # 避免请求过快
    except Exception as e:
        print(f"❌ {code} {name} 数据获取失败: {e}")

print(f"\n✅ 成功获取 {len(all_data)}/{len(sample_stocks)} 只股票数据")
```

### 6.2 数据合并与导出

```python
import pandas as pd
import os

def export_to_csv(all_data, output_dir="./database/seeds"):
    """
    将数据导出为CSV格式的种子数据
    
    Parameters:
    -----------
    all_data : dict
        所有股票数据的字典
    output_dir : str
        输出目录
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. 合并股票基本信息
    stocks_list = []
    for code, data in all_data.items():
        stocks_list.append({
            'stock_code': code + '.SH' if code.startswith('6') else code + '.SZ',
            'stock_name': data['name'],
            'market': 'A股',
            'exchange': '上交所' if code.startswith('6') else '深交所',
            'status': '正常'
        })
    
    stocks_df = pd.DataFrame(stocks_list)
    stocks_df.to_csv(f"{output_dir}/sample_stocks.csv", index=False, encoding='utf-8-sig')
    print(f"✅ stocks表数据已导出: {len(stocks_df)}条")
    
    # 2. 合并财务报表数据
    financial_list = []
    for code, data in all_data.items():
        if 'income' in data and 'cashflow' in data:
            income_df = data['income']
            cashflow_df = data['cashflow']
            
            # 合并利润表和现金流量表
            for i in range(min(len(income_df), len(cashflow_df))):
                financial_list.append({
                    'stock_code': code + '.SH' if code.startswith('6') else code + '.SZ',
                    'report_date': income_df.iloc[i]['报告日期'],
                    'report_type': '年报' if income_df.iloc[i]['报告日期'].endswith('12-31') else '季报',
                    'revenue': income_df.iloc[i]['营业收入'] if '营业收入' in income_df.columns else None,
                    'net_profit': income_df.iloc[i]['净利润'] if '净利润' in income_df.columns else None,
                    'cfo': cashflow_df.iloc[i]['经营活动产生的现金流量净额'] if '经营活动产生的现金流量净额' in cashflow_df.columns else None,
                    'capex': cashflow_df.iloc[i]['购建固定资产、无形资产和其他长期资产支付的现金'] if '购建固定资产、无形资产和其他长期资产支付的现金' in cashflow_df.columns else None
                })
    
    financial_df = pd.DataFrame(financial_list)
    financial_df.to_csv(f"{output_dir}/sample_financials.csv", index=False, encoding='utf-8-sig')
    print(f"✅ financial_statements表数据已导出: {len(financial_df)}条")
    
    # 3. 合并分红数据
    dividend_list = []
    for code, data in all_data.items():
        if 'dividend' in data:
            dividend_df = data['dividend']
            for i in range(len(dividend_df)):
                dividend_list.append({
                    'stock_code': code + '.SH' if code.startswith('6') else code + '.SZ',
                    'report_date': dividend_df.iloc[i]['报告日期'],
                    'ex_dividend_date': dividend_df.iloc[i]['除权除息日'],
                    'dividend_per_share': dividend_df.iloc[i]['每股派息'] / 10 if '每股派息' in dividend_df.columns else None,
                    'bonus_share_ratio': dividend_df.iloc[i]['每股送转'] / 10 if '每股送转' in dividend_df.columns else None
                })
    
    dividend_df = pd.DataFrame(dividend_list)
    dividend_df.to_csv(f"{output_dir}/sample_dividends.csv", index=False, encoding='utf-8-sig')
    print(f"✅ dividend_records表数据已导出: {len(dividend_df)}条")
    
    # 4. 导出最新行情数据
    quotes_list = []
    for code, data in all_data.items():
        if 'daily' in data and len(data['daily']) > 0:
            latest = data['daily'].iloc[-1]
            quotes_list.append({
                'stock_code': code + '.SH' if code.startswith('6') else code + '.SZ',
                'trade_date': latest['日期'],
                'close_price': latest['收盘'],
                'open_price': latest['开盘'],
                'high_price': latest['最高'],
                'low_price': latest['最低'],
                'volume': latest['成交量'],
                'turnover': latest['成交额']
            })
    
    quotes_df = pd.DataFrame(quotes_list)
    quotes_df.to_csv(f"{output_dir}/sample_quotes.csv", index=False, encoding='utf-8-sig')
    print(f"✅ daily_quotes表数据已导出: {len(quotes_df)}条")

# 执行导出
export_to_csv(all_data, output_dir="./database/seeds")
```

---

## 7. 注意事项

### 7.1 数据口径说明

- **单位换算**: 新浪财经财务数据单位为"万元"，需除以10000转换为"亿元"
- **股票代码**: 6位数字，沪市60开头，深市00/30开头，北交所83/87开头
- **复权方式**: 建议使用前复权计算收益率，不复权查看实际价格
- **数据延迟**: 财报数据通常滞后1-2个季度

### 7.2 接口稳定性

- 新浪财经接口相对稳定，适合批量获取财务数据
- 东方财富接口数据更新快，适合获取实时行情
- 巨潮资讯分红数据最权威，但可能有时间延迟

### 7.3 性能优化建议

```python
# 1. 使用批量获取减少请求次数
# 2. 添加请求间隔避免被限流
import time
time.sleep(0.5)

# 3. 使用缓存避免重复请求
import pickle

def get_with_cache(func, cache_file, *args, **kwargs):
    """带缓存的数据获取"""
    if os.path.exists(cache_file):
        with open(cache_file, 'rb') as f:
            return pickle.load(f)
    
    data = func(*args, **kwargs)
    with open(cache_file, 'wb') as f:
        pickle.dump(data, f)
    
    return data

# 使用示例
data = get_with_cache(
    ak.stock_financial_report_sina,
    'cache/601398_income.pkl',
    stock="601398",
    symbol="利润表"
)
```

---

## 8. 相关资源

- **AKShare官方文档**: https://akshare.akfamily.xyz
- **A股数据章节**: https://akshare.akfamily.xyz/data/stock/stock.html
- **GitHub仓库**: https://github.com/akfamily/akshare

---

**文档维护**: 开发团队  
**测试环境**: Python 3.8+, AKShare 1.14.0+  
**最后更新**: 2025-12-07

