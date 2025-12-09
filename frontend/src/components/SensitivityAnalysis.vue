<template>
  <div class="sensitivity-analysis">
    <div class="box">
      <h3 class="title is-5 mb-4">敏感性分析 - 目标价矩阵</h3>

      <!-- 参数控制 -->
      <div class="parameters mb-4">
        <div class="columns is-mobile">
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
            <p class="help">1.0=无增长, 0.8=保守, 1.2=乐观</p>
          </div>
          <div class="column">
            <label class="label is-small">目标股息率: {{ (targetYield * 100).toFixed(1) }}%</label>
            <input
              type="range"
              class="slider is-fullwidth"
              v-model.number="targetYield"
              min="0.01"
              max="0.10"
              step="0.005"
            />
            <p class="help">越高越严格</p>
          </div>
        </div>

        <button class="button is-primary is-small" @click="fetchSensitivity" :class="{'is-loading': loading}">
          <span class="icon"><i class="mdi mdi-refresh"></i></span>
          <span>重新计算</span>
        </button>
      </div>

      <!-- 当前股价对比 -->
      <div class="notification is-info is-light mb-4" v-if="data">
        <div class="columns is-mobile">
          <div class="column">
            <p class="heading">当前股价</p>
            <p class="title is-4">¥{{ data.currentPrice?.toFixed(2) }}</p>
          </div>
          <div class="column">
            <p class="heading">基准可接受价格</p>
            <p class="title is-4">¥{{ data.basePrice?.toFixed(2) }}</p>
          </div>
          <div class="column">
            <p class="heading">价差</p>
            <p class="title is-4" :class="priceDiffClass">
              {{ priceDiff > 0 ? '+' : '' }}{{ priceDiff?.toFixed(2) }}
            </p>
          </div>
        </div>
      </div>

      <!-- 热力图 -->
      <div v-if="data && data.targetPriceMatrix" class="heatmap-container">
        <p class="subtitle is-6 mb-2">目标价矩阵 (单位:元)</p>
        <div class="table-container">
          <table class="table is-bordered is-fullwidth sensitivity-table">
            <thead>
              <tr>
                <th class="has-text-centered">净利润变化 \ 支付率变化</th>
                <th v-for="payout in data.payoutVariations" :key="payout" class="has-text-centered">
                  {{ payout > 0 ? '+' : '' }}{{ payout }}%
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, rowIndex) in data.targetPriceMatrix" :key="rowIndex">
                <td class="has-text-centered has-text-weight-bold">
                  {{ data.profitVariations[rowIndex] > 0 ? '+' : '' }}{{ data.profitVariations[rowIndex] }}%
                </td>
                <td
                  v-for="(price, colIndex) in row"
                  :key="colIndex"
                  class="has-text-centered price-cell"
                  :style="getCellStyle(price)"
                  @click="selectPrice(price, rowIndex, colIndex)"
                >
                  {{ price.toFixed(2) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 图例 -->
        <div class="legend mt-3">
          <span class="tag is-success is-light">绿色:低估</span>
          <span class="tag is-warning is-light">黄色:合理</span>
          <span class="tag is-danger is-light">红色:高估</span>
        </div>
      </div>

      <!-- 加载状态 -->
      <div v-else-if="loading" class="has-text-centered py-6">
        <p class="subtitle is-6">计算中...</p>
      </div>

      <!-- 错误提示 -->
      <div v-else-if="error" class="notification is-danger is-light">
        {{ error }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from 'vue'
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
const data = ref(null)
const loading = ref(false)
const error = ref(null)

const priceDiff = computed(() => {
  if (!data.value) return 0
  return data.value.currentPrice - data.value.basePrice
})

const priceDiffClass = computed(() => {
  if (priceDiff.value > 0) return 'has-text-danger'
  if (priceDiff.value < 0) return 'has-text-success'
  return ''
})

// 根据价格与当前价的关系返回颜色
function getCellStyle(price) {
  if (!data.value) return {}

  const currentPrice = data.value.currentPrice
  const ratio = price / currentPrice

  // 价格 < 当前价 * 0.8: 深绿 (严重低估)
  // 价格 < 当前价 * 0.9: 浅绿 (低估)
  // 价格 < 当前价 * 1.1: 黄色 (合理)
  // 价格 < 当前价 * 1.2: 浅红 (高估)
  // 价格 >= 当前价 * 1.2: 深红 (严重高估)

  if (ratio < 0.8) {
    return { backgroundColor: '#00d1b2', color: 'white', fontWeight: 'bold' }
  } else if (ratio < 0.9) {
    return { backgroundColor: '#48c78e', color: 'white' }
  } else if (ratio < 1.1) {
    return { backgroundColor: '#ffe08a', color: '#333' }
  } else if (ratio < 1.2) {
    return { backgroundColor: '#f87171', color: 'white' }
  } else {
    return { backgroundColor: '#f14668', color: 'white', fontWeight: 'bold' }
  }
}

function selectPrice(price, rowIndex, colIndex) {
  const profitChange = data.value.profitVariations[rowIndex]
  const payoutChange = data.value.payoutVariations[colIndex]

  console.log(`选中价格: ¥${price.toFixed(2)} (利润${profitChange}%, 支付率${payoutChange}%)`)

  // 可以添加更多交互,比如弹出详情
}

async function fetchSensitivity() {
  loading.value = true
  error.value = null

  try {
    const response = await axios.get(`/api/analysis/${props.stockCode}/sensitivity`, {
      params: {
        targetYield: targetYield.value,
        growthFactor: growthFactor.value
      }
    })

    data.value = response.data.data
  } catch (err) {
    error.value = err.response?.data?.error?.message || '获取敏感性分析失败'
    console.error('敏感性分析错误:', err)
  } finally {
    loading.value = false
  }
}

// 监听参数变化,自动刷新(防抖)
let debounceTimer = null
watch([targetYield, growthFactor], () => {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    fetchSensitivity()
  }, 500)
})

onMounted(() => {
  fetchSensitivity()
})
</script>

<style scoped>
.sensitivity-analysis {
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

.sensitivity-table {
  font-size: 0.875rem;
}

.sensitivity-table th {
  background: #f5f5f5;
  font-weight: 600;
}

.price-cell {
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.price-cell:hover {
  transform: scale(1.05);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  z-index: 10;
}

.legend {
  display: flex;
  gap: 0.5rem;
  justify-content: center;
}

.heatmap-container {
  overflow-x: auto;
}
</style>
