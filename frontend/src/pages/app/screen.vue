<script setup lang="ts">
import { ref, onMounted, watch, computed } from 'vue'
import { stockApi } from '/@src/services/api'

useHead({
  title: '股票筛选 - 龟龟投资',
})

// 导入相关状态
const showImportModal = ref(false)
const importSearchQuery = ref('')
const importSearchResults = ref<any[]>([])
const importSearching = ref(false)
const selectedStock = ref<any>(null)
const importing = ref(false)
const importMessage = ref('')
const importSuccess = ref(false)

// 搜索股票
async function searchStockForImport() {
  if (!importSearchQuery.value.trim()) {
    importSearchResults.value = []
    return
  }

  importSearching.value = true
  try {
    const response = await stockApi.searchStock(importSearchQuery.value)
    if (response.success) {
      importSearchResults.value = response.data
    }
  } catch (error) {
    console.error('搜索失败:', error)
    importSearchResults.value = []
  } finally {
    importSearching.value = false
  }
}

// 选择要导入的股票
function selectStockForImport(stock: any) {
  selectedStock.value = stock
  importSearchResults.value = []
  importSearchQuery.value = stock.display
}

// 执行导入
async function doImportStock() {
  if (!selectedStock.value) return

  importing.value = true
  importMessage.value = ''
  importSuccess.value = false

  try {
    const response = await stockApi.importStock({
      stock_code: selectedStock.value.stock_code,
      stock_name: selectedStock.value.stock_name,
      market: selectedStock.value.market,
    })

    if (response.success) {
      importSuccess.value = true
      importMessage.value = `成功导入 ${selectedStock.value.stock_name}，已导入数据：行情${response.data?.details?.quotes_count || 0}条、财务${response.data?.details?.financial_count || 0}条、分红${response.data?.details?.dividend_count || 0}条`
      // 刷新列表
      setTimeout(() => {
        doSearch()
        closeImportModal()
      }, 2000)
    } else {
      importMessage.value = response.error?.message || '导入失败'
    }
  } catch (error: any) {
    importMessage.value = error.response?.data?.error?.message || '导入失败: ' + error.message
  } finally {
    importing.value = false
  }
}

// 关闭导入对话框
function closeImportModal() {
  showImportModal.value = false
  importSearchQuery.value = ''
  importSearchResults.value = []
  selectedStock.value = null
  importMessage.value = ''
  importSuccess.value = false
}

// 筛选选项
const markets = ref<string[]>([])
const industries = ref<string[]>([])

// 筛选条件
const filters = ref({
  market: '',
  industry_l1: '',
  min_penetrating_yield: null as number | null,
  min_dividend_yield: null as number | null,
  min_health_score: null as number | null,
  sort_by: 'dividend_yield',
  sort_order: 'DESC' as 'ASC' | 'DESC',
})

// 分页
const pagination = ref({
  page: 1,
  pageSize: 20,
  total: 0,
  totalPages: 0,
})

// 股票列表
const stocks = ref<any[]>([])
const loading = ref(false)

// 排序选项
const sortOptions = [
  { value: 'dividend_yield', label: '股息率' },
  { value: 'penetrating_yield', label: '穿透回报率' },
  { value: 'health_score_total', label: '健康评分' },
  { value: 'roe_avg_3y', label: 'ROE(3年均)' },
  { value: 'total_market_cap', label: '市值' },
]

// 加载筛选选项
async function loadOptions() {
  try {
    const response = await stockApi.screenOptions()
    if (response.success) {
      markets.value = response.data.markets
      industries.value = response.data.industries
    }
  } catch (error) {
    console.error('加载筛选选项失败:', error)
  }
}

// 执行筛选
async function doSearch() {
  loading.value = true
  try {
    const params: any = {
      page: pagination.value.page,
      page_size: pagination.value.pageSize,
      sort_by: filters.value.sort_by,
      sort_order: filters.value.sort_order,
    }

    if (filters.value.market) params.market = filters.value.market
    if (filters.value.industry_l1) params.industry_l1 = filters.value.industry_l1
    if (filters.value.min_penetrating_yield) params.min_penetrating_yield = filters.value.min_penetrating_yield
    if (filters.value.min_dividend_yield) params.min_dividend_yield = filters.value.min_dividend_yield
    if (filters.value.min_health_score) params.min_health_score = filters.value.min_health_score

    const response = await stockApi.screen(params)
    if (response.success) {
      stocks.value = response.data.stocks
      pagination.value.total = response.data.total
      pagination.value.totalPages = response.data.totalPages
    }
  } catch (error) {
    console.error('筛选失败:', error)
  } finally {
    loading.value = false
  }
}

