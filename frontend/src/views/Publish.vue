<template>
  <n-card title="清单生成与导出">
    <n-alert type="info" :show-icon="true" style="margin-bottom: 16px">
      每周一至周四：生成当日清单；每周五：生成当日 + 周六、周日清单。生成清单即锁定该日期数据。
    </n-alert>

    <n-space style="margin-bottom: 12px" align="center" :wrap="true">
      <n-date-picker v-model:value="dateVal" type="date" style="width: 200px" />
      <n-button type="primary" size="small" :loading="publishing" @click="handlePublish" :disabled="dateLocked">
        {{ dateLocked ? '已生成锁定' : '生成并锁定清单' }}
      </n-button>
      <n-button v-if="dateLocked" type="warning" size="small" :loading="unlocking" @click="handleUnlock">
        解锁（允许各部门重新修改）
      </n-button>
      <n-tag v-if="dateLocked" type="warning" round>该日期已锁定</n-tag>
    </n-space>

    <n-divider />

    <!-- 当日数据预览与导出 -->
    <n-space style="margin-bottom: 12px" align="center" :wrap="true">
      <n-button size="small" @click="loadData">刷新预览</n-button>
      <n-button size="small" type="success" :loading="exporting" @click="exportOvertimeExcel">导出加班清单</n-button>
      <n-button size="small" type="success" :loading="exportingShift" @click="exportShiftExcel">导出差班清单</n-button>
      <n-select v-model:value="otType" :options="otTypeOptions" style="width: 140px" />
    </n-space>

    <n-tabs type="line">
      <n-tab-pane name="ot" tab="加班数据">
        <n-data-table :columns="otColumns" :data="otRecords" :loading="loadingOt" size="small" :scroll-x="1000" />
      </n-tab-pane>
      <n-tab-pane name="shift" tab="排班数据">
        <n-data-table :columns="shiftColumns" :data="shiftRecords" :loading="loadingShift" size="small" :scroll-x="900" />
      </n-tab-pane>
      <n-tab-pane name="summary" tab="月度汇总">
        <n-space style="margin-bottom: 12px" align="center">
          <n-date-picker v-model:value="summaryMonth" type="month" style="width: 160px" />
          <n-button size="small" @click="loadSummary">查询</n-button>
          <n-button size="small" type="success" :loading="exportingSummary" @click="exportSummaryExcel">导出汇总Excel</n-button>
        </n-space>
        <n-data-table :columns="summaryColumns" :data="summaryRows" :loading="loadingSummary" size="small" />
      </n-tab-pane>
    </n-tabs>
  </n-card>
</template>

<script setup>
import { ref, computed, onMounted, h } from 'vue'
import dayjs from 'dayjs'
import { createDiscreteApi, NButton, NTag, NSpace } from 'naive-ui'
import {
  publish, listPublishes, unpublish,
  exportOvertime, exportShift,
  monthlySummary, exportMonthlySummary,
  getOvertime, getShifts
} from '../api'

const { message } = createDiscreteApi(['message'])

const dateVal = ref(dayjs().startOf('day').valueOf())
const summaryMonth = ref(dayjs().startOf('month').valueOf())
const otType = ref('')
const publishing = ref(false)
const unlocking = ref(false)
const exporting = ref(false)
const exportingShift = ref(false)
const exportingSummary = ref(false)
const lockedDates = ref(new Set())

const otRecords = ref([])
const shiftRecords = ref([])
const loadingOt = ref(false)
const loadingShift = ref(false)
const summaryRows = ref([])
const loadingSummary = ref(false)

const fmt = (v) => dayjs(v).format('YYYY-MM-DD')
const fmtMonth = (v) => dayjs(v).format('YYYY-MM')
const dateLocked = computed(() => lockedDates.value.has(fmt(dateVal.value)))

const otTypeOptions = [
  { label: '全部类型', value: '' },
  { label: '延时加班', value: '延时加班' },
  { label: '节假日加班', value: '节假日加班' }
]

async function loadLocked() {
  const list = await listPublishes()
  lockedDates.value = new Set(list.map((p) => p.publish_date))
}

async function handlePublish() {
  publishing.value = true
  try {
    await publish({ date: fmt(dateVal.value), ot_type: otType.value || null })
    message.success('清单已生成并锁定')
    await Promise.all([loadLocked(), loadData()])
  } catch (e) {
  } finally {
    publishing.value = false
  }
}

async function handleUnlock() {
  unlocking.value = true
  try {
    await unpublish(fmt(dateVal.value))
    message.success('已解锁，各部门可重新修改')
    await Promise.all([loadLocked(), loadData()])
  } catch (e) {
  } finally {
    unlocking.value = false
  }
}

async function loadData() {
  const params = { ot_date: fmt(dateVal.value) }
  if (otType.value) params.ot_type = otType.value
  const [otData, shiftData] = await Promise.all([
    getOvertime(params),
    getShifts({ shift_date: fmt(dateVal.value) })
  ])
  otRecords.value = otData
  shiftRecords.value = shiftData
}

function downloadBlob(res, fallbackName) {
  const blob = new Blob([res.data])
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = blobName(res.headers?.['content-disposition']) || fallbackName
  a.click()
  URL.revokeObjectURL(url)
}

function blobName(disposition) {
  const m = /filename\*=UTF-8''([^;]+)/.exec(disposition || '')
  if (m) return decodeURIComponent(m[1])
  return 'export.xlsx'
}

async function exportOvertimeExcel() {
  exporting.value = true
  try {
    const params = { ot_date: fmt(dateVal.value) }
    if (otType.value) params.ot_type = otType.value
    const res = await exportOvertime(params)
    downloadBlob(res, `加班表_${fmt(dateVal.value)}.xlsx`)
    message.success('加班清单已导出')
  } catch (e) {
  } finally {
    exporting.value = false
  }
}

async function exportShiftExcel() {
  exportingShift.value = true
  try {
    const res = await exportShift({ shift_date: fmt(dateVal.value) })
    downloadBlob(res, `排班表_${fmt(dateVal.value)}.xlsx`)
    message.success('排班清单已导出')
  } catch (e) {
  } finally {
    exportingShift.value = false
  }
}

async function loadSummary() {
  loadingSummary.value = true
  try {
    const [y, m] = fmtMonth(summaryMonth.value).split('-').map(Number)
    summaryRows.value = await monthlySummary({ year: y, month: m })
  } finally {
    loadingSummary.value = false
  }
}

async function exportSummaryExcel() {
  exportingSummary.value = true
  try {
    const [y, m] = fmtMonth(summaryMonth.value).split('-').map(Number)
    const res = await exportMonthlySummary({ year: y, month: m })
    downloadBlob(res, `月度汇总_${y}-${String(m).padStart(2, '0')}.xlsx`)
    message.success('月度汇总已导出')
  } catch (e) {
  } finally {
    exportingSummary.value = false
  }
}

const otColumns = [
  { title: '日期', key: 'ot_date', render: (r) => fmt(r.ot_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '类型', key: 'ot_type' },
  { title: '本次小时', key: 'hours' },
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
  { title: '工作内容', key: 'work_content' }
]

const summaryColumns = [
  { title: '部门', key: 'department_name' },
  { title: '上半月累计', key: 'half1_total' },
  { title: '下半月累计', key: 'half2_total' },
  { title: '月累计', key: 'month_total' },
  { title: '延时加班', key: 'weekday_hours' },
  { title: '节假日加班', key: 'weekend_hours' },
  { title: '记录数', key: 'record_count' }
]

onMounted(async () => {
  await Promise.all([loadLocked(), loadData(), loadSummary()])
})
</script>
