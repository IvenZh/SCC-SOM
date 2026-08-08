<template>
  <div>
    <!-- 每日截止时间提示 -->
    <deadline-notice />

    <n-card class="welcome">
      <n-space align="center" justify="space-between">
        <div>
          <h2 style="margin-bottom: 4px">欢迎，{{ authStore.user?.display_name || authStore.user?.username }}</h2>
          <span style="color: #666">{{ authStore.roleLabel }}</span>
        </div>
        <n-tag v-if="isFriday" type="warning" size="large" round>今天是周五：今日 + 周六周日</n-tag>
        <n-tag v-else type="info" size="large" round>今日交付</n-tag>
      </n-space>
    </n-card>

    <!-- 管理部/管理员/车间主任：增强仪表盘 -->
    <template v-if="authStore.isManagement || authStore.role === 'director'">
      <!-- 计数卡片 -->
      <n-grid :cols="4" :x-gap="16" :y-gap="16" style="margin-top: 16px">
        <n-grid-item>
          <n-card><n-statistic label="加班记录" :value="stats.total_overtime || 0" /></n-card>
        </n-grid-item>
        <n-grid-item>
          <n-card><n-statistic label="待主任审批" :value="stats.pending_overtime || 0" /></n-card>
        </n-grid-item>
        <n-grid-item>
          <n-card><n-statistic label="待管理部终审" :value="stats.director_pending_overtime || 0" /></n-card>
        </n-grid-item>
        <n-grid-item>
          <n-card><n-statistic label="中班排班" :value="stats.total_shifts || 0" /></n-card>
        </n-grid-item>
      </n-grid>

      <!-- 周/月/历史 人数与时长 -->
      <n-card title="加班统计（人数 / 时长）" style="margin-top: 16px">
        <n-table :bordered="false" size="small">
          <thead>
            <tr>
              <th>周期</th>
              <th>加班人数</th>
              <th>加班总时长(h)</th>
            </tr>
          </thead>
          <tbody>
            <tr><td>今日</td><td>{{ stats.stats?.today?.people ?? 0 }}</td><td>{{ stats.stats?.today?.hours ?? 0 }}</td></tr>
            <tr><td>本周</td><td>{{ stats.stats?.week?.people ?? 0 }}</td><td>{{ stats.stats?.week?.hours ?? 0 }}</td></tr>
            <tr><td>本月</td><td>{{ stats.stats?.month?.people ?? 0 }}</td><td>{{ stats.stats?.month?.hours ?? 0 }}</td></tr>
            <tr><td>历史累计</td><td>{{ stats.stats?.history?.people ?? 0 }}</td><td>{{ stats.stats?.history?.hours ?? 0 }}</td></tr>
          </tbody>
        </n-table>
      </n-card>

      <!-- 管理部：加班费估算输入 -->
      <n-card v-if="authStore.isManagement" title="加班费估算" style="margin-top: 16px">
        <n-space align="center">
          <span>平均基础时薪：</span>
          <n-input-number v-model:value="baseRate" :min="0" :step="1" style="width: 120px" />
          <span>元/小时</span>
          <n-button size="small" type="primary" :loading="rateSaving" @click="saveRate">保存</n-button>
        </n-space>
        <p style="color:#999;font-size:12px;margin-top:8px">
          加班费估算 = 延时加班小时 × 基础时薪 × 1.5 + 周末加班小时 × 基础时薪 × 2.0
        </p>
        <n-table :bordered="false" size="small" style="margin-top: 10px">
          <thead><tr><th>周期</th><th>人数</th><th>总时长(h)</th><th>周末时长(h)</th><th>加班费估算(元)</th></tr></thead>
          <tbody>
            <tr v-for="row in costRows" :key="row.label">
              <td>{{ row.label }}</td><td>{{ row.people }}</td><td>{{ row.hours }}</td>
              <td>{{ row.weekend_hours }}</td><td><b>{{ row.cost }}</b></td>
            </tr>
          </tbody>
        </n-table>
      </n-card>

      <!-- 管理部：各部门周人数对比 -->
      <n-card v-if="authStore.isManagement" title="各部门本周加班人数" style="margin-top: 16px">
        <div class="bar-chart">
          <div v-for="d in stats.by_department || []" :key="d.department" class="bar-row">
            <span class="bar-label">{{ d.department }}</span>
            <div class="bar-track">
              <div class="bar-fill" :style="{ width: barWidth(d.week?.people || 0) }"></div>
            </div>
            <span class="bar-val">{{ d.week?.people || 0 }} 人</span>
          </div>
        </div>
      </n-card>

      <!-- 主任/管理部：个人加班均衡性 -->
      <n-card title="个人加班时长分布（均衡性）" style="margin-top: 16px">
        <n-space style="margin-bottom: 12px" align="center" :wrap="true">
          <span style="font-size:13px;color:#666">时间维度</span>
          <n-select v-model:value="balancePeriod" :options="periodOptions" style="width: 110px" size="small" @update:value="loadBalance" />
          <span style="font-size:13px;color:#666">人员范围</span>
          <n-select v-model:value="balanceScope" :options="scopeOptions" style="width: 120px" size="small" @update:value="onScopeChange" />
          <template v-if="balanceScope === 'team'">
            <span style="font-size:13px;color:#666">班组</span>
            <n-select
              v-model:value="balanceTeam"
              :options="teamOptions"
              clearable
              placeholder="全部班组"
              style="width: 150px"
              size="small"
              @update:value="loadBalance"
            />
          </template>
        </n-space>
        <n-space style="margin-bottom: 12px" align="center" :wrap="true">
          <n-tag type="info" size="small">平均 {{ balance.avg_hours }} h</n-tag>
          <n-tag size="small">共 {{ balance.count }} 人</n-tag>
          <n-tag size="small" type="warning">总时长 {{ balance.total_hours }} h</n-tag>
          <n-tag size="small" type="error">周末占比 {{ balance.weekend_ratio_total }}%</n-tag>
          <n-tag v-if="authStore.isManagement" size="small" type="success">费用估算 ¥{{ balance.cost_estimate }}</n-tag>
        </n-space>
        <div class="bar-chart">
          <div v-for="e in balance.employees || []" :key="e.name" class="bar-row">
            <span class="bar-label">{{ e.department }} · {{ e.name }}</span>
            <div class="bar-track">
              <!-- 工作日加班（绿色） -->
              <div class="bar-fill bar-weekday" :style="{ width: barWidth(e.total_hours - e.weekend_hours) }"></div>
              <!-- 周末加班（红色，叠加显示） -->
              <div class="bar-fill bar-weekend" :style="{ width: barWidth(e.weekend_hours) }"></div>
            </div>
            <span class="bar-val">{{ e.total_hours }} h</span>
          </div>
        </div>
        <div class="bar-legend">
          <span><i class="dot dot-weekday"></i>工作日加班（1.5倍）</span>
          <span><i class="dot dot-weekend"></i>周末加班（2倍）</span>
        </div>
        <p style="color:#999;font-size:12px;margin-top:8px">
          绿色为工作日加班，红色为周末加班。周末占比 {{ balance.weekend_ratio_total }}%。
        </p>
      </n-card>
    </template>

    <!-- 计划员：本部门快捷入口 -->
    <template v-else>
      <n-grid :cols="2" :x-gap="16" :y-gap="16" style="margin-top: 16px">
        <n-grid-item>
          <n-card title="今日中班排班" @click="go('shifts')" class="clickable">
            <p style="color: #666">录入 / 查看今日中班人员安排</p>
            <n-button size="small" type="primary" ghost>去录入 →</n-button>
          </n-card>
        </n-grid-item>
        <n-grid-item>
          <n-card title="今日加班提报" @click="go('overtime')" class="clickable">
            <p style="color: #666">提报延时 / 节假日加班</p>
            <n-button size="small" type="primary" ghost>去提报 →</n-button>
          </n-card>
        </n-grid-item>
      </n-grid>
      <n-card title="我的部门员工" style="margin-top: 16px">
        <n-data-table :columns="empColumns" :data="myEmployees" :pagination="{ pageSize: 8 }" size="small" />
      </n-card>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import dayjs from 'dayjs'
