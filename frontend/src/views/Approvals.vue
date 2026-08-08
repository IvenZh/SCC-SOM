<template>
  <n-card title="审批中心">
    <n-alert v-if="authStore.isManagement" type="info" :show-icon="true" style="margin-bottom: 16px">
      超限记录流程：车间主任初审 → 生产管理部终审 → 计入累计。此处为「待管理部终审」的加班记录。
    </n-alert>
    <n-alert v-else type="info" :show-icon="true" style="margin-bottom: 16px">
      未超限的加班可直接通过（计入累计）；超个人限额或超部门人数额度的记录，初审通过后将转交生产管理部终审。
    </n-alert>

    <n-tabs type="line" v-model:value="tab">
      <!-- 加班审批 -->
      <n-tab-pane name="overtime" :tab="authStore.isManagement ? '加班终审（待管理部终审）' : '加班审批'">
        <n-space style="margin-bottom: 12px" align="center" :wrap="true">
          <n-date-picker v-model:value="dateVal" type="date" style="width: 200px" />
          <n-select
            v-model:value="statusFilter"
            :options="statusOptions"
            style="width: 160px"
          />
          <n-button size="small" @click="load">刷新</n-button>
        </n-space>
        <n-data-table
          :columns="columns"
          :data="records"
          :loading="loading"
          :pagination="{ pageSize: 15 }"
          :scroll-x="1300"
          size="small"
        />
      </n-tab-pane>

      <!-- 排班审批 -->
      <n-tab-pane name="shift" tab="排班审批">
        <n-space style="margin-bottom: 12px" align="center">
          <n-date-picker v-model:value="dateVal" type="date" style="width: 200px" />
          <n-button size="small" @click="loadShifts">刷新</n-button>
        </n-space>
        <n-data-table
          :columns="shiftColumns"
          :data="shiftRecords"
          :loading="shiftLoading"
          :pagination="{ pageSize: 15 }"
          :scroll-x="1000"
          size="small"
        />
      </n-tab-pane>
    </n-tabs>
  </n-card>
</template>

<script setup>
import { ref, computed, onMounted, h, watch } from 'vue'
import dayjs from 'dayjs'
import { createDiscreteApi, NButton, NSpace, NTag } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import { getOvertime, approveOvertime, getShifts } from '../api'

const { message } = createDiscreteApi(['message'])
const authStore = useAuthStore()

const tab = ref('overtime')
const dateVal = ref(dayjs().startOf('day').valueOf())
const records = ref([])
const loading = ref(false)
const shiftRecords = ref([])
const shiftLoading = ref(false)

const fmt = (v) => dayjs(v).format('YYYY-MM-DD')

// 管理部终审：默认看「待管理部终审」；主任初审：默认看「待审批」
const statusOptions = computed(() => {
  if (authStore.isManagement) {
    return [
      { label: '待管理部终审', value: '待管理部终审' },
      { label: '待审批', value: '待审批' },
      { label: '已审批', value: '已审批' },
      { label: '已驳回', value: '已驳回' }
    ]
  }
  return [
    { label: '待审批', value: '待审批' },
    { label: '待管理部终审', value: '待管理部终审' },
    { label: '已审批', value: '已审批' },
    { label: '已驳回', value: '已驳回' }
  ]
})
const statusFilter = ref('')

const deptScope = computed(() => authStore.user?.department_id)

async function load() {
  loading.value = true
  try {
    const params = { ot_date: fmt(dateVal.value) }
    if (statusFilter.value) params.status = statusFilter.value
    if (!authStore.isManagement) {
      params.department_id = deptScope.value
    }
    records.value = await getOvertime(params)
  } finally {
    loading.value = false
  }
}

async function loadShifts() {
  shiftLoading.value = true
  try {
    const params = { shift_date: fmt(dateVal.value) }
    if (!authStore.isManagement) {
      params.department_id = deptScope.value
    }
    shiftRecords.value = await getShifts(params)
  } finally {
    shiftLoading.value = false
  }
}

async function approve(row, pass) {
  try {
    await approveOvertime(row.id, { approve: pass, comment: '' })
    message.success(pass ? '已通过' : '已驳回')
    await load()
  } catch (e) {
    // 错误已提示
  }
}

// 超限原因标签
function overReason(r) {
  const tags = []
  if (r.over_limit) tags.push(h(NTag, { size: 'small', type: 'error' }, { default: () => '超个人限额' }))
  if (r.over_dept_quota) tags.push(h(NTag, { size: 'small', type: 'warning' }, { default: () => '超部门人数' }))
  return tags.length ? h(NSpace, { size: 4 }, { default: () => tags }) : h(NTag, { size: 'small', type: 'default' }, { default: () => '未超限' })
}

const columns = computed(() => [
  { title: '日期', key: 'ot_date', render: (r) => fmt(r.ot_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '类型', key: 'ot_type' },
  { title: '本次小时', key: 'hours' },
  { title: '超限原因', key: 'over', render: (r) => overReason(r) },
  { title: '工作内容', key: 'work_content' },
  { title: '合同号', key: 'contract_no' },
  { title: '状态', key: 'status', render: (r) => h(NTag, { size: 'small', type: statusType(r.status) }, { default: () => r.status }) },
  {
    title: '操作', key: 'actions', width: 140,
    render: (r) => {
      const canApprove = authStore.isManagement
        ? r.status === '待管理部终审'
        : r.status === '待审批'
      if (!canApprove) {
        return h('span', { style: 'color:#bbb;font-size:12px' }, '—')
      }
      const label = authStore.isManagement ? '终审通过' : (r.over_limit || r.over_dept_quota ? '初审通过' : '通过')
      return h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'tiny', type: 'primary', onClick: () => approve(r, true) }, { default: () => label }),
          h(NButton, { size: 'tiny', type: 'error', onClick: () => approve(r, false) }, { default: () => '驳回' })
        ]
      })
    }
  }
])

function statusType(s) {
  return s === '已审批' ? 'success' : s === '已驳回' ? 'error' : s === '待管理部终审' ? 'warning' : 'info'
}

const shiftColumns = [
  { title: '日期', key: 'shift_date', render: (r) => fmt(r.shift_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '班次', key: 'shift' },
  { title: '位置', key: 'location' },
  { title: '设备', key: 'workstation' },
  { title: '工作内容', key: 'work_content' },
  {
    title: '状态', key: 'status',
    render: (r) => h(NTag, { size: 'small', type: r.locked ? 'warning' : 'info' }, { default: () => (r.locked ? '已锁定' : r.status) })
  }
]

watch(() => dateVal.value, () => { load(); loadShifts() })
watch(statusFilter, () => load())

onMounted(async () => {
  // 管理部默认看终审队列，主任默认看待审批
  statusFilter.value = authStore.isManagement ? '待管理部终审' : '待审批'
  await load()
  await loadShifts()
})
</script>
