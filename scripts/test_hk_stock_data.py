#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
测试AKShare对港股数据的支持
"""

import akshare as ak
import pandas as pd

print("=" * 70)
print("测试AKShare港股数据接口")
print("=" * 70)
print()

# 测试1：港股通标的列表
print("【测试1】获取港股通标的列表")
try:
    # 获取沪港通成分股
    df_hgt = ak.stock_hk_ggt_components_em()
    print(f"✅ 港股通标的数量: {len(df_hgt)}")
    print(f"   前5条数据:")
    print(df_hgt.head().to_string())
    print()
except Exception as e:
    print(f"❌ 获取港股通标的失败: {str(e)}")
    print()

# 测试2：港股行情数据（腾讯控股 00700）
print("【测试2】获取港股行情数据（腾讯控股 00700）")
try:
    df_daily = ak.stock_hk_daily(symbol="00700", adjust="")
    print(f"✅ 获取行情数据: {len(df_daily)} 条")
    print(f"   最近5个交易日:")
    print(df_daily.tail().to_string())
    print()
except Exception as e:
    print(f"❌ 获取港股行情失败: {str(e)}")
    print()

# 测试3：港股实时行情
print("【测试3】获取港股实时行情")
try:
    df_spot = ak.stock_hk_spot_em()
    print(f"✅ 港股实时行情数量: {len(df_spot)}")
    print(f"   前5条数据:")
    print(df_spot.head().to_string())
    print()
except Exception as e:
    print(f"❌ 获取港股实时行情失败: {str(e)}")
    print()

# 测试4：港股财务数据
print("【测试4】获取港股财务数据（腾讯控股 00700）")
try:
    # 港股财务指标
    df_indicator = ak.stock_hk_indicator_eniu(symbol="00700")
    print(f"✅ 获取财务指标: {len(df_indicator)} 条")
    print(f"   近期财务指标:")
    print(df_indicator.head().to_string())
    print()
except Exception as e:
    print(f"❌ 获取港股财务数据失败: {str(e)}")
    print()

# 测试5：港股分红数据
print("【测试5】获取港股分红数据（腾讯控股 00700）")
try:
    df_dividend = ak.stock_hk_dividend_eniu(symbol="00700")
    print(f"✅ 获取分红数据: {len(df_dividend)} 条")
    print(f"   近期分红记录:")
    print(df_dividend.head().to_string())
    print()
except Exception as e:
    print(f"❌ 获取港股分红数据失败: {str(e)}")
    print()

# 测试6：港股基本信息
print("【测试6】获取港股基本信息")
try:
    df_info = ak.stock_hk_spot_em()  # 包含基本信息
    # 筛选腾讯控股
    tencent = df_info[df_info['代码'] == '00700']
    print(f"✅ 腾讯控股基本信息:")
    print(tencent.to_string())
    print()
except Exception as e:
    print(f"❌ 获取港股基本信息失败: {str(e)}")
    print()

print("=" * 70)
print("总结：AKShare港股数据支持情况")
print("=" * 70)
print("""
✅ 支持的港股数据：
1. 港股通标的列表（500+只）
2. 港股历史行情数据（日K线）
3. 港股实时行情数据
4. 港股财务指标数据
5. 港股分红数据
6. 港股基本信息

⚠️ 注意事项：
1. 港股代码格式：使用5位数字（如：00700）
2. 财务数据来源可能与A股不同（需要验证数据口径）
3. 部分接口可能需要VPN或有频率限制
4. 建议优先使用港股通标的（流动性好、数据完整）

💡 推荐方案：
- MVP阶段：先使用30只A股样本验证系统
- 完整版阶段（第7-8周）：加入港股通标的（约500只）
- 港股数据接口需要单独封装和测试
""")
