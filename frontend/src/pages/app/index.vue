<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { stockApi } from '/@src/services/api'

const pageTitle = useVueroContext<string>('page-title')

// 统计数据
const stats = ref({
  totalStocks: 0,
  avgDividendYield: 0,
  avgHealthScore: 0,
  highYieldCount: 0,
})

// 热门股票（按股息率排序）
const topStocks = ref<any[]>([])
const loading = ref(true)

onMounted(async () => {
  pageTitle.value = '概览'

  try {
    // 获取所有股票
    const response = await stockApi.screen({
      page: 1,
      page_size: 100,
      sort_by: 'dividend_yield',
      sort_order: 'DESC',
    })

    if (response.success) {
      const stocks = response.data.stocks
      stats.value.totalStocks = response.data.total

      // 计算平均股息率
      const dividendYields = stocks.filter((s: any) => s.dividendYield).map((s: any) => s.dividendYield)
      if (dividendYields.length > 0) {
        stats.value.avgDividendYield = dividendYields.reduce((a: number, b: number) => a + b, 0) / dividendYields.length
      }

      // 计算平均健康分
      const healthScores = stocks.filter((s: any) => s.healthScores?.total).map((s: any) => s.healthScores.total)
      if (healthScores.length > 0) {
        stats.value.avgHealthScore = healthScores.reduce((a: number, b: number) => a + b, 0) / healthScores.length
      }

      // 高股息股票数量（>3%）
      stats.value.highYieldCount = stocks.filter((s: any) => s.dividendYield && s.dividendYield >= 3).length

      // 取前5只热门股票
      topStocks.value = stocks.slice(0, 5)
    }
  } catch (error) {
    console.error('加载数据失败:', error)
  } finally {
    loading.value = false
  }
})

function formatNumber(value: number | null, decimals = 2): string {
  if (value === null || value === undefined) return '-'
  return value.toFixed(decimals)
}
</script>

