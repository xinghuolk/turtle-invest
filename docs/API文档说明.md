# API文档使用说明

**项目名称**: 龟龟投资-穿透回报率股票筛选系统  
**文档更新**: 2025-12-07  
**文档版本**: v1.0  

---

## 📚 文档清单

| 文档名称 | 描述 | 用途 |
|---------|------|------|
| [AKShare_A股API文档.md](./AKShare_A股API文档.md) | A股数据接口完整文档 | MVP阶段主要使用 |
| [AKShare_港股API文档.md](./AKShare_港股API文档.md) | 港股数据接口完整文档 | 完整版阶段（第7-8周）使用 |
| [开发计划_龟龟投资.md](./开发计划_龟龟投资.md) | 18周完整开发计划 | 项目管理参考 |

---

## 🎯 文档用途

### 1. MVP阶段（第1-6周）- 使用A股API

在MVP阶段，我们将使用**30只A股样本**验证核心功能：

**需要的API接口**:
- ✅ `stock_info_a_code_name()` - 获取股票列表
- ✅ `stock_zh_a_hist()` - 获取历史行情
- ✅ `stock_financial_report_sina()` - 获取财务报表
- ✅ `stock_dividend_cninfo()` - 获取分红数据

**参考章节**: 
- [A股API文档 - 第1-6章](./AKShare_A股API文档.md)
- [使用示例 - 第6章](./AKShare_A股API文档.md#6-使用示例)

### 2. 完整版阶段（第7-8周）- 集成港股API

在完整版阶段，我们将扩展到**港股通标的（558只）**：

**需要的API接口**:
- ✅ `stock_hk_ggt_components_em()` - 港股通成份股
- ✅ `stock_hk_daily()` - 港股历史行情
- ✅ `stock_hk_financial_indicator_em()` - 港股财务指标
- ✅ `stock_hk_dividend_payout_em()` - 港股分红数据

**参考章节**:
- [港股API文档 - 第1-8章](./AKShare_港股API文档.md)
- [使用示例 - 第9章](./AKShare_港股API文档.md#9-使用示例)

---

## 🚀 快速开始

### 步骤1: 安装依赖

```bash
# 进入python-service目录
cd /home/like/mycode/stock/python-service

# 激活虚拟环境
source venv/bin/activate

# 确认AKShare已安装
pip list | grep akshare
```

### 步骤2: 测试A股接口

```python
import akshare as ak

# 1. 获取工商银行基本信息
stock_list = ak.stock_info_a_code_name()
icbc = stock_list[stock_list['name'] == '工商银行']
print(f"工商银行代码: {icbc['code'].values[0]}")

# 2. 获取历史行情
df = ak.stock_zh_a_hist(symbol="601398", period="daily", start_date="20230101", end_date="20231231", adjust="qfq")
print(f"数据条数: {len(df)}")

# 3. 获取财务报表
income = ak.stock_financial_report_sina(stock="601398", symbol="利润表")
print(f"财报期数: {len(income)}")

# 4. 获取分红数据
dividend = ak.stock_dividend_cninfo(symbol="601398")
print(f"分红次数: {len(dividend)}")
```

### 步骤3: 测试港股接口

```python
import akshare as ak

# 1. 获取港股通成份股
components = ak.stock_hk_ggt_components_em()
print(f"港股通标的: {len(components)}只")

# 2. 获取腾讯控股历史行情
df = ak.stock_hk_daily(symbol="00700", adjust="")
print(f"数据条数: {len(df)}")

# 3. 获取财务指标
financial = ak.stock_hk_financial_indicator_em(symbol="00700")
print(f"财务指标: {len(financial.columns)}项")

# 4. 获取分红数据
dividend = ak.stock_hk_dividend_payout_em(symbol="00700")
print(f"分红次数: {len(dividend)}")
```

---

## 📖 阅读指南

### 对于开发人员

1. **第1周-第2周**: 重点阅读A股API文档第1-4章
   - 了解如何获取股票列表、行情、财报、分红
   - 熟悉数据格式和字段含义
   - 掌握基本的数据获取和处理

2. **第3周-第6周**: 参考A股API文档第6章使用示例
   - 批量数据获取方法
   - 数据合并与导出技巧
   - 错误处理和重试机制

3. **第7周-第8周**: 学习港股API文档
   - 港股与A股API的差异
   - 港股通标的筛选
   - 港股数据的特殊处理

### 对于数据分析师

1. **数据口径理解**: 
   - 阅读两份文档的"注意事项"章节
   - 了解不同数据源的差异
   - 掌握单位换算方法

2. **数据质量评估**:
   - 财务数据的滞后性
   - 分红数据的完整性
   - 行情数据的准确性

3. **指标计算**:
   - 使用示例中的计算方法
   - 理解复权的作用
   - 掌握关键指标的计算公式

---

## 💡 常见问题

### Q1: A股和港股接口有什么区别？

**A**: 主要区别：

| 维度 | A股 | 港股 |
|------|-----|------|
| 代码格式 | 6位数字（如601398） | 5位数字（如00700） |
| 财务数据 | 需要多个接口合并 | 单个接口返回完整指标 |
| 分红数据 | 每10股派息金额 | 每股派息金额 |
| 数据更新 | 收盘后30分钟 | 收盘后15分钟 |

### Q2: 如何选择复权方式？

**A**: 
- **不复权** (`adjust=""`)：查看实际交易价格
- **前复权** (`adjust="qfq"`)：**推荐用于收益率计算**
- **后复权** (`adjust="hfq"`)：保持最新价格不变

### Q3: 财务数据的单位是什么？

**A**:
- **A股**（新浪财经）：万元（需除以10000转为亿元）
- **港股**（东方财富）：元或港元（根据具体字段）

### Q4: 如何处理数据获取失败？

**A**: 参考文档中的错误处理示例：

```python
from functools import wraps
import time

def retry_on_error(max_retries=3, delay=1):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise
                    print(f"⚠️ 第{attempt+1}次尝试失败，{delay}秒后重试...")
                    time.sleep(delay)
        return wrapper
    return decorator

@retry_on_error(max_retries=3, delay=2)
def get_stock_data(symbol):
    return ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date="20230101", end_date="20231231")
```

### Q5: 如何处理大批量数据获取？

**A**: 建议策略：

```python
import time

def batch_fetch(stock_list, fetch_func, batch_size=50, delay=1):
    """
    分批获取数据
    
    Parameters:
    -----------
    stock_list : list
        股票代码列表
    fetch_func : function
        数据获取函数
    batch_size : int
        每批数量
    delay : float
        批次间延迟（秒）
    """
    results = {}
    
    for i in range(0, len(stock_list), batch_size):
        batch = stock_list[i:i+batch_size]
        print(f"正在处理第{i//batch_size+1}批，共{len(batch)}只股票...")
        
        for code in batch:
            try:
                results[code] = fetch_func(code)
                time.sleep(0.5)  # 单个请求间隔
            except Exception as e:
                print(f"❌ {code} 获取失败: {e}")
        
        if i + batch_size < len(stock_list):
            print(f"等待{delay}秒后继续...")
            time.sleep(delay)
    
    return results
```

---

## 🔗 相关链接

- **AKShare官方文档**: https://akshare.akfamily.xyz
- **项目GitHub**: （待添加）
- **开发计划**: [开发计划_龟龟投资.md](./开发计划_龟龟投资.md)

---

## 📝 更新日志

### v1.0 (2025-12-07)
- ✅ 创建A股API完整文档
- ✅ 创建港股API完整文档
- ✅ 添加详细使用示例
- ✅ 验证所有核心接口

### 未来计划
- [ ] 添加更多行业分析示例
- [ ] 补充数据可视化案例
- [ ] 添加实际计算案例（保守净利润、现金健康度等）

---

**文档维护**: 开发团队  
**最后更新**: 2025-12-07  
**状态**: ✅ 可用于开发

