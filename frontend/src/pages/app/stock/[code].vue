<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { stockApi } from '/@src/services/api'

useHead({
  title: '股票详情 - 龟龟投资',
})

const route = useRoute()
const stockCode = computed(() => route.params.code as string)

// 数据状态
const loading = ref(true)
const error = ref<string | null>(null)
const stockData = ref<any>(null)

// 估值参数
const targetYield = ref(5) // 百分比
const growthFactor = ref(0.8)
const valuationLoading = ref(false)
const customValuation = ref<any>(null)

// 加载股票数据
async function loadStockData() {
  loading.value = true
  error.value = null

  try {
    const response = await stockApi.analysis(stockCode.value)
    if (response.success) {
      stockData.value = response.data
    } else {
      error.value = response.error?.message || '加载失败'
    }
  } catch (e: any) {
    error.value = e.message || '网络错误'
  } finally {
    loading.value = false
  }
}

// 重新计算估值
async function recalculateValuation() {
  valuationLoading.value = true
  try {
    const response = await stockApi.valuation(stockCode.value, {
      targetYield: targetYield.value / 100,
      growthFactor: growthFactor.value
    })
    if (response.success) {
      customValuation.value = response.data
    }
  } catch (e) {
    console.error('估值计算失败:', e)
  } finally {
    valuationLoading.value = false
  }
}

// 格式化数字
function formatNumber(value: number | null, decimals = 2): string {
  if (value === null || value === undefined) return '-'
  return value.toFixed(decimals)
}

// 格式化金额（亿）
function formatBillion(value: number | null): string {
  if (value === null || value === undefined) return '-'
  return (value / 100000000).toFixed(2) + '亿'
}

// 格式化市值
function formatMarketCap(value: number | null): string {
  if (value === null || value === undefined) return '-'
  return (value / 100000000).toFixed(2) + '亿'
}

// 健康标志样式
function getHealthFlagClass(flag: string): string {
  if (flag === '稳健' || flag === 'healthy') return 'is-success'
  if (flag === '健康' || flag === 'warning') return 'is-warning'
  return 'is-danger'
}

// 估值状态样式
function getValuationClass(isOvervalued: boolean | null): string {
  if (isOvervalued === null) return ''
  return isOvervalued ? 'has-text-danger' : 'has-text-success'
}

// 当前估值数据
const currentValuation = computed(() => {
  return customValuation.value || stockData.value?.valuation
})

// 监听参数变化
watch([targetYield, growthFactor], () => {
  if (stockData.value) {
    recalculateValuation()
  }
}, { debounce: 500 } as any)

onMounted(() => {
  loadStockData()
})
</script>

