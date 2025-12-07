/**
 * AKShare Python数据服务客户端
 * 用于调用Python Flask API获取股票数据
 */

import axios, { AxiosInstance } from 'axios';

// 配置
const PYTHON_SERVICE_URL = process.env.PYTHON_SERVICE_URL || 'http://localhost:5000';

// 类型定义
export interface Stock {
  code: string;
  name: string;
}

export interface FinancialRecord {
  报告日: string;
  净利润: number;
  营业收入: number;
  基本每股收益: number;
  [key: string]: any;
}

export interface DividendRecord {
  分红年度: string;
  派息比例: number;
  除权日: string;
  [key: string]: any;
}

export interface DailyQuote {
  日期: string;
  开盘: number;
  收盘: number;
  最高: number;
  最低: number;
  成交量: number;
  成交额: number;
  [key: string]: any;
}

export interface ApiResponse<T> {
  success: boolean;
  count?: number;
  data?: T;
  error?: string;
}

/**
 * AKShare数据服务客户端
 */
export class AKShareClient {
  private client: AxiosInstance;

  constructor(baseURL: string = PYTHON_SERVICE_URL) {
    this.client = axios.create({
      baseURL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });
  }

  /**
   * 健康检查
   */
  async healthCheck(): Promise<{ success: boolean; version: string }> {
    const response = await this.client.get('/health');
    return {
      success: response.data.success,
      version: response.data.akshare_version,
    };
  }

  /**
   * 获取A股股票列表
   */
  async getStockList(): Promise<Stock[]> {
    const response = await this.client.get<ApiResponse<Stock[]>>('/api/stock/list');
    if (!response.data.success) {
      throw new Error(response.data.error || '获取股票列表失败');
    }
    return response.data.data || [];
  }

  /**
   * 获取财务报表数据
   * @param stockCode 股票代码
   * @param type 报表类型: income(利润表) | balance(资产负债表) | cashflow(现金流量表)
   */
  async getFinancialData(
    stockCode: string,
    type: 'income' | 'balance' | 'cashflow' = 'income'
  ): Promise<FinancialRecord[]> {
    const response = await this.client.get<ApiResponse<FinancialRecord[]>>(
      `/api/financial/${stockCode}`,
      { params: { type } }
    );
    if (!response.data.success) {
      throw new Error(response.data.error || '获取财务数据失败');
    }
    return response.data.data || [];
  }

  /**
   * 获取分红数据
   * @param stockCode 股票代码
   */
  async getDividendData(stockCode: string): Promise<DividendRecord[]> {
    const response = await this.client.get<ApiResponse<DividendRecord[]>>(
      `/api/dividend/${stockCode}`
    );
    if (!response.data.success) {
      throw new Error(response.data.error || '获取分红数据失败');
    }
    return response.data.data || [];
  }

  /**
   * 获取日线行情数据
   * @param stockCode 股票代码
   * @param options 查询选项
   */
  async getDailyQuotes(
    stockCode: string,
    options: {
      startDate?: string;
      endDate?: string;
      period?: 'daily' | 'weekly' | 'monthly';
      adjust?: '' | 'qfq' | 'hfq';
    } = {}
  ): Promise<DailyQuote[]> {
    const response = await this.client.get<ApiResponse<DailyQuote[]>>(
      `/api/daily/${stockCode}`,
      {
        params: {
          start_date: options.startDate,
          end_date: options.endDate,
          period: options.period,
          adjust: options.adjust,
        },
      }
    );
    if (!response.data.success) {
      throw new Error(response.data.error || '获取行情数据失败');
    }
    return response.data.data || [];
  }

  /**
   * 批量获取财务数据
   * @param stockCodes 股票代码列表
   * @param reportType 报表类型
   */
  async batchGetFinancialData(
    stockCodes: string[],
    reportType: 'income' | 'balance' | 'cashflow' = 'income'
  ): Promise<{
    success: Record<string, FinancialRecord[]>;
    errors: Record<string, string>;
  }> {
    // 报表类型映射
    const typeMap = {
      income: '利润表',
      balance: '资产负债表',
      cashflow: '现金流量表',
    };

    const response = await this.client.post('/api/batch/financial', {
      stock_codes: stockCodes,
      report_type: typeMap[reportType],
    });

    return {
      success: response.data.data || {},
      errors: response.data.errors || {},
    };
  }
}

// 默认客户端实例
export const akshareClient = new AKShareClient();

// 便捷函数
export const getStockList = () => akshareClient.getStockList();
export const getFinancialData = (code: string, type?: 'income' | 'balance' | 'cashflow') =>
  akshareClient.getFinancialData(code, type);
export const getDividendData = (code: string) => akshareClient.getDividendData(code);
export const getDailyQuotes = (code: string, options?: Parameters<AKShareClient['getDailyQuotes']>[1]) =>
  akshareClient.getDailyQuotes(code, options);