import { createDiscreteApi } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import { getDashboard, getBalance, getTeams, getEmployees, setSetting } from '../api'
import DeadlineNotice from '../components/DeadlineNotice.vue'

const router = useRouter()
const { message } = createDiscreteApi(['message'])
const authStore = useAuthStore()
const stats = ref({})
const balance = ref({})
const myEmployees = ref([])

// 均衡图筛选
const balancePeriod = ref('month')
const balanceScope = ref('team')
const balanceTeam = ref(null)
const teams = ref([])
const periodOptions = [
  { label: '当周', value: 'week' },
  { label: '当月', value: 'month' },
  { label: '当年', value: 'year' }
]
const scopeOptions = [
  { label: '班组', value: 'team' },
  { label: '全车间', value: 'all' }
]
const teamOptions = computed(() =>
  teams.value.map((t) => ({ label: t, value: t }))
)

// 基础时薪
const baseRate = ref(30)
const rateSaving = ref(false)

const isFriday = dayjs().day() === 5

// 费用估算表格行
const costRows = computed(() => {
  const s = stats.value.stats || {}
  const periods = [
    { label: '今日', key: 'today' },
    { label: '本周', key: 'week' },
    { label: '本月', key: 'month' },
    { label: '历史累计', key: 'history' }
  ]
  return periods.map((p) => {
    const d = s[p.key] || {}
    return {
      label: p.label,
      people: d.people || 0,
      hours: d.hours || 0,
      weekend_hours: d.weekend_hours || 0,
      cost: d.cost_estimate || 0
    }
  })
})

