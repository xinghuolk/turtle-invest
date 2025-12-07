<script setup lang="ts">
import { ref, onMounted } from 'vue'
import Layout from '/@src/layouts/landing.vue'
import { stockApi } from '/@src/services/api'

useHead({
  title: '龟龟投资 - 穿透回报率股票筛选',
})

const apiStatus = ref<'loading' | 'success' | 'error'>('loading')
const apiMessage = ref('')

onMounted(async () => {
  try {
    const response = await stockApi.health()
    if (response.success) {
      apiStatus.value = 'success'
      apiMessage.value = `后端服务正常 - 数据库: ${response.services.database}, Redis: ${response.services.redis}`
    }
  } catch (error) {
    apiStatus.value = 'error'
    apiMessage.value = '后端服务连接失败'
    console.error(error)
  }
})
</script>

<template>
  <Layout>
    <div class="hero marketing-hero is-centered is-fullheight">
      <div class="hero-body">
        <div class="container">
          <div class="columns is-vcentered has-text-centered">
            <div class="column">
              <h1 class="title is-1 is-bold">
                龟龟投资
              </h1>
              <h2 class="title is-3 pt-2">
                穿透回报率股票筛选系统
              </h2>
              <h3 class="subtitle is-5 pt-2 light-text">
                基于穿透回报率理念，帮助投资者筛选高质量股票
              </h3>

              <!-- API 状态指示 -->
              <div class="notification mt-4" :class="{
                'is-info': apiStatus === 'loading',
                'is-success': apiStatus === 'success',
                'is-danger': apiStatus === 'error'
              }">
                <span v-if="apiStatus === 'loading'">正在检查后端服务...</span>
                <span v-else>{{ apiMessage }}</span>
              </div>

              <div class="buttons is-centered mt-5">
                <VButton
                  to="/app"
                  color="primary"
                  bold
                  rounded
                  raised
                >
                  开始筛选
                </VButton>
                <VButton
                  color="primary"
                  outlined
                  bold
                  rounded
                  raised
                >
                  了解更多
                </VButton>
              </div>

              <!-- 核心特性 -->
              <div class="columns is-multiline mt-6">
                <div class="column is-4">
                  <div class="box">
                    <h4 class="title is-5">穿透回报率</h4>
                    <p class="subtitle is-6 light-text">
                      核心指标，衡量真实投资回报
                    </p>
                  </div>
                </div>
                <div class="column is-4">
                  <div class="box">
                    <h4 class="title is-5">财务健康评估</h4>
                    <p class="subtitle is-6 light-text">
                      5维度评估企业财务状况
                    </p>
                  </div>
                </div>
                <div class="column is-4">
                  <div class="box">
                    <h4 class="title is-5">分红历史分析</h4>
                    <p class="subtitle is-6 light-text">
                      追踪企业历史分红表现
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Layout>
</template>

<style lang="scss">
.marketing-hero {
  position: relative;

  &.is-centered {
    .hero-body {
      .columns {
        padding-top: 4rem;
      }

      .title {
        margin-top: 0;
      }

      .title,
      .subtitle {
        margin-inline-start: auto;
        margin-inline-end: auto;
      }

      h1 {
        max-width: 880px;
        color: var(--primary);
      }

      h3 {
        max-width: 520px;
      }
    }
  }

  .hero-body {
    .buttons {
      .button {
        min-height: 44px;
        min-width: 140px;
      }
    }

    .box {
      border: 1px solid var(--border);
      border-radius: 0.75rem;
      transition: box-shadow 0.3s;

      &:hover {
        box-shadow: var(--light-box-shadow);
      }
    }

    .notification {
      max-width: 500px;
      margin: 0 auto;
    }
  }
}

.is-dark {
  .marketing-hero {
    &.is-centered {
      background: color-mix(in oklab, var(--landing-xxx), black 2%);

      .hero-body {
        .box {
          border-color: color-mix(in oklab, var(--landing-xxx), white 8%);
          background: color-mix(in oklab, var(--landing-xxx), white 4%);
        }
      }
    }
  }
}
</style>
