<template>
  <div class="backtest-panel">
    <div class="box">
      <h3 class="title is-5 mb-4">历史回测 - 估值准确性验证</h3>

      <!-- 参数设置 -->
      <div class="parameters mb-4">
        <div class="columns">
          <div class="column is-half">
            <label class="label is-small">回测年份</label>
            <div class="field has-addons">
              <div class="control is-expanded">
                <div class="select is-fullwidth">
                  <select v-model="selectedYears" multiple size="5">
                    <option v-for="year in availableYears" :key="year" :value="year">
                      {{ year }}年
                    </option>
                  </select>
                </div>
              </div>
            </div>
            <p class="help">按住Ctrl/Cmd可多选</p>
          </div>

          <div class="column">
            <label class="label is-small">增长系数: {{ growthFactor }}</label>
            <input
              type="range"
              class="slider is-fullwidth"
              v-model.number="growthFactor"
              min="0"
              max="2"
              step="0.05"
            />

            <label class="label is-small mt-3">目标股息率: {{ (targetYield * 100).toFixed(1) }}%</label>
            <input
              type="range"
              class="slider is-fullwidth"
              v-model.number="targetYield"
              min="0.01"
              max="0.10"
              step="0.005"
            />
          </div>
        </div>

        <button
          class="button is-primary"
          @click="runBacktest"
          :class="{ 'is-loading': loading }"
          :disabled="selectedYears.length === 0"
        >
          <span class="icon"><i class="mdi mdi-chart-line"></i></span>
          <span>开始回测</span>
        </button>
      </div>

      <!-- 回测结果表格 -->
      <div v-if="results && results.length > 0" class="results-container">
        <p class="subtitle is-6 mb-3">回测结果 ({{ results.length }}个年份)</p>

        <div class="table-container">
          <table class="table is-striped is-hoverable is-fullwidth backtest-table">
            <thead>
              <tr>
                <th>年份</th>
                <th>交易日</th>
                <th class="has-text-right">当时股价</th>
                <th class="has-text-right">计算价格</th>
                <th class="has-text-right">价差</th>
                <th class="has-text-centered">估值判断</th>
                <th class="has-text-right">误差率</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="result in sortedResults" :key="result.year" :class="getRowClass(result)">
                <td><strong>{{ result.year }}</strong></td>
                <td>{{ result.tradeDate || '-' }}</td>
                <td class="has-text-right">
                  {{ result.currentPrice ? '¥' + result.currentPrice.toFixed(2) : '-' }}
                </td>
                <td class="has-text-right">
                  {{ result.acceptablePrice ? '¥' + result.acceptablePrice.toFixed(2) : '-' }}
                </td>
                <td class="has-text-right" :class="getPriceDiffClass(result)">
                  {{ getPriceDiff(result) }}
                </td>
                <td class="has-text-centered">
                  <span v-if="result.isOvervalued === true" class="tag is-danger">高估</span>
                  <span v-else-if="result.isOvervalued === false" class="tag is-success">低估</span>
                  <span v-else class="tag is-light">N/A</span>
                </td>
                <td class="has-text-right">
                  {{ getErrorRate(result) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 统计摘要 -->
        <div class="notification is-info is-light mt-4">
          <h4 class="title is-6">统计摘要</h4>
          <div class="columns is-mobile">
            <div class="column">
              <p class="heading">平均误差率</p>
              <p class="title is-5">{{ avgErrorRate }}%</p>
            </div>
            <div class="column">
              <p class="heading">高估次数</p>
              <p class="title is-5">{{ overvaluedCount }} / {{ validResults }}</p>
            </div>
            <div class="column">
              <p class="heading">低估次数</p>
              <p class="title is-5">{{ undervaluedCount }} / {{ validResults }}</p>
            </div>
          </div>
        </div>

        <!-- 详情展开 -->
        <details class="mt-4">
          <summary class="button is-small is-text">查看计算详情</summary>
          <div class="content mt-3">
            <pre class="code-block">{{ JSON.stringify(results, null, 2) }}</pre>
          </div>
        </details>
      </div>

      <!-- 空状态 -->
      <div v-else-if="!loading && !error" class="has-text-centered py-6">
        <p class="subtitle is-6 has-text-grey">请选择年份并点击"开始回测"</p>
      </div>

      <!-- 加载状态 -->
      <div v-if="loading" class="has-text-centered py-6">
        <p class="subtitle is-6">回测计算中...</p>
        <progress class="progress is-small is-primary" max="100"></progress>
      </div>

      <!-- 错误提示 -->
      <div v-if="error" class="notification is-danger is-light">
        {{ error }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

const props = defineProps({
  stockCode: {
    type: String,
    required: true
  },
  initialTargetYield: {
    type: Number,
    default: 0.05
  },
  initialGrowthFactor: {
    type: Number,
    default: 0.8
  }
})

const targetYield = ref(props.initialTargetYield)
const growthFactor = ref(props.initialGrowthFactor)
const selectedYears = ref([])
const results = ref([])
const loading = ref(false)
const error = ref(null)

// 可用的回测年份 (2019-2023)
const availableYears = computed(() => {
  const currentYear = new Date().getFullYear()
  const years = []
  for (let year = currentYear - 1; year >= 2019; year--) {
    years.push(year)
  }
  return years
})

// 排序后的结果 (按年份降序)
const sortedResults = computed(() => {
  return [...results.value].sort((a, b) => b.year - a.year)
})

// 有效结果数量 (排除错误)
const validResults = computed(() => {
  return results.value.filter((r) => !r.error).length
})

// 高估次数
const overvaluedCount = computed(() => {
  return results.value.filter((r) => r.isOvervalued === true).length
})

// 低估次数
const undervaluedCount = computed(() => {
  return results.value.filter((r) => r.isOvervalued === false).length
})

// 平均误差率
const avgErrorRate = computed(() => {
  const validRates = results.value
    .filter((r) => r.currentPrice && r.acceptablePrice)
    .map((r) => Math.abs((r.currentPrice - r.acceptablePrice) / r.currentPrice) * 100)

  if (validRates.length === 0) return '0.0'

  const avg = validRates.reduce((sum, rate) => sum + rate, 0) / validRates.length
  return avg.toFixed(1)
})

function getRowClass(result) {
  if (result.error) return 'has-background-light'
  return ''
}

function getPriceDiffClass(result) {
  if (result.error || !result.currentPrice || !result.acceptablePrice) return ''

  const diff = result.currentPrice - result.acceptablePrice
  if (diff > 0) return 'has-text-danger'
  if (diff < 0) return 'has-text-success'
  return ''
}

function getPriceDiff(result) {
  if (result.error || !result.currentPrice || !result.acceptablePrice) {
    return result.error || '-'
  }

  const diff = result.currentPrice - result.acceptablePrice
  return (diff > 0 ? '+' : '') + '¥' + diff.toFixed(2)
}

function getErrorRate(result) {
  if (result.error || !result.currentPrice || !result.acceptablePrice) return '-'

  const rate = Math.abs((result.currentPrice - result.acceptablePrice) / result.currentPrice) * 100
  return rate.toFixed(1) + '%'
}

async function runBacktest() {
  if (selectedYears.value.length === 0) return

  loading.value = true
  error.value = null
  results.value = []

  try {
    const response = await axios.post(`/api/analysis/${props.stockCode}/backtest`, {
      years: selectedYears.value,
      targetYield: targetYield.value,
      growthFactor: growthFactor.value
    })

    results.value = response.data.data
  } catch (err) {
    error.value = err.response?.data?.error?.message || '回测失败'
    console.error('回测错误:', err)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  // 默认选择最近3年
  selectedYears.value = availableYears.value.slice(0, 3)
})
</script>

<style scoped>
.backtest-panel {
  margin-top: 1.5rem;
}

.parameters {
  background: #f5f5f5;
  padding: 1rem;
  border-radius: 6px;
}

.slider {
  -webkit-appearance: none;
  width: 100%;
  height: 6px;
  border-radius: 5px;
  background: #d3d3d3;
  outline: none;
  opacity: 0.7;
  transition: opacity 0.2s;
}

.slider:hover {
  opacity: 1;
}

.slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #3273dc;
  cursor: pointer;
}

.slider::-moz-range-thumb {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #3273dc;
  cursor: pointer;
}

.backtest-table {
  font-size: 0.9rem;
}

.backtest-table thead th {
  background: #f5f5f5;
  font-weight: 600;
}

.code-block {
  background: #f5f5f5;
  padding: 1rem;
  border-radius: 4px;
  font-size: 0.75rem;
  max-height: 300px;
  overflow: auto;
}

details summary {
  cursor: pointer;
}
</style>
