<template>
  <n-alert
    v-if="deadlines.linkage || deadlines.submit"
    :type="alertType"
    :show-icon="true"
    class="deadline-banner"
  >
    <template #title>
      每日约定 · 联动发起截止 {{ deadlines.linkage?.deadline }} · 审核/提交截止 {{ deadlines.submit?.deadline }}
    </template>
    <div v-if="linkageMsg">{{ linkageMsg }}</div>
    <div v-if="submitMsg">{{ submitMsg }}</div>
  </n-alert>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { getDeadlines } from '../api'

const deadlines = ref({})
let timer = null

const alertType = computed(() => {
  const l = deadlines.value.linkage
  const s = deadlines.value.submit
  if ((l && l.blocked) || (s && s.blocked)) return 'error'
  if ((l && l.past) || (s && s.past)) return 'warning'
  return 'info'
})

const linkageMsg = computed(() => {
  const l = deadlines.value.linkage
  if (!l) return ''
  return `联动发起：${l.message}${l.grace_seconds > 0 ? `（宽限倒计时 ${Math.floor(l.grace_seconds / 60)}分${l.grace_seconds % 60}秒）` : ''}`
})

const submitMsg = computed(() => {
  const s = deadlines.value.submit
  if (!s) return ''
  return `审核提交：${s.message}${s.grace_seconds > 0 ? `（宽限倒计时 ${Math.floor(s.grace_seconds / 60)}分${s.grace_seconds % 60}秒）` : ''}`
})

async function refresh() {
  try {
    deadlines.value = await getDeadlines()
  } catch (e) {
    // 忽略
  }
}

onMounted(() => {
  refresh()
  // 每 10 秒刷新截止状态
  timer = setInterval(refresh, 10000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style scoped>
.deadline-banner {
  margin-bottom: 16px;
}
</style>