<template>
  <div class="page-content-inner">
    <!-- 加载状态 -->
    <div v-if="loading" class="has-text-centered py-6">
      <span class="loader is-loading"></span>
      <p class="mt-4 has-text-grey">加载中...</p>
    </div>

    <!-- 错误状态 -->
    <div v-else-if="error" class="has-text-centered py-6">
      <VIcon icon="feather:alert-circle" class="has-text-danger is-size-1" />
      <p class="mt-4 has-text-danger">{{ error }}</p>
      <VButton color="primary" class="mt-4" @click="loadStockData">重试</VButton>
    </div>

    <!-- 数据展示 -->
    <div v-else-if="stockData">
      <!-- 顶部：基础信息 -->
      <div class="columns">
        <div class="column is-12">
          <VCard>
            <div class="is-flex is-justify-content-space-between is-align-items-center">
              <div>
                <h2 class="title is-4 mb-2">
                  {{ stockData.basicInfo.stockName }}
                  <span class="tag ml-2" :class="stockData.basicInfo.market === 'HK' ? 'is-danger' : 'is-info'">
                    {{ stockData.basicInfo.market }}
                  </span>
                </h2>
                <p class="has-text-grey">
                  {{ stockData.basicInfo.stockCode }} · {{ stockData.basicInfo.industryL1 }}
                  <span v-if="stockData.basicInfo.industryL2"> / {{ stockData.basicInfo.industryL2 }}</span>
                </p>
              </div>
              <div class="has-text-right">
                <p class="is-size-3 has-text-weight-bold">¥{{ formatNumber(stockData.quote.closePrice) }}</p>
                <p class="has-text-grey is-size-7">更新: {{ stockData.quote.quoteDate }}</p>
              </div>
            </div>
          </VCard>
        </div>
      </div>

      <!-- 核心指标卡片 -->
      <div class="columns">
        <div class="column is-4">
          <VCard>
            <div class="has-text-centered">
              <p class="has-text-grey mb-2">
                穿透回报率
                <span class="tag is-info is-light ml-1">综合收益率</span>
              </p>
              <p class="is-size-2 has-text-primary has-text-weight-bold">
                {{ formatNumber(stockData.coreIndicators.penetratingYield) }}%
              </p>
              <p class="is-size-7 has-text-grey mt-2">
                股息率 {{ formatNumber(stockData.coreIndicators.dividendYield) }}% + 回购收益
              </p>
            </div>
          </VCard>
        </div>
        <div class="column is-4">
          <VCard>
            <div class="has-text-centered">
              <p class="has-text-grey mb-2">现金股息率</p>
              <p class="is-size-2 has-text-success has-text-weight-bold">
                {{ formatNumber(stockData.coreIndicators.dividendYield) }}%
              </p>
              <p class="is-size-7 has-text-grey mt-2">
                支付率 {{ formatNumber((stockData.coreIndicators.payoutRatio || 0) * 100) }}%
              </p>
            </div>
          </VCard>
        </div>
        <div class="column is-4">
          <VCard>
            <div class="has-text-centered">
              <p class="has-text-grey mb-2">健康评分</p>
              <p class="is-size-2 has-text-weight-bold" :class="{
                'has-text-success': stockData.healthScores.total >= 70,
                'has-text-warning': stockData.healthScores.total >= 50 && stockData.healthScores.total < 70,
                'has-text-danger': stockData.healthScores.total < 50
              }">
                {{ stockData.healthScores.total || '-' }}
              </p>
              <p class="is-size-7 has-text-grey mt-2">
                {{ stockData.cashHealth.flag }}
              </p>
            </div>
          </VCard>
        </div>
      </div>

      <!-- 现金健康度 -->
      <div class="columns">
        <div class="column is-6">
          <VCard>
            <template #header>
              <div class="is-flex is-justify-content-space-between is-align-items-center">
                <h3 class="title is-6 mb-0">现金健康度</h3>
                <span class="tag" :class="getHealthFlagClass(stockData.cashHealth.flag)">
                  {{ stockData.cashHealth.flag || '未知' }}
                </span>
              </div>
            </template>

            <div class="columns is-multiline">
              <div class="column is-6">
                <p class="has-text-grey is-size-7">经常性现金流(RCF)</p>
                <p class="has-text-weight-bold">{{ formatBillion(stockData.cashHealth.rcf) }}</p>
              </div>
              <div class="column is-6">
                <p class="has-text-grey is-size-7">现金储备</p>
                <p class="has-text-weight-bold">{{ formatBillion(stockData.cashHealth.cashReserve) }}</p>
              </div>
              <div class="column is-6">
                <p class="has-text-grey is-size-7">股息覆盖率</p>
                <p class="has-text-weight-bold">{{ formatNumber(stockData.cashHealth.covDiv) }}x</p>
              </div>
              <div class="column is-6">
                <p class="has-text-grey is-size-7">缓冲月数</p>
                <p class="has-text-weight-bold">{{ formatNumber(stockData.cashHealth.bufferMonths, 1) }}月</p>
              </div>
            </div>
          </VCard>
        </div>

        <!-- 财务指标 -->
        <div class="column is-6">
          <VCard>
            <template #header>
              <h3 class="title is-6 mb-0">财务指标</h3>
            </template>

            <div class="columns is-multiline">
              <div class="column is-4">
                <p class="has-text-grey is-size-7">总市值</p>
                <p class="has-text-weight-bold">{{ formatMarketCap(stockData.quote.totalMarketCap) }}</p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">总股本</p>
                <p class="has-text-weight-bold">{{ formatNumber(stockData.quote.totalShares) }}亿股</p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">市盈率(PE)</p>
                <p class="has-text-weight-bold">
                  {{ stockData.quote.peTtm ? formatNumber(stockData.quote.peTtm) :
                     (stockData.historicalData.profitTrend.length > 0 && stockData.quote.totalMarketCap
                      ? formatNumber(stockData.quote.totalMarketCap / stockData.historicalData.profitTrend[stockData.historicalData.profitTrend.length - 1].netProfit)
                      : '-') }}
                </p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">去年净利润</p>
                <p class="has-text-weight-bold has-text-success">
                  {{ stockData.historicalData.profitTrend.length > 0
                    ? formatBillion(stockData.historicalData.profitTrend[stockData.historicalData.profitTrend.length - 1].netProfit)
                    : '-' }}
                </p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">股息支付率</p>
                <p class="has-text-weight-bold">{{ formatNumber((stockData.coreIndicators.payoutRatio || 0) * 100) }}%</p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">注销式回购</p>
                <p class="has-text-weight-bold has-text-info">
                  {{ stockData.valuation?.params?.buybackAmount
                    ? formatBillion(stockData.valuation.params.buybackAmount * 100000000)
                    : '0亿' }}
                </p>
              </div>
            </div>
          </VCard>
        </div>
      </div>

      <!-- 估值计算器 -->
      <div class="columns">
        <div class="column is-12">
          <VCard>
            <template #header>
              <h3 class="title is-6 mb-0">估值计算器</h3>
            </template>

            <div class="columns">
              <!-- 参数调整 -->
              <div class="column is-6">
                <div class="mb-5">
                  <label class="label is-small">
                    目标股息率: <strong>{{ targetYield }}%</strong>
                    <span class="has-text-grey is-size-7 ml-2">(越高越严格)</span>
                  </label>
                  <input
                    type="range"
                    v-model.number="targetYield"
                    min="1"
                    max="10"
                    step="0.5"
                    class="slider is-fullwidth is-primary"
                  />
                  <div class="is-flex is-justify-content-space-between is-size-7 has-text-grey">
                    <span>1%</span>
                    <span>10%</span>
                  </div>
                </div>

                <div>
                  <label class="label is-small">
                    增长系数: <strong>{{ growthFactor }}</strong>
                    <span class="has-text-grey is-size-7 ml-2">(1=无增长, 0.8=保守)</span>
                  </label>
                  <input
                    type="range"
                    v-model.number="growthFactor"
                    min="0.5"
                    max="1.5"
                    step="0.05"
                    class="slider is-fullwidth is-info"
                  />
                  <div class="is-flex is-justify-content-space-between is-size-7 has-text-grey">
                    <span>0.5</span>
                    <span>1.5</span>
                  </div>
                </div>
              </div>

              <!-- 估值结果 -->
              <div class="column is-6">
                <div v-if="currentValuation" class="valuation-result p-4 has-background-light" style="border-radius: 8px;">
                  <div class="is-flex is-justify-content-space-between mb-3">
                    <span class="has-text-grey">可接受价格</span>
                    <span class="is-size-4 has-text-weight-bold has-text-primary">
                      ¥{{ formatNumber(currentValuation.acceptablePrice) }}
                    </span>
                  </div>
                  <div class="is-flex is-justify-content-space-between mb-3">
                    <span class="has-text-grey">当前价格</span>
                    <span class="is-size-5">¥{{ formatNumber(currentValuation.currentPrice) }}</span>
                  </div>
                  <hr class="my-3" />
                  <div class="has-text-centered mb-3">
                    <span
                      class="is-size-5 has-text-weight-bold"
                      :class="getValuationClass(currentValuation.isOvervalued)"
                    >
                      {{ currentValuation.isOvervalued ? '高估' : '低估' }}
                      ¥{{ formatNumber(Math.abs(currentValuation.priceDiff)) }}
                    </span>
                  </div>

                  <!-- 计算参数详情（可展开） -->
                  <details class="mt-3">
                    <summary class="has-text-grey is-size-7" style="cursor: pointer;">查看计算详情</summary>
                    <div class="mt-2 pt-2" style="border-top: 1px dashed var(--border);">
                      <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                        <span class="has-text-grey">预计分红</span>
                        <span>{{ formatBillion(currentValuation.params?.expectedDividend) }}</span>
                      </div>
                      <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                        <span class="has-text-grey">回购金额</span>
                        <span class="has-text-info">{{ formatBillion(currentValuation.params?.buybackAmount) }}</span>
                      </div>
                      <div class="is-flex is-justify-content-space-between mb-2 is-size-7">
                        <span class="has-text-grey has-text-weight-bold">总现金回报</span>
                        <span class="has-text-weight-bold">{{ formatBillion(currentValuation.params?.totalReturn) }}</span>
                      </div>
                      <div class="is-flex is-justify-content-space-between is-size-7">
                        <span class="has-text-grey">每股回报</span>
                        <span>¥{{ formatNumber(currentValuation.params?.dividendPerShare) }}</span>
                      </div>
                    </div>
                  </details>
                </div>
                <div v-else class="has-text-centered py-4 has-text-grey">
                  <span v-if="valuationLoading">计算中...</span>
                  <span v-else>暂无估值数据</span>
                </div>
              </div>
            </div>
          </VCard>
        </div>
      </div>

      <!-- 历史数据 -->
      <div class="columns">
        <div class="column is-6">
          <VCard>
            <template #header>
              <h3 class="title is-6 mb-0">净利润趋势</h3>
            </template>

            <table class="table is-fullwidth is-hoverable">
              <thead>
                <tr>
                  <th>年度</th>
                  <th class="has-text-right">营收</th>
                  <th class="has-text-right">净利润</th>
                  <th class="has-text-right">回购金额</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in stockData.historicalData.profitTrend" :key="item.year">
                  <td>{{ item.year }}</td>
                  <td class="has-text-right">{{ formatBillion(item.revenue) }}</td>
                  <td class="has-text-right has-text-success">{{ formatBillion(item.netProfit) }}</td>
                  <td class="has-text-right has-text-info">{{ item.buybackAmount ? formatBillion(item.buybackAmount) : '-' }}</td>
                </tr>
                <tr v-if="stockData.historicalData.profitTrend.length === 0">
                  <td colspan="4" class="has-text-centered has-text-grey">暂无数据</td>
                </tr>
              </tbody>
            </table>
          </VCard>
        </div>

        <div class="column is-6">
          <VCard>
            <template #header>
              <h3 class="title is-6 mb-0">分红历史</h3>
            </template>

            <table class="table is-fullwidth is-hoverable">
              <thead>
                <tr>
                  <th>年度</th>
                  <th class="has-text-right">每股分红</th>
                  <th class="has-text-right">分红总额</th>
                  <th>除权日</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in stockData.historicalData.dividendHistory" :key="item.year">
                  <td>{{ item.year }}</td>
                  <td class="has-text-right has-text-primary">¥{{ formatNumber(item.cashDividend, 4) }}</td>
                  <td class="has-text-right">{{ formatBillion(item.totalAmount) }}</td>
                  <td>{{ item.exDividendDate || '-' }}</td>
                </tr>
                <tr v-if="stockData.historicalData.dividendHistory.length === 0">
                  <td colspan="4" class="has-text-centered has-text-grey">暂无数据</td>
                </tr>
              </tbody>
            </table>
          </VCard>
        </div>
      </div>

      <!-- 健康标签 -->
      <div v-if="stockData.healthFlags && stockData.healthFlags.length > 0" class="columns">
        <div class="column is-12">
          <VCard>
            <template #header>
              <h3 class="title is-6 mb-0">健康标签</h3>
            </template>
            <div class="tags">
              <span v-for="flag in stockData.healthFlags" :key="flag" class="tag is-medium is-light is-primary">
                {{ flag }}
              </span>
            </div>
          </VCard>
        </div>
      </div>

      <!-- 返回按钮 -->
      <div class="has-text-centered mt-5">
        <VButton color="light" icon="feather:arrow-left" @click="$router.push('/app/screen')">
          返回筛选
        </VButton>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.loader {
  display: inline-block;
  width: 32px;
  height: 32px;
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

.slider {
  width: 100%;
  height: 8px;
  border-radius: 4px;
  appearance: none;
  background: var(--border);
  outline: none;

  &::-webkit-slider-thumb {
    appearance: none;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: var(--primary);
    cursor: pointer;
    box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
  }

  &.is-info::-webkit-slider-thumb {
    background: var(--info);
  }
}

.valuation-result {
  min-height: 160px;
}

.table {
  th {
    white-space: nowrap;
    font-weight: 600;
  }

  td {
    vertical-align: middle;
  }
}
</style>
