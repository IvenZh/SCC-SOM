<template>
  <n-card title="历史回顾">
    <n-alert type="info" :show-icon="true" style="margin-bottom: 16px">
      历史记录永久保存。选择月份回顾过往的加班与排班情况（默认展示最近一个月）。
    </n-alert>

    <n-space style="margin-bottom: 16px" align="center" :wrap="true">
      <n-date-picker v-model:value="monthVal" type="month" style="width: 160px" @update:value="loadAll" />
      <n-select
        v-if="authStore.isManagement"
        v-model:value="deptFilter"
        :options="deptOptions"
        clearable
        placeholder="全部部门"
        style="width: 180px"
        @update:value="loadAll"
      />
      <n-button size="small" @click="loadAll">刷新</n-button>
    </n-space>

    <!-- 月度汇总卡片 -->
    <n-grid :cols="4" :x-gap="16" :y-gap="16" style="margin-bottom: 16px">
      <n-grid-item>
        <n-card><n-statistic label="加班记录数" :value="summary.record_count || 0" /></n-card>
      </n-grid-item>
      <n-grid-item>
        <n-card><n-statistic label="加班人数" :value="summary.people || 0" /></n-card>
      </n-grid-item>
      <n-grid-item>
        <n-card><n-statistic label="总时长(h)" :value="summary.total_hours || 0" /></n-card>
      </n-grid-item>
      <n-grid-item>
        <n-card><n-statistic label="其中周末(h)" :value="summary.weekend_hours || 0" /></n-card>
      </n-grid-item>
    </n-grid>

    <n-tabs type="line">
      <n-tab-pane name="ot" tab="加班记录">
        <n-space vertical style="margin-bottom: 12px">
          <n-space align="center" :wrap="true">
            <n-date-picker v-model:value="monthVal" type="month" style="width: 140px" @update:value="loadAll" />
            <n-select
              v-if="authStore.isManagement"
              v-model:value="deptFilter"
              :options="deptOptions"
              clearable
              placeholder="全部部门"
              style="width: 160px"
              @update:value="loadAll"
            />
            <n-button size="small" @click="loadAll">刷新</n-button>
          </n-space>
          <div class="filter-row">
            <span class="filter-label">按日期筛选</span>
            <n-select
              v-model:value="otDateFilter"
              :options="otDateOptions"
              multiple
              clearable
              placeholder="可多选"
              style="width: 300px"
              @update:value="loadAll"
            />
          </div>
          <div class="filter-row">
            <span class="filter-label">按人员筛选</span>
            <n-select
              v-model:value="otNameFilter"
              :options="nameOptions"
              multiple
              filterable
              clearable
              placeholder="可搜索多选"
              style="width: 300px"
              @update:value="loadAll"
            />
          </div>
        </n-space>
        <n-data-table
          :columns="otColumns"
          :data="otRecords"
          :loading="loadingOt"
          :pagination="{ pageSize: 15 }"
          :scroll-x="1100"
          size="small"
        />
      </n-tab-pane>
      <n-tab-pane name="shift" tab="排班记录">
        <n-space vertical style="margin-bottom: 12px">
          <n-space align="center" :wrap="true">
            <n-date-picker v-model:value="monthVal" type="month" style="width: 140px" @update:value="loadAll" />
            <n-select
              v-if="authStore.isManagement"
              v-model:value="deptFilter"
              :options="deptOptions"
              clearable
              placeholder="全部部门"
              style="width: 160px"
              @update:value="loadAll"
            />
            <n-button size="small" @click="loadAll">刷新</n-button>
          </n-space>
          <div class="filter-row">
            <span class="filter-label">按日期筛选</span>
            <n-select
              v-model:value="shiftDateFilter"
              :options="shiftDateOptions"
              multiple
              clearable
              placeholder="可多选"
              style="width: 300px"
              @update:value="loadAll"
            />
          </div>
          <div class="filter-row">
            <span class="filter-label">按人员筛选</span>
            <n-select
              v-model:value="shiftNameFilter"
              :options="nameOptions"
              multiple
              filterable
              clearable
              placeholder="可搜索多选"
              style="width: 300px"
              @update:value="loadAll"
            />
          </div>
        </n-space>
        <n-data-table
          :columns="shiftColumns"
          :data="shiftRecords"
          :loading="loadingShift"
          :pagination="{ pageSize: 15 }"
          :scroll-x="900"
          size="small"
        />
      </n-tab-pane>
    </n-tabs>
  </n-card>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import dayjs from 'dayjs'
