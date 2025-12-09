import axios from 'axios'

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:3500/api',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 请求拦截器
apiClient.interceptors.request.use(
  (config) => {
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => {
    return response.data
  },
  (error) => {
    console.error('API Error:', error)
    return Promise.reject(error)
  }
)

// API 服务
export const stockApi = {
  // 健康检查
  health() {
    return apiClient.get('/health')
  },

  // 股票筛选
  screen(params: {
    market?: string
    industry_l1?: string
    min_penetrating_yield?: number
    min_dividend_yield?: number
    health_flags?: string[]
    sort_by?: string
    sort_order?: 'ASC' | 'DESC'
    page?: number
    page_size?: number
  }) {
    return apiClient.post('/screen', params)
  },

  // 获取筛选选项（市场、行业列表）
  screenOptions() {
    return apiClient.get('/screen/options')
  },

  // 股票详情分析
  analysis(stockCode: string) {
    return apiClient.get(`/analysis/${stockCode}`)
  },

  // 重新计算估值
  valuation(stockCode: string, params: {
    targetYield: number
    growthFactor: number
  }) {
    return apiClient.post(`/analysis/${stockCode}/valuation`, params)
  },

  // 敏感性分析
  sensitivity(stockCode: string, params?: {
    targetYield?: number
    growthFactor?: number
  }) {
    return apiClient.get(`/analysis/${stockCode}/sensitivity`, { params })
  },

  // 历史回测
  backtest(stockCode: string, params: {
    years: number[]
    targetYield: number
    growthFactor: number
  }) {
    return apiClient.post(`/analysis/${stockCode}/backtest`, params)
  },
}

export default apiClient
