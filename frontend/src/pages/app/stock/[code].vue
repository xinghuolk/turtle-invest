<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { stockApi } from '/@src/services/api'
import VueApexCharts from 'vue3-apexcharts'
import SensitivityAnalysis from '/@src/components/SensitivityAnalysis.vue'
import BacktestPanel from '/@src/components/BacktestPanel.vue'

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

// 敏感性分析数据
const sensitivityData = ref<any>(null)
const sensitivityLoading = ref(false)

// 加载股票数据
async function loadStockData() {
  loading.value = true
  error.value = null

  try {
    const response = await stockApi.analysis(stockCode.value)
    if (response.success) {
      stockData.value = response.data
      // 加载完基础数据后，加载敏感性分析
      loadSensitivityAnalysis()
    } else {
      error.value = response.error?.message || '加载失败'
    }
  } catch (e: any) {
    error.value = e.message || '网络错误'
  } finally {
    loading.value = false
  }
}

// 加载敏感性分析数据
async function loadSensitivityAnalysis() {
  sensitivityLoading.value = true
  try {
    const response = await stockApi.sensitivity(stockCode.value, {
      targetYield: targetYield.value / 100,
      growthFactor: growthFactor.value
    })
    if (response.success) {
      sensitivityData.value = response.data
    }
  } catch (e) {
    console.error('加载敏感性分析失败:', e)
  } finally {
    sensitivityLoading.value = false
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

// 预设场景
function applyPreset(preset: 'conservative' | 'balanced' | 'optimistic') {
  switch (preset) {
    case 'conservative':
      targetYield.value = 7    // 保守：要求7%股息率
      growthFactor.value = 0.6 // 保守：0.6增长系数
      break
    case 'balanced':
      targetYield.value = 5    // 均衡：要求5%股息率
      growthFactor.value = 0.8 // 均衡：0.8增长系数
      break
    case 'optimistic':
      targetYield.value = 3    // 乐观：要求3%股息率
      growthFactor.value = 1.0 // 乐观：1.0增长系数
      break
  }
}

// 重置为默认值
function resetToDefault() {
  targetYield.value = 5
  growthFactor.value = 0.8
}

// 安全边际百分比
const safetyMargin = computed(() => {
  if (!currentValuation.value?.acceptablePrice || !currentValuation.value?.currentPrice) {
    return null
  }
  return ((currentValuation.value.acceptablePrice - currentValuation.value.currentPrice) / currentValuation.value.currentPrice * 100)
})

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

// 格式化百分比
function formatPercent(value: number | null): string {
  if (value === null || value === undefined) return '-'
  return (value * 100).toFixed(2) + '%'
}

// 增长率样式
function getGrowthClass(value: number | null): string {
  if (value === null || value === undefined) return ''
  if (value > 0.1) return 'has-text-success'
  if (value > 0) return 'has-text-info'
  if (value > -0.1) return 'has-text-warning'
  return 'has-text-danger'
}

// 扣现金PE样式
function getPeExCashClass(value: number | null): string {
  if (value === null || value === undefined) return ''
  if (value < 10) return 'has-text-success'
  if (value < 15) return 'has-text-info'
  if (value < 25) return 'has-text-warning'
  return 'has-text-danger'
}

// 当前估值数据
const currentValuation = computed(() => {
  return customValuation.value || stockData.value?.valuation
})

// 净利润趋势图配置
const profitChartOptions = computed(() => {
  if (!stockData.value?.historicalData?.profitTrend) return null

  const years = stockData.value.historicalData.profitTrend.map((item: any) => item.year.toString())
  const netProfits = stockData.value.historicalData.profitTrend.map((item: any) =>
    item.netProfit ? (item.netProfit / 100000000).toFixed(2) : 0
  )
  const revenues = stockData.value.historicalData.profitTrend.map((item: any) =>
    item.revenue ? (item.revenue / 100000000).toFixed(2) : 0
  )

  return {
    series: [
      { name: '营收', data: revenues },
      { name: '净利润', data: netProfits }
    ],
    chart: {
      type: 'line',
      height: 300,
      toolbar: { show: false }
    },
    colors: ['#7c3aed', '#10b981'],
    stroke: { curve: 'smooth', width: 3 },
    xaxis: { categories: years },
    yaxis: { title: { text: '金额（亿元）' } },
    dataLabels: { enabled: true },
    legend: { position: 'top' }
  }
})

// FCF趋势图配置
const fcfChartOptions = computed(() => {
  if (!stockData.value?.historicalData?.profitTrend) return null

  const years = stockData.value.historicalData.profitTrend.map((item: any) => item.year.toString())
  const fcf = stockData.value.historicalData.profitTrend.map((item: any) =>
    item.freeCashFlow ? (item.freeCashFlow / 100000000).toFixed(2) : 0
  )
  const ocf = stockData.value.historicalData.profitTrend.map((item: any) =>
    item.operatingCashFlow ? (item.operatingCashFlow / 100000000).toFixed(2) : 0
  )

  return {
    series: [
      { name: '经营现金流', data: ocf },
      { name: '自由现金流', data: fcf }
    ],
    chart: {
      type: 'bar',
      height: 300,
      toolbar: { show: false }
    },
    colors: ['#3b82f6', '#06b6d4'],
    plotOptions: {
      bar: { columnWidth: '60%', dataLabels: { position: 'top' } }
    },
    xaxis: { categories: years },
    yaxis: { title: { text: '金额（亿元）' } },
    dataLabels: { enabled: true, offsetY: -20 },
    legend: { position: 'top' }
  }
})

// 分红趋势图配置
const dividendChartOptions = computed(() => {
  if (!stockData.value?.historicalData?.dividendHistory) return null

  const years = stockData.value.historicalData.dividendHistory
    .slice(0, 5)
    .reverse()
    .map((item: any) => item.year.toString())
  const dividends = stockData.value.historicalData.dividendHistory
    .slice(0, 5)
    .reverse()
    .map((item: any) => item.cashDividend ? parseFloat(item.cashDividend).toFixed(4) : 0)

  return {
    series: [{ name: '每股分红', data: dividends }],
    chart: {
      type: 'area',
      height: 300,
      toolbar: { show: false }
    },
    colors: ['#f59e0b'],
    fill: {
      type: 'gradient',
      gradient: { shadeIntensity: 1, opacityFrom: 0.7, opacityTo: 0.3 }
    },
    stroke: { curve: 'smooth', width: 2 },
    xaxis: { categories: years },
    yaxis: { title: { text: '每股分红（元）' } },
    dataLabels: { enabled: true },
    legend: { position: 'top' }
  }
})

// 敏感性分析热力图配置
const heatmapChartOptions = computed(() => {
  if (!sensitivityData.value) return null

  const { profitVariations, payoutVariations, targetPriceMatrix, currentPrice } = sensitivityData.value

  // 准备热力图数据
  const series = profitVariations.map((profitChange: number, rowIndex: number) => ({
    name: `利润${profitChange >= 0 ? '+' : ''}${profitChange}%`,
    data: payoutVariations.map((payoutChange: number, colIndex: number) => {
      const price = targetPriceMatrix[rowIndex][colIndex]
      return {
        x: `派息${payoutChange >= 0 ? '+' : ''}${payoutChange}pp`,
        y: price ? price.toFixed(2) : 0
      }
    })
  }))

  return {
    series,
    chart: {
      type: 'heatmap',
      height: 400,
      toolbar: { show: false }
    },
    dataLabels: {
      enabled: true,
      style: { fontSize: '11px', fontWeight: 'bold' }
    },
    colors: ['#008FFB'],
    xaxis: {
      type: 'category',
      title: { text: '派息率变化（百分点）' }
    },
    yaxis: {
      title: { text: '' }
    },
    plotOptions: {
      heatmap: {
        shadeIntensity: 0.5,
        colorScale: {
          ranges: [
            { from: 0, to: currentPrice * 0.7, color: '#00A100', name: '严重低估' },
            { from: currentPrice * 0.7, to: currentPrice * 0.85, color: '#128FD9', name: '低估' },
            { from: currentPrice * 0.85, to: currentPrice * 1.15, color: '#FFB200', name: '合理' },
            { from: currentPrice * 1.15, to: currentPrice * 1.5, color: '#FF4560', name: '高估' },
            { from: currentPrice * 1.5, to: currentPrice * 10, color: '#B00020', name: '严重高估' }
          ]
        }
      }
    },
    tooltip: {
      y: {
        formatter: (value: number) => `¥${value.toFixed(2)}`
      }
    },
    title: {
      text: `当前价格: ¥${currentPrice?.toFixed(2) || '-'}`,
      align: 'center',
      style: { fontSize: '14px', fontWeight: 'normal' }
    }
  }
})

// 监听参数变化
watch([targetYield, growthFactor], () => {
  if (stockData.value) {
    recalculateValuation()
    loadSensitivityAnalysis()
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
              <div class="column is-4">
                <p class="has-text-grey is-size-7">扣现金PE</p>
                <p class="has-text-weight-bold" :class="getPeExCashClass(stockData.coreIndicators.peExCash)">
                  {{ stockData.coreIndicators.peExCash ? formatNumber(stockData.coreIndicators.peExCash) : '-' }}
                </p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">营收增长率(3年)</p>
                <p class="has-text-weight-bold" :class="getGrowthClass(stockData.coreIndicators.revenueGrowth3y)">
                  {{ stockData.coreIndicators.revenueGrowth3y != null
                    ? formatPercent(stockData.coreIndicators.revenueGrowth3y)
                    : '-' }}
                </p>
              </div>
              <div class="column is-4">
                <p class="has-text-grey is-size-7">利润增长率(3年)</p>
                <p class="has-text-weight-bold" :class="getGrowthClass(stockData.coreIndicators.profitGrowth3y)">
                  {{ stockData.coreIndicators.profitGrowth3y != null
                    ? formatPercent(stockData.coreIndicators.profitGrowth3y)
                    : '-' }}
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
                <!-- 预设场景按钮 -->
                <div class="field is-grouped mb-4">
                  <p class="control">
                    <button class="button is-small is-success is-light" @click="applyPreset('conservative')">
                      <span class="icon"><i class="fas fa-shield-alt"></i></span>
                      <span>保守</span>
                    </button>
                  </p>
                  <p class="control">
                    <button class="button is-small is-info is-light" @click="applyPreset('balanced')">
                      <span class="icon"><i class="fas fa-balance-scale"></i></span>
                      <span>均衡</span>
                    </button>
                  </p>
                  <p class="control">
                    <button class="button is-small is-warning is-light" @click="applyPreset('optimistic')">
                      <span class="icon"><i class="fas fa-rocket"></i></span>
                      <span>乐观</span>
                    </button>
                  </p>
                  <p class="control">
                    <button class="button is-small" @click="resetToDefault">
                      <span class="icon"><i class="fas fa-redo"></i></span>
                      <span>重置</span>
                    </button>
                  </p>
                </div>

                <div class="mb-5">
                  <label class="label is-small">
                    目标股息率: <strong class="has-text-primary">{{ targetYield }}%</strong>
                    <span class="has-text-grey is-size-7 ml-2">(投资回报要求)</span>
                  </label>
                  <input
                    type="range"
                    v-model.number="targetYield"
                    min="1"
                    max="10"
                    step="0.5"
                    class="slider is-fullwidth is-primary"
                  />
                  <div class="is-flex is-justify-content-space-between is-size-7 has-text-grey mt-1">
                    <span>1% (宽松)</span>
                    <span>10% (严格)</span>
                  </div>
                </div>

                <div>
                  <label class="label is-small">
                    增长系数: <strong class="has-text-info">{{ growthFactor }}</strong>
                    <span class="has-text-grey is-size-7 ml-2">(对未来利润预期)</span>
                  </label>
                  <input
                    type="range"
                    v-model.number="growthFactor"
                    min="0.5"
                    max="1.5"
                    step="0.05"
                    class="slider is-fullwidth is-info"
                  />
                  <div class="is-flex is-justify-content-space-between is-size-7 has-text-grey mt-1">
                    <span>0.5 (悲观)</span>
                    <span>0.8 (保守)</span>
                    <span>1.0 (中性)</span>
                    <span>1.5 (乐观)</span>
                  </div>
                </div>

                <!-- 预设说明 -->
                <div class="notification is-light is-info mt-4 p-3">
                  <p class="is-size-7">
                    <strong>💡 提示：</strong>保守场景适用于高风险行业或周期性股票；均衡场景适用于稳健成长股；乐观场景适用于高成长性股票。
                  </p>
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

                  <!-- 估值判断 -->
                  <div class="has-text-centered mb-3">
                    <div
                      class="p-3"
                      :style="{
                        backgroundColor: currentValuation.isOvervalued ? '#ffe0e0' : '#e0ffe0',
                        borderRadius: '8px'
                      }"
                    >
                      <p class="is-size-7 has-text-grey mb-1">估值判断</p>
                      <p class="is-size-4 has-text-weight-bold" :class="getValuationClass(currentValuation.isOvervalued)">
                        {{ currentValuation.isOvervalued ? '⚠️ 高估' : '✅ 低估' }}
                      </p>
                      <p class="is-size-6 has-text-weight-semibold">
                        ¥{{ formatNumber(Math.abs(currentValuation.priceDiff)) }}
                      </p>
                    </div>
                  </div>

                  <!-- 安全边际 -->
                  <div v-if="safetyMargin !== null" class="mb-3">
                    <div class="is-flex is-justify-content-space-between mb-2">
                      <span class="is-size-7 has-text-grey">安全边际</span>
                      <span
                        class="is-size-6 has-text-weight-bold"
                        :class="safetyMargin > 0 ? 'has-text-success' : 'has-text-danger'"
                      >
                        {{ safetyMargin > 0 ? '+' : '' }}{{ formatNumber(safetyMargin) }}%
                      </span>
                    </div>
                    <progress
                      class="progress"
                      :class="safetyMargin > 0 ? 'is-success' : 'is-danger'"
                      :value="Math.min(Math.abs(safetyMargin), 100)"
                      max="100"
                    ></progress>
                    <p class="is-size-7 has-text-grey has-text-centered mt-1">
                      {{ safetyMargin > 30 ? '安全边际充足' : safetyMargin > 0 ? '有一定安全边际' : '无安全边际，谨慎投资' }}
                    </p>
                  </div>

                  <!-- 计算参数详情（可展开） -->
                  <details class="mt-3">
                    <summary class="has-text-grey is-size-7" style="cursor: pointer;">
                      <strong>查看计算详情</strong> ▼
                    </summary>
                    <div class="mt-3 pt-3" style="border-top: 1px dashed var(--border);">
                      <p class="is-size-7 has-text-grey mb-3">
                        <strong>穿透回报率计算逻辑：</strong>
                      </p>

                      <!-- 步骤1：净利润基础 -->
                      <div class="mb-3 p-2" style="background-color: #fafafa; border-radius: 4px;">
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">① 最新年度净利润</span>
                          <span>{{
                            stockData.historicalData.profitTrend.length > 0
                              ? formatBillion(stockData.historicalData.profitTrend[stockData.historicalData.profitTrend.length - 1].netProfit)
                              : '-'
                          }}</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">② 增长系数</span>
                          <span class="has-text-info">{{ currentValuation.params?.growthFactor }}</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between is-size-7">
                          <span class="has-text-grey has-text-weight-bold">= 保守净利润</span>
                          <span class="has-text-weight-bold">{{ formatBillion(currentValuation.params?.conservativeProfit * 100000000) }}</span>
                        </div>
                      </div>

                      <!-- 步骤2：分红计算 -->
                      <div class="mb-3 p-2" style="background-color: #fafafa; border-radius: 4px;">
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">③ 股息支付率</span>
                          <span>{{ formatNumber(stockData.coreIndicators.payoutRatio * 100) }}%</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between is-size-7">
                          <span class="has-text-grey has-text-weight-bold">= 预计分红</span>
                          <span class="has-text-weight-bold">{{ formatBillion(currentValuation.params?.expectedDividend * 100000000) }}</span>
                        </div>
                      </div>

                      <!-- 步骤3：总回报 -->
                      <div class="mb-3 p-2" style="background-color: #fff3cd; border-radius: 4px;">
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">预计分红</span>
                          <span>{{ formatBillion(currentValuation.params?.expectedDividend * 100000000) }}</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">④ 注销式回购</span>
                          <span class="has-text-info">{{ formatBillion(currentValuation.params?.buybackAmount * 100000000) }}</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between is-size-7">
                          <span class="has-text-grey has-text-weight-bold">= 总现金回报</span>
                          <span class="has-text-weight-bold has-text-success">{{ formatBillion(currentValuation.params?.totalReturn * 100000000) }}</span>
                        </div>
                      </div>

                      <!-- 步骤4：可接受价格 -->
                      <div class="mb-2 p-2" style="background-color: #e7f3ff; border-radius: 4px;">
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">⑤ 总股本</span>
                          <span>{{ formatNumber(stockData.quote.totalShares) }}亿股</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">= 每股回报</span>
                          <span>¥{{ formatNumber(currentValuation.params?.dividendPerShare) }}</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between mb-1 is-size-7">
                          <span class="has-text-grey">⑥ 目标股息率</span>
                          <span class="has-text-info">{{ formatNumber(currentValuation.params?.targetYield * 100) }}%</span>
                        </div>
                        <div class="is-flex is-justify-content-space-between is-size-7">
                          <span class="has-text-grey has-text-weight-bold">= 可接受价格</span>
                          <span class="has-text-weight-bold has-text-primary is-size-6">¥{{ formatNumber(currentValuation.acceptablePrice) }}</span>
                        </div>
                      </div>

                      <p class="is-size-7 has-text-grey-light mt-2" style="font-style: italic;">
                        公式：可接受价格 = (保守净利润 × 支付率 + 回购) / 总股本 / 目标股息率
                      </p>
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
      <!-- 趋势图 -->
      <div class="columns">
        <div class="column is-12">
          <VCard>
            <template #header>
              <h3 class="title is-5 mb-0">财务趋势分析</h3>
            </template>

            <div class="columns is-multiline">
              <!-- 净利润与营收趋势 -->
              <div class="column is-6">
                <h4 class="title is-6 has-text-primary mb-3">净利润与营收趋势</h4>
                <VueApexCharts
                  v-if="profitChartOptions"
                  type="line"
                  height="300"
                  :options="profitChartOptions"
                  :series="profitChartOptions.series"
                />
                <div v-else class="has-text-centered py-5 has-text-grey">暂无数据</div>
              </div>

              <!-- 现金流趋势 -->
              <div class="column is-6">
                <h4 class="title is-6 has-text-info mb-3">现金流趋势</h4>
                <VueApexCharts
                  v-if="fcfChartOptions"
                  type="bar"
                  height="300"
                  :options="fcfChartOptions"
                  :series="fcfChartOptions.series"
                />
                <div v-else class="has-text-centered py-5 has-text-grey">暂无数据</div>
              </div>

              <!-- 分红趋势 -->
              <div class="column is-12">
                <h4 class="title is-6 has-text-warning mb-3">分红趋势（近5年）</h4>
                <VueApexCharts
                  v-if="dividendChartOptions"
                  type="area"
                  height="300"
                  :options="dividendChartOptions"
                  :series="dividendChartOptions.series"
                />
                <div v-else class="has-text-centered py-5 has-text-grey">暂无数据</div>
              </div>
            </div>
          </VCard>
        </div>
      </div>

      <!-- 敏感性分析热力图 -->
      <div class="columns">
        <div class="column is-12">
          <VCard>
            <template #header>
              <div class="is-flex is-justify-content-space-between is-align-items-center">
                <h3 class="title is-5 mb-0">敏感性分析 - 目标价矩阵</h3>
                <span v-if="sensitivityLoading" class="tag is-loading">加载中...</span>
              </div>
            </template>

            <div v-if="heatmapChartOptions">
              <div class="content mb-4">
                <p class="is-size-7 has-text-grey">
                  <strong>说明：</strong>展示不同利润增长率和派息率假设下的目标价格。颜色越绿表示越低估，越红表示越高估。
                </p>
                <div class="tags">
                  <span class="tag is-success is-light">严重低估 (&lt;70%)</span>
                  <span class="tag is-info is-light">低估 (70%-85%)</span>
                  <span class="tag is-warning is-light">合理 (85%-115%)</span>
                  <span class="tag is-danger is-light">高估 (115%-150%)</span>
                  <span class="tag is-danger">严重高估 (&gt;150%)</span>
                </div>
              </div>

              <VueApexCharts
                type="heatmap"
                height="400"
                :options="heatmapChartOptions"
                :series="heatmapChartOptions.series"
              />

              <!-- 基准价格说明 -->
              <div v-if="sensitivityData" class="mt-4 p-3" style="background-color: #f5f5f5; border-radius: 4px;">
                <div class="columns is-mobile">
                  <div class="column">
                    <p class="is-size-7 has-text-grey mb-1">基准目标价</p>
                    <p class="is-size-5 has-text-weight-bold has-text-primary">
                      ¥{{ formatNumber(sensitivityData.basePrice) }}
                    </p>
                  </div>
                  <div class="column">
                    <p class="is-size-7 has-text-grey mb-1">当前价格</p>
                    <p class="is-size-5 has-text-weight-bold">
                      ¥{{ formatNumber(sensitivityData.currentPrice) }}
                    </p>
                  </div>
                  <div class="column">
                    <p class="is-size-7 has-text-grey mb-1">价格差异</p>
                    <p
                      class="is-size-5 has-text-weight-bold"
                      :class="sensitivityData.currentPrice > sensitivityData.basePrice ? 'has-text-danger' : 'has-text-success'"
                    >
                      {{ sensitivityData.currentPrice > sensitivityData.basePrice ? '高估' : '低估' }}
                      ¥{{ formatNumber(Math.abs(sensitivityData.currentPrice - sensitivityData.basePrice)) }}
                    </p>
                  </div>
                  <div class="column">
                    <p class="is-size-7 has-text-grey mb-1">偏离比例</p>
                    <p
                      class="is-size-5 has-text-weight-bold"
                      :class="sensitivityData.currentPrice > sensitivityData.basePrice ? 'has-text-danger' : 'has-text-success'"
                    >
                      {{ formatNumber((sensitivityData.currentPrice / sensitivityData.basePrice - 1) * 100) }}%
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div v-else-if="sensitivityLoading" class="has-text-centered py-6">
              <span class="loader is-loading"></span>
              <p class="mt-4 has-text-grey">正在分析...</p>
            </div>

            <div v-else class="has-text-centered py-6 has-text-grey">
              暂无敏感性分析数据
            </div>
          </VCard>
        </div>
      </div>

      <!-- 历史数据表格 -->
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

      <!-- 敏感性分析 -->
      <div class="columns">
        <div class="column is-12">
          <SensitivityAnalysis
            :stock-code="stockCode"
            :initial-target-yield="0.05"
            :initial-growth-factor="0.8"
          />
        </div>
      </div>

      <!-- 历史回测 -->
      <div class="columns">
        <div class="column is-12">
          <BacktestPanel
            :stock-code="stockCode"
            :initial-target-yield="0.05"
            :initial-growth-factor="0.8"
          />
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