const empColumns = [
  { title: '姓名', key: 'name' },
  { title: '职务', key: 'position' },
  { title: '班组', key: 'team' },
  { title: '工位/设备', key: 'workstation' },
  { title: '工厂', key: 'factory' }
]

function go(name) {
  router.push({ name })
}

async function loadBalance() {
  const params = { period: balancePeriod.value, scope: balanceScope.value }
  if (balanceScope.value === 'team' && balanceTeam.value) {
    params.team = balanceTeam.value
  }
  balance.value = await getBalance(params)
}

function onScopeChange() {
  // 切到全车间时清空班组选择；切到班组时加载班组列表
  if (balanceScope.value === 'all') {
    balanceTeam.value = null
  }
  loadBalance()
}

async function saveRate() {
  rateSaving.value = true
  try {
    await setSetting('base_hourly_rate', String(baseRate.value))
    message.success('已保存基础时薪')
    const [d, b] = await Promise.all([getDashboard(), loadBalance()])
    stats.value = d
  } catch (e) {
  } finally {
    rateSaving.value = false
  }
}

// 条形图宽度：相对最大值
function barWidth(v) {
  const max = getMaxVal()
  if (!max) return '0%'
  return Math.max(3, Math.round((v / max) * 100)) + '%'
}
function getMaxVal() {
  // 对于均衡性图表用 balance 最大；部门图用 by_department 周人数最大
  if (authStore.isManagement && stats.value.by_department?.length && balance.value.employees?.length) {
    return Math.max(
      ...stats.value.by_department.map((d) => d.week?.people || 0),
      ...balance.value.employees.map((e) => e.total_hours)
    )
  }
  const arr = balance.value.employees || []
  return arr.length ? Math.max(...arr.map((e) => e.total_hours)) : 0
}

onMounted(async () => {
  if (authStore.isManagement || authStore.role === 'director') {
    const [d, b] = await Promise.all([getDashboard(), getBalance({ period: 'month', scope: 'all' })])
    stats.value = d
    balance.value = b
    baseRate.value = Number(d.base_rate || 30)
    // 加载本部门班组（主任）/全部班组（管理部）
    try {
      teams.value = await getTeams()
    } catch (e) {
      // 忽略
    }
  } else {
    myEmployees.value = await getEmployees()
  }
})
</script>

<style scoped>
.welcome { background: linear-gradient(135deg, #f0fdf4, #eff6ff); }
.clickable { cursor: pointer; transition: box-shadow .2s; }
.clickable:hover { box-shadow: 0 4px 16px rgba(0,0,0,.08); }
.bar-chart { display: flex; flex-direction: column; gap: 8px; }
.bar-row { display: flex; align-items: center; gap: 10px; }
.bar-label { width: 140px; font-size: 13px; text-align: right; flex-shrink: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.team-tag { color: #999; font-size: 11px; margin-left: 4px; }
.weekend-tag { color: #cf1322; font-size: 11px; margin-left: 4px; }
.bar-track { flex: 1; background: #f0f0f0; border-radius: 4px; height: 18px; overflow: hidden; display: flex; }
.bar-fill { height: 100%; transition: width .3s; }
.bar-weekday { background: #18a058; }
.bar-weekend { background: #e6604a; }
.bar-legend { display: flex; gap: 20px; margin-top: 8px; font-size: 12px; color: #666; }
.bar-legend .dot { display: inline-block; width: 12px; height: 12px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }
.dot-weekday { background: #18a058; }
.dot-weekend { background: #e6604a; }
.bar-val { width: 60px; font-size: 12px; color: #555; flex-shrink: 0; }
</style>