import { useAuthStore } from '../stores/auth'
import {
  getHistoryOvertime, getHistoryShifts, getHistorySummary, getDepartments
} from '../api'

const authStore = useAuthStore()
const monthVal = ref(dayjs().startOf('month').valueOf())
const deptFilter = ref(null)
const departments = ref([])
const otRecords = ref([])
const shiftRecords = ref([])
const summary = ref({})
const loadingOt = ref(false)
const loadingShift = ref(false)

// 多选筛选状态
const otDateFilter = ref([])
const otNameFilter = ref([])
const shiftDateFilter = ref([])
const shiftNameFilter = ref([])
const allDates = ref([])     // 当月加班记录出现的日期（去重）
const allShiftDates = ref([]) // 当月排班记录出现的日期（去重）
const allNames = ref([])     // 当月涉及人员（去重）

const deptOptions = computed(() =>
  departments.value.map((d) => ({ label: d.name, value: d.id }))
)

const otDateOptions = computed(() =>
  allDates.value.map((d) => ({ label: d, value: d }))
)
const shiftDateOptions = computed(() =>
  allShiftDates.value.map((d) => ({ label: d, value: d }))
)
const nameOptions = computed(() =>
  allNames.value.map((n) => ({ label: n, value: n }))
)

const fmt = (v) => dayjs(v).format('YYYY-MM-DD')
const fmtMonth = (v) => dayjs(v).format('YYYY-MM')

async function loadAll() {
  const [y, m] = fmtMonth(monthVal.value).split('-').map(Number)
  const base = { year: y, month: m }
  if (authStore.isManagement && deptFilter.value) {
    base.department_id = deptFilter.value
  }

  // 加班：带筛选参数
  const otParams = { ...base }
  if (otDateFilter.value.length) otParams.dates = otDateFilter.value.join(',')
  if (otNameFilter.value.length) otParams.names = otNameFilter.value.join(',')
  const shiftParams = { ...base }
  if (shiftDateFilter.value.length) shiftParams.dates = shiftDateFilter.value.join(',')
  if (shiftNameFilter.value.length) shiftParams.names = shiftNameFilter.value.join(',')

  // 汇总跟随加班筛选
  const sumParams = { ...base }
  if (otDateFilter.value.length) sumParams.dates = otDateFilter.value.join(',')
  if (otNameFilter.value.length) sumParams.names = otNameFilter.value.join(',')

  const [otData, shiftData, sumData, rawOt, rawShift] = await Promise.all([
    getHistoryOvertime(otParams),
    getHistoryShifts(shiftParams),
    getHistorySummary(sumParams),
    getHistoryOvertime(base),   // 全量（用于构建筛选选项）
    getHistoryShifts(base)
  ])
  otRecords.value = otData
  shiftRecords.value = shiftData
  summary.value = sumData
  allDates.value = [...new Set(rawOt.map((r) => r.ot_date))].sort()
  allShiftDates.value = [...new Set(rawShift.map((r) => r.shift_date))].sort()
  allNames.value = [...new Set([...rawOt.map((r) => r.employee_name), ...rawShift.map((r) => r.employee_name)])].sort()
}

const otColumns = [
  { title: '日期', key: 'ot_date', render: (r) => fmt(r.ot_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '类型', key: 'ot_type' },
  { title: '小时', key: 'hours' },
  { title: '位置', key: 'location' },
  { title: '设备', key: 'workstation' },
  { title: '工作内容', key: 'work_content' },
  { title: '合同号', key: 'contract_no' },
  { title: '状态', key: 'status' }
]

const shiftColumns = [
  { title: '日期', key: 'shift_date', render: (r) => fmt(r.shift_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '班次', key: 'shift' },
  { title: '位置', key: 'location' },
  { title: '设备', key: 'workstation' },
  { title: '工作内容', key: 'work_content' },
  { title: '加班小时', key: 'overtime_hours', render: (r) => r.overtime_hours ?? '' }
]

onMounted(async () => {
  await loadAll()
  if (authStore.isManagement) {
    departments.value = await getDepartments()
  }
})
</script>

<style scoped>
.filter-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.filter-label {
  font-size: 13px;
  color: #666;
  flex-shrink: 0;
  width: 84px;
  text-align: right;
}
</style>