<template>
  <div class="page-content-inner">
    <!-- 统计卡片 -->
    <div class="columns is-multiline">
      <div class="column is-3">
        <VCard>
          <div class="stat-card">
            <div class="stat-icon has-background-primary">
              <i class="iconify" data-icon="lucide:bar-chart-2"></i>
            </div>
            <div class="stat-content">
              <h3 class="stat-value">{{ stats.totalStocks }}</h3>
              <p class="stat-label">股票总数</p>
            </div>
          </div>
        </VCard>
      </div>

      <div class="column is-3">
        <VCard>
          <div class="stat-card">
            <div class="stat-icon has-background-success">
              <i class="iconify" data-icon="lucide:percent"></i>
            </div>
            <div class="stat-content">
              <h3 class="stat-value">{{ formatNumber(stats.avgDividendYield) }}%</h3>
              <p class="stat-label">平均股息率</p>
            </div>
          </div>
        </VCard>
      </div>

      <div class="column is-3">
        <VCard>
          <div class="stat-card">
            <div class="stat-icon has-background-info">
              <i class="iconify" data-icon="lucide:heart-pulse"></i>
            </div>
            <div class="stat-content">
              <h3 class="stat-value">{{ formatNumber(stats.avgHealthScore, 0) }}</h3>
              <p class="stat-label">平均健康分</p>
            </div>
          </div>
        </VCard>
      </div>

      <div class="column is-3">
        <VCard>
          <div class="stat-card">
            <div class="stat-icon has-background-warning">
              <i class="iconify" data-icon="lucide:trophy"></i>
            </div>
            <div class="stat-content">
              <h3 class="stat-value">{{ stats.highYieldCount }}</h3>
              <p class="stat-label">高股息股票(>3%)</p>
            </div>
          </div>
        </VCard>
      </div>
    </div>

    <!-- 热门股票 -->
    <div class="columns mt-4">
      <div class="column is-12">
        <VCard>
          <template #header>
            <div class="is-flex is-justify-content-space-between is-align-items-center">
              <h3 class="title is-5 mb-0">高股息股票 TOP5</h3>
              <VButton to="/app/screen" color="primary" outlined>
                查看全部
              </VButton>
            </div>
          </template>

          <div v-if="loading" class="has-text-centered py-6">
            <p class="has-text-grey">加载中...</p>
          </div>

          <div v-else class="table-container">
            <table class="table is-hoverable is-fullwidth">
              <thead>
                <tr>
                  <th>代码</th>
                  <th>名称</th>
                  <th>市场</th>
                  <th>行业</th>
                  <th class="has-text-right">股息率</th>
                  <th class="has-text-right">健康分</th>
                  <th>标签</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="stock in topStocks" :key="stock.stockCode">
                  <td>{{ stock.stockCode }}</td>
                  <td><strong>{{ stock.stockName }}</strong></td>
                  <td>
                    <span class="tag" :class="stock.market === 'HK' ? 'is-danger' : 'is-info'">
                      {{ stock.market }}
                    </span>
                  </td>
                  <td>{{ stock.industryL1 || '-' }}</td>
                  <td class="has-text-right">
                    <span class="has-text-success has-text-weight-bold">
                      {{ formatNumber(stock.dividendYield) }}%
                    </span>
                  </td>
                  <td class="has-text-right">
                    <span class="has-text-weight-bold">
                      {{ stock.healthScores?.total || '-' }}
                    </span>
                  </td>
                  <td>
                    <div class="tags">
                      <span
                        v-for="flag in (stock.healthFlags || []).slice(0, 2)"
                        :key="flag"
                        class="tag is-small is-light"
                      >
                        {{ flag === 'high_dividend_yield' ? '高股息' :
                           flag === 'stable_dividend' ? '稳定分红' :
                           flag === 'high_roe' ? '高ROE' :
                           flag === 'high_penetrating_yield' ? '高穿透' : flag }}
                      </span>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </VCard>
      </div>
    </div>

    <!-- 快速入口 -->
    <div class="columns mt-4">
      <div class="column is-6">
        <VCard>
          <template #header>
            <h3 class="title is-5 mb-0">快速筛选</h3>
          </template>

          <div class="quick-links">
            <RouterLink to="/app/screen?min_dividend_yield=3" class="quick-link-item">
              <div class="quick-link-icon has-background-success">
                <i class="iconify" data-icon="lucide:trending-up"></i>
              </div>
              <div class="quick-link-content">
                <h4>高股息股票</h4>
                <p>股息率 >= 3%</p>
              </div>
            </RouterLink>

            <RouterLink to="/app/screen?min_health_score=60" class="quick-link-item">
              <div class="quick-link-icon has-background-info">
                <i class="iconify" data-icon="lucide:shield-check"></i>
              </div>
              <div class="quick-link-content">
                <h4>健康优质股</h4>
                <p>健康分 >= 60</p>
              </div>
            </RouterLink>

            <RouterLink to="/app/screen?market=HK" class="quick-link-item">
              <div class="quick-link-icon has-background-danger">
                <i class="iconify" data-icon="lucide:globe"></i>
              </div>
              <div class="quick-link-content">
                <h4>港股筛选</h4>
                <p>港股通标的</p>
              </div>
            </RouterLink>
          </div>
        </VCard>
      </div>

      <div class="column is-6">
        <VCard>
          <template #header>
            <h3 class="title is-5 mb-0">关于系统</h3>
          </template>

          <div class="content">
            <p>
              <strong>龟龟投资</strong> 是基于穿透回报率理念的股票筛选系统，
              帮助投资者发现真正有价值的投资标的。
            </p>

            <h4 class="is-size-6 mt-4">核心指标</h4>
            <ul>
              <li><strong>穿透回报率</strong>：所有者盈余 / 市值，反映真实投资回报</li>
              <li><strong>股息率</strong>：现金分红 / 股价，衡量分红收益</li>
              <li><strong>健康评分</strong>：5维度财务健康综合评估</li>
            </ul>
          </div>
        </VCard>
      </div>
    </div>
  </div>
</template>

<style lang="scss" scoped>
.stat-card {
  display: flex;
  align-items: center;
  gap: 1rem;

  .stat-icon {
    width: 48px;
    height: 48px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;

    .iconify {
      font-size: 24px;
      color: white;
    }
  }

  .stat-content {
    .stat-value {
      font-size: 1.5rem;
      font-weight: 700;
      margin: 0;
      line-height: 1.2;
    }

    .stat-label {
      color: var(--light-text);
      font-size: 0.85rem;
      margin: 0;
    }
  }
}

.quick-links {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.quick-link-item {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding: 0.75rem;
  border-radius: 8px;
  background: var(--widget-grey);
  transition: background 0.2s;

  &:hover {
    background: var(--widget-grey-dark-1);
  }

  .quick-link-icon {
    width: 40px;
    height: 40px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;

    .iconify {
      font-size: 20px;
      color: white;
    }
  }

  .quick-link-content {
    h4 {
      font-size: 0.95rem;
      font-weight: 600;
      margin: 0;
    }

    p {
      font-size: 0.8rem;
      color: var(--light-text);
      margin: 0;
    }
  }
}

.table {
  th {
    white-space: nowrap;
    background: var(--widget-grey-dark-1);
  }

  td {
    vertical-align: middle;
  }
}
</style>
