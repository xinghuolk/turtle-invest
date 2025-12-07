#!/bin/bash

echo "========================================="
echo "Python数据服务测试脚本"
echo "========================================="
echo ""

# 1. 健康检查
echo "1. 健康检查..."
curl -s http://localhost:5000/health | jq '.'
echo ""

# 2. 测试样本数据
echo "2. 获取工商银行(601398)样本数据..."
curl -s http://localhost:5000/api/test/sample | jq '.success, .stock_code, .stock_name'
echo ""

# 3. 获取股票列表
echo "3. 获取股票列表（前5条）..."
curl -s http://localhost:5000/api/stock/list | jq '.success, .count, (.data[:5] | .[].name)'
echo ""

# 4. 获取财务数据
echo "4. 获取工商银行利润表..."
curl -s "http://localhost:5000/api/financial/601398?type=利润表" | jq '.success, .count'
echo ""

# 5. 获取分红数据
echo "5. 获取工商银行分红数据..."
curl -s http://localhost:5000/api/dividend/601398 | jq '.success, .count'
echo ""

echo "========================================="
echo "测试完成！"
echo "========================================="