// 重置筛选
function resetFilters() {
  filters.value = {
    market: '',
    industry_l1: '',
    min_penetrating_yield: null,
    min_dividend_yield: null,
    min_health_score: null,
    sort_by: 'dividend_yield',
    sort_order: 'DESC',
  }
  pagination.value.page = 1
  doSearch()
}

// 切换排序方向
function toggleSortOrder() {
  filters.value.sort_order = filters.value.sort_order === 'DESC' ? 'ASC' : 'DESC'
  doSearch()
}

// 翻页
function goToPage(page: number) {
  pagination.value.page = page
  doSearch()
}

// 格式化数字
function formatNumber(value: number | null, decimals = 2): string {
  if (value === null || value === undefined) return '-'
  return value.toFixed(decimals)
}

// 格式化市值（亿）
function formatMarketCap(value: number | null): string {
  if (value === null || value === undefined) return '-'
  return (value / 100000000).toFixed(2) + '亿'
}

// 健康分数颜色
function getHealthScoreClass(score: number | null): string {
  if (score === null) return ''
  if (score >= 70) return 'has-text-success'
  if (score >= 50) return 'has-text-warning'
  return 'has-text-danger'
}

// 健康标志颜色
function getFlagClass(flag: string): string {
  const colors: Record<string, string> = {
    'high_roe': 'is-success',
    'stable_dividend': 'is-info',
    'high_penetrating_yield': 'is-primary',
    'high_dividend_yield': 'is-warning',
  }
  return colors[flag] || 'is-light'
}

// 健康标志文字
function getFlagText(flag: string): string {
  const texts: Record<string, string> = {
    'high_roe': '高ROE',
    'stable_dividend': '稳定分红',
    'high_penetrating_yield': '高穿透率',
    'high_dividend_yield': '高股息',
  }
  return texts[flag] || flag
}

onMounted(() => {
  loadOptions()
  doSearch()
})
</script>

