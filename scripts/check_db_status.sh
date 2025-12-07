#!/bin/bash

echo "==================================="
echo "  数据库状态检查"
echo "==================================="
echo ""

DB_HOST="localhost"
DB_PORT="5435"
DB_NAME="stock_screening"
DB_USER="postgres"
PGPASSWORD="dev_password_2025"

export PGPASSWORD

echo "1. 数据库表统计:"
psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
SELECT 
    schemaname as schema,
    COUNT(*) as table_count
FROM pg_tables 
WHERE schemaname = 'public' 
GROUP BY schemaname;
" -t

echo ""
echo "2. 各表记录数:"
psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
SELECT 
    'stocks' as table_name, 
    COUNT(*) as row_count 
FROM stocks
UNION ALL
SELECT 
    'financial_statements', 
    COUNT(*) 
FROM financial_statements
UNION ALL
SELECT 
    'dividend_records', 
    COUNT(*) 
FROM dividend_records
UNION ALL
SELECT 
    'daily_quotes', 
    COUNT(*) 
FROM daily_quotes
UNION ALL
SELECT 
    'calculated_indicators', 
    COUNT(*) 
FROM calculated_indicators
UNION ALL
SELECT 
    'data_change_log', 
    COUNT(*) 
FROM data_change_log;
"

echo ""
echo "3. 索引总数:"
psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
SELECT COUNT(*) as index_count 
FROM pg_indexes 
WHERE schemaname = 'public';
" -t

echo ""
echo "==================================="