<template>
  <div class="page-content-inner">
    <div class="columns">
      <div class="column is-12">
        <VCard>
          <template #header>
            <div class="is-flex is-justify-content-space-between is-align-items-center">
              <h3 class="title is-5 mb-0">股票筛选</h3>
              <div class="buttons">
                <VButton color="success" @click="showImportModal = true">
                  <span class="icon"><i class="fas fa-plus"></i></span>
                  <span>导入股票</span>
                </VButton>
                <VButton color="info" outlined @click="resetFilters">重置</VButton>
                <VButton color="primary" :loading="loading" @click="doSearch">筛选</VButton>
              </div>
            </div>
          </template>

          <!-- 筛选条件 -->
          <div class="columns is-multiline">
            <div class="column is-2">
              <VField label="市场">
                <VControl>
                  <div class="select is-fullwidth">
                    <select v-model="filters.market">
                      <option value="">全部市场</option>
                      <option v-for="m in markets" :key="m" :value="m">{{ m }}</option>
                    </select>
                  </div>
                </VControl>
              </VField>
            </div>

            <div class="column is-2">
              <VField label="行业">
                <VControl>
                  <div class="select is-fullwidth">
                    <select v-model="filters.industry_l1">
                      <option value="">全部行业</option>
                      <option v-for="i in industries" :key="i" :value="i">{{ i }}</option>
                    </select>
                  </div>
                </VControl>
              </VField>
            </div>

            <div class="column is-2">
              <VField label="最低穿透率%">
                <VControl>
                  <input
                    v-model.number="filters.min_penetrating_yield"
                    class="input"
                    type="number"
                    step="0.1"
                    placeholder="如: 5"
                  />
                </VControl>
              </VField>
            </div>

            <div class="column is-2">
              <VField label="最低股息率%">
                <VControl>
                  <input
                    v-model.number="filters.min_dividend_yield"
                    class="input"
                    type="number"
                    step="0.1"
                    placeholder="如: 3"
                  />
                </VControl>
              </VField>
            </div>

            <div class="column is-2">
              <VField label="最低健康分">
                <VControl>
                  <input
                    v-model.number="filters.min_health_score"
                    class="input"
                    type="number"
                    step="1"
                    placeholder="如: 60"
                  />
                </VControl>
              </VField>
            </div>

            <div class="column is-2">
              <VField label="排序">
                <VControl>
                  <div class="is-flex">
                    <div class="select is-fullwidth">
                      <select v-model="filters.sort_by" @change="doSearch">
                        <option v-for="opt in sortOptions" :key="opt.value" :value="opt.value">
                          {{ opt.label }}
                        </option>
                      </select>
                    </div>
                    <VButton
                      color="light"
                      class="ml-2"
                      @click="toggleSortOrder"
                    >
                      {{ filters.sort_order === 'DESC' ? '↓' : '↑' }}
                    </VButton>
                  </div>
                </VControl>
              </VField>
            </div>
          </div>
        </VCard>

        <!-- 结果统计 -->
        <div class="is-flex is-justify-content-space-between is-align-items-center mt-4 mb-3">
          <p class="has-text-grey">
            共找到 <strong>{{ pagination.total }}</strong> 只股票
          </p>
          <p class="has-text-grey is-size-7">
            第 {{ pagination.page }} / {{ pagination.totalPages || 1 }} 页
          </p>
        </div>

        <!-- 股票列表 -->
        <VCard>
          <div class="table-container">
            <table class="table is-hoverable is-fullwidth">
              <thead>
                <tr>
                  <th>代码</th>
                  <th>名称</th>
                  <th>市场</th>
                  <th>行业</th>
                  <th class="has-text-right">股价</th>
                  <th class="has-text-right">市值</th>
                  <th class="has-text-right">股息率</th>
                  <th class="has-text-right">穿透率</th>
                  <th class="has-text-right">ROE(3Y)</th>
                  <th class="has-text-centered">健康分</th>
                  <th>标签</th>
                </tr>
              </thead>
              <tbody>
                <tr v-if="loading">
                  <td colspan="11" class="has-text-centered py-6">
                    <span class="loader is-loading"></span>
                    <p class="mt-2 has-text-grey">加载中...</p>
                  </td>
                </tr>
                <tr v-else-if="stocks.length === 0">
                  <td colspan="11" class="has-text-centered py-6 has-text-grey">
                    暂无数据
                  </td>
                </tr>
                <tr v-for="stock in stocks" :key="stock.stockCode">
                  <td>
                    <a :href="`/app/stock/${stock.stockCode}`" class="has-text-link">
                      {{ stock.stockCode }}
                    </a>
                  </td>
                  <td>
                    <strong>{{ stock.stockName }}</strong>
                  </td>
                  <td>
                    <span class="tag" :class="stock.market === 'HK' ? 'is-danger' : 'is-info'">
                      {{ stock.market }}
                    </span>
                  </td>
                  <td>{{ stock.industryL1 || '-' }}</td>
                  <td class="has-text-right">{{ formatNumber(stock.closePrice) }}</td>
                  <td class="has-text-right">{{ formatMarketCap(stock.totalMarketCap) }}</td>
                  <td class="has-text-right">
                    <span v-if="stock.dividendYield" class="has-text-success has-text-weight-bold">
                      {{ formatNumber(stock.dividendYield) }}%
                    </span>
                    <span v-else>-</span>
                  </td>
                  <td class="has-text-right">
                    <span v-if="stock.penetratingYield" class="has-text-primary has-text-weight-bold">
                      {{ formatNumber(stock.penetratingYield) }}%
                    </span>
                    <span v-else>-</span>
                  </td>
                  <td class="has-text-right">
                    <span v-if="stock.roeAvg3y">{{ formatNumber(stock.roeAvg3y) }}%</span>
                    <span v-else>-</span>
                  </td>
                  <td class="has-text-centered">
                    <span
                      v-if="stock.healthScores?.total"
                      class="has-text-weight-bold"
                      :class="getHealthScoreClass(stock.healthScores.total)"
                    >
                      {{ stock.healthScores.total }}
                    </span>
                    <span v-else>-</span>
                  </td>
                  <td>
                    <div class="tags">
                      <span
                        v-for="flag in (stock.healthFlags || [])"
                        :key="flag"
                        class="tag is-small"
                        :class="getFlagClass(flag)"
                      >
                        {{ getFlagText(flag) }}
                      </span>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- 分页 -->
          <div v-if="pagination.totalPages > 1" class="pagination-wrapper mt-4">
            <nav class="pagination is-centered" role="navigation">
              <a
                class="pagination-previous"
                :disabled="pagination.page === 1"
                @click="pagination.page > 1 && goToPage(pagination.page - 1)"
              >
                上一页
              </a>
              <a
                class="pagination-next"
                :disabled="pagination.page === pagination.totalPages"
                @click="pagination.page < pagination.totalPages && goToPage(pagination.page + 1)"
              >
                下一页
              </a>
              <ul class="pagination-list">
                <li v-for="p in pagination.totalPages" :key="p">
                  <a
                    class="pagination-link"
                    :class="{ 'is-current': p === pagination.page }"
                    @click="goToPage(p)"
                  >
                    {{ p }}
                  </a>
                </li>
              </ul>
            </nav>
          </div>
        </VCard>
      </div>
    </div>

    <!-- 导入股票对话框 -->
    <div class="modal" :class="{ 'is-active': showImportModal }">
      <div class="modal-background" @click="closeImportModal"></div>
      <div class="modal-card">
        <header class="modal-card-head">
          <p class="modal-card-title">导入股票</p>
          <button class="delete" aria-label="close" @click="closeImportModal"></button>
        </header>
        <section class="modal-card-body">
          <VField label="搜索股票（输入代码或名称）">
            <VControl>
              <input
                v-model="importSearchQuery"
                class="input"
                type="text"
                placeholder="例如：600519 或 茅台"
                @input="searchStockForImport"
              />
            </VControl>
          </VField>

          <!-- 搜索结果列表 -->
          <div v-if="importSearchResults.length > 0" class="search-results">
            <div
              v-for="stock in importSearchResults"
              :key="stock.stock_code"
              class="search-result-item"
              @click="selectStockForImport(stock)"
            >
              <span class="tag is-small mr-2" :class="stock.market === 'HK' ? 'is-danger' : 'is-info'">
                {{ stock.market }}
              </span>
              <span>{{ stock.stock_code }} - {{ stock.stock_name }}</span>
            </div>
          </div>

          <!-- 已选择的股票 -->
          <div v-if="selectedStock" class="selected-stock mt-4">
            <div class="notification is-info is-light">
              <p>
                <strong>已选择：</strong>
                {{ selectedStock.stock_code }} - {{ selectedStock.stock_name }}
                <span class="tag ml-2" :class="selectedStock.market === 'HK' ? 'is-danger' : 'is-info'">
                  {{ selectedStock.market }}
                </span>
              </p>
            </div>
          </div>

          <!-- 导入结果消息 -->
          <div v-if="importMessage" class="mt-4">
            <div class="notification" :class="importSuccess ? 'is-success' : 'is-danger'">
              {{ importMessage }}
            </div>
          </div>

          <!-- 说明 -->
          <div class="content mt-4">
            <p class="has-text-grey is-size-7">
              导入将从网络获取该股票的行情、财务报表、分红记录等数据，并计算各项指标。
              <br/>A股数据包括近3年行情、5年财务数据；港股数据包括近3年行情和财务数据。
              <br/>导入过程可能需要30秒到2分钟，请耐心等待。
            </p>
          </div>
        </section>
        <footer class="modal-card-foot">
          <VButton
            color="primary"
            :loading="importing"
            :disabled="!selectedStock || importing"
            @click="doImportStock"
          >
            {{ importing ? '导入中...' : '开始导入' }}
          </VButton>
          <VButton @click="closeImportModal">取消</VButton>
        </footer>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.table {
  th {
    white-space: nowrap;
    background: var(--widget-grey-dark-1);
  }

  td {
    vertical-align: middle;
  }

  .tags {
    flex-wrap: nowrap;

    .tag {
      white-space: nowrap;
    }
  }
}

.pagination-wrapper {
  padding: 1rem;
  border-top: 1px solid var(--border);
}

.loader {
  display: inline-block;
  width: 24px;
  height: 24px;
  border: 3px solid var(--primary);
  border-radius: 50%;
  border-top-color: transparent;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

// 导入对话框样式
.search-results {
  max-height: 200px;
  overflow-y: auto;
  border: 1px solid var(--border);
  border-radius: 4px;
  margin-top: 0.5rem;

  .search-result-item {
    padding: 0.75rem 1rem;
    cursor: pointer;
    transition: background-color 0.2s;

    &:hover {
      background-color: var(--widget-grey-dark-1);
    }

    &:not(:last-child) {
      border-bottom: 1px solid var(--border);
    }
  }
}

.modal-card {
  max-width: 500px;
  width: 100%;
}
</style>
