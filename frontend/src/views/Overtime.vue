<template>
  <div>
    <deadline-notice />
    <n-card title="加班提报">
    <n-space style="margin-bottom: 12px" align="center" :wrap="true">
      <n-date-picker v-model:value="dateVal" type="date" :is-date-disabled="isLocked" style="width: 200px" />
      <n-select
        v-model:value="typeFilter"
        :options="[{label:'全部', value:''},{label:'延时加班', value:'延时加班'},{label:'节假日加班', value:'节假日加班'}]"
        style="width: 140px"
      />
      <n-button type="primary" size="small" @click="openModal()">新增提报</n-button>
      <n-button v-if="isAssemblyDept" type="info" size="small" @click="openContractModal">
        按合同号批量提报
      </n-button>
      <n-button type="warning" size="small" @click="goLinkage">
        发起联动加班
      </n-button>
      <n-button size="small" @click="load">刷新</n-button>
      <n-tag v-if="lockedDate" type="warning" round>该日期已锁定</n-tag>
    </n-space>

    <n-data-table
      :columns="columns"
      :data="records"
      :loading="loading"
      :pagination="{ pageSize: 15 }"
      :scroll-x="1100"
      size="small"
    />
  </n-card>

  <!-- 提报弹窗 -->
  <n-modal v-model:show="showModal" preset="card" :title="form.id ? '编辑加班' : '新增加班提报'" style="width: 600px; max-width: 94vw">
    <n-form label-placement="top">
      <n-grid :cols="2" :x-gap="12">
        <n-form-item label="加班日期" required>
          <n-date-picker v-model:value="form.ot_date" type="date" style="width: 100%" />
        </n-form-item>
        <n-form-item label="加班类型" required>
          <n-select v-model:value="form.ot_type" :options="otTypeOptions" />
        </n-form-item>
        <n-form-item label="姓名" required>
          <n-select
            v-model:value="form.employee_name"
            :options="empOptions"
            filterable
            clearable
            @update:value="onPickEmployee"
            placeholder="选择员工（自动带出工位/位置）"
          />
        </n-form-item>
        <n-form-item label="班次">
          <n-select v-model:value="form.shift" :options="shiftOptions" />
        </n-form-item>
        <n-form-item label="本次加班小时" required>
          <n-input-number v-model:value="form.hours" :min="0.5" :max="24" style="width: 100%" />
        </n-form-item>
        <n-form-item label="合同号" :required="isAssembly">
          <n-input v-model:value="form.contract_no" placeholder="组装车间必填" />
        </n-form-item>
        <n-form-item label="位置">
          <n-select v-model:value="form.location" :options="locOptions" clearable />
        </n-form-item>
        <n-form-item label="设备/工位">
          <n-input v-model:value="form.workstation" placeholder="设备/工位" />
        </n-form-item>
        <n-form-item label="工作内容" :span="2">
          <n-input v-model:value="form.work_content" placeholder="工作内容" />
        </n-form-item>
      </n-grid>

      <!-- 限额预览 -->
      <n-alert
        v-if="form.employee_name"
        :type="limitPreview.over_limit || limitPreview.over_dept_quota ? 'warning' : 'success'"
        title="限额预览"
      >
        上半月累计 {{ limitPreview.half_total }}h（限额18h）· 月累计 {{ limitPreview.month_total }}h（限额36h）
        <template v-if="limitPreview.over_limit"> · <b>本次将超出个人限额，需车间主任初审 → 生产管理部终审</b></template>
        <template v-else-if="limitPreview.over_dept_quota"> · <b>本部门加班人数将超出额度，需生产管理部终审</b></template>
      </n-alert>
    </n-form>
    <template #footer>
      <n-space justify="end">
        <n-button @click="showModal = false">取消</n-button>
        <n-button type="primary" :loading="saving" @click="save">保存</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- 按合同号批量提报（组装车间扩展功能） -->
  <n-modal v-model:show="showContractModal" preset="card" title="按合同号批量提报加班" style="width: 560px; max-width: 94vw">
    <n-alert type="info" :show-icon="true" style="margin-bottom: 12px">
      扩展功能：录入紧急合同号，系统将根据「合同号-人员」映射表自动带出执行该合同的人员并批量提报加班。
    </n-alert>
    <n-form label-placement="top">
      <n-form-item label="加班日期" required>
        <n-date-picker v-model:value="contractForm.ot_date" type="date" style="width: 100%" />
      </n-form-item>
      <n-form-item label="合同号" required>
        <n-input v-model:value="contractForm.contract_no" placeholder="如 1167778（可多个用逗号分隔）" />
      </n-form-item>
      <n-form-item label="预计加班小时" required>
        <n-input-number v-model:value="contractForm.hours" :min="0.5" :max="24" style="width: 100%" />
      </n-form-item>
    </n-form>
    <template #footer>
      <n-space justify="end">
        <n-button @click="showContractModal = false">取消</n-button>
        <n-button type="primary" :loading="saving" @click="submitContractBatch">确认批量提报</n-button>
      </n-space>
    </template>
  </n-modal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, h, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import dayjs from 'dayjs'
import { createDiscreteApi, NButton, NSpace, NPopconfirm, NTag, NAlert } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import {
  getOvertime, createOvertime, updateOvertime, deleteOvertime,
  getEmployees, getDepartments, getLimits, listPublishes
} from '../api'
import DeadlineNotice from '../components/DeadlineNotice.vue'

const { message } = createDiscreteApi(['message'])
const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const dateVal = ref(dayjs().startOf('day').valueOf())
const typeFilter = ref('')
const records = ref([])
const employees = ref([])
const loading = ref(false)
const saving = ref(false)
const showModal = ref(false)
const lockedDates = ref(new Set())

const emptyForm = () => ({
  ot_date: dateVal.value,
  department_id: authStore.user?.department_id || null,
  employee_name: '',
  shift: '正常班',
  ot_type: '延时加班',
  hours: 2,
  contract_no: '',
  location: null,
  workstation: '',
  work_content: ''
})
const form = ref(emptyForm())
const limitPreview = ref({ half_total: 0, month_total: 0, over_limit: false, over_dept_quota: false })

// 按合同号批量提报（扩展功能）
const showContractModal = ref(false)
const contractForm = ref({ ot_date: dateVal.value, contract_no: '', hours: 2 })

const isAssemblyDept = computed(() => {
  const deptName = departments.value.find((d) => d.id === (authStore.user?.department_id || form.value.department_id))?.name
  return deptName === '组装'
})

function openContractModal() {
  contractForm.value = { ot_date: dateVal.value, contract_no: '', hours: 2 }
  showContractModal.value = true
}

async function submitContractBatch() {
  if (!contractForm.value.contract_no.trim()) {
    message.warning('请输入合同号')
    return
  }
  message.info('扩展功能：需配置「合同号-人员」映射表后可用。当前为预留入口。')
  showContractModal.value = false
}

const fmt = (v) => dayjs(v).format('YYYY-MM-DD')
const lockedDate = computed(() => lockedDates.value.has(fmt(dateVal.value)))
const isLocked = (ts) => lockedDates.value.has(dayjs(ts).format('YYYY-MM-DD'))
const isAssembly = computed(() => {
  const deptName = departments.value.find((d) => d.id === form.value.department_id)?.name
  return deptName === '组装'
})

const otTypeOptions = [
  { label: '延时加班（工作日）', value: '延时加班' },
  { label: '节假日加班（周末）', value: '节假日加班' }
]
const shiftOptions = ['早班', '中班', '晚班', '正常班'].map((s) => ({ label: s, value: s }))
const locOptions = ['一厂', '二厂', '三厂'].map((l) => ({ label: l, value: l }))
const empOptions = computed(() =>
  employees.value.map((e) => ({
    label: `${e.name}${e.team ? '（' + e.team + '）' : ''}`,
    value: e.name
  }))
)
const departments = ref([])

const columns = computed(() => [
  { title: '日期', key: 'ot_date', render: (r) => fmt(r.ot_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '类型', key: 'ot_type', render: (r) => h(NTag, { size: 'small', type: r.ot_type === '延时加班' ? 'info' : 'success' }, { default: () => r.ot_type }) },
  { title: '小时', key: 'hours' },
  { title: '位置', key: 'location' },
  { title: '设备', key: 'workstation' },
  { title: '工作内容', key: 'work_content' },
  { title: '合同号', key: 'contract_no' },
  {
    title: '超限', key: 'over_limit',
    render: (r) => h(NTag, { size: 'small', type: r.over_limit ? 'error' : 'default' }, { default: () => (r.over_limit ? '超限' : '正常') })
  },
  {
    title: '状态', key: 'status',
    render: (r) => h(NTag, { size: 'small', type: r.locked ? 'warning' : (r.status === '已驳回' ? 'error' : 'info') }, { default: () => (r.locked ? '已锁定' : r.status) })
  },
  {
    title: '操作', key: 'actions', width: 110,
    render: (r) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'tiny', disabled: r.locked, onClick: () => openModal(r) }, { default: () => '编辑' }),
          h(NPopconfirm, { disabled: r.locked, onPositiveClick: () => remove(r) }, {
            trigger: () => h(NButton, { size: 'tiny', type: 'error', disabled: r.locked }, { default: () => '删除' }),
            default: () => '确认删除？'
          })
        ]
      })
  }
])

async function load() {
  loading.value = true
  try {
    const params = { ot_date: fmt(dateVal.value) }
    if (typeFilter.value) params.ot_type = typeFilter.value
    records.value = await getOvertime(params)
  } finally {
    loading.value = false
  }
}

async function loadLocked() {
  try {
    const list = await listPublishes()
    lockedDates.value = new Set(list.map((p) => p.publish_date))
  } catch (e) {
    // 无权限忽略
  }
}

function onPickEmployee(name) {
  const emp = employees.value.find((e) => e.name === name)
  if (emp) {
    form.value.workstation = emp.workstation || form.value.workstation
    form.value.location = emp.factory || form.value.location
  }
  refreshLimit()
}

async function refreshLimit() {
  if (!form.value.employee_name) return
  const now = dayjs(form.value.ot_date)
  const emp = employees.value.find((e) => e.name === form.value.employee_name)
  const deptId = emp ? emp.department_id : form.value.department_id
  try {
    const data = await getLimits(form.value.employee_name, {
      year: now.year(), month: now.month() + 1, department_id: deptId,
      ot_date: fmt(form.value.ot_date)
    })
    const isFirstHalf = now.date() <= 15
    const half = isFirstHalf ? data.half1_total : data.half2_total
    limitPreview.value = {
      half_total: half,
      month_total: data.month_total,
      over_limit: (half + (form.value.hours || 0) > 18) || (data.month_total + (form.value.hours || 0) > 36),
      over_dept_quota: !!data.over_dept_quota
    }
  } catch (e) {
    // 忽略
  }
}

function openModal(row) {
  if (row) {
    form.value = { ...row, ot_date: dayjs(row.ot_date).startOf('day').valueOf(), department_id: row.department_id }
  } else {
    form.value = emptyForm()
  }
  showModal.value = true
  refreshLimit()
}

async function save() {
  if (!form.value.employee_name) {
    message.warning('请选择员工')
    return
  }
  if (!form.value.hours) {
    message.warning('请填写加班小时')
    return
  }
  if (isAssembly.value && !form.value.contract_no) {
    message.warning('组装车间必须填写合同号')
    return
  }
  saving.value = true
  try {
    const payload = { ...form.value, ot_date: fmt(form.value.ot_date) }
    if (form.value.id) {
      await updateOvertime(form.value.id, payload)
      message.success('已更新')
    } else {
      const res = await createOvertime(payload)
      if (res.over_limit) {
        message.warning('本次加班超出限额，已进入待审批')
      } else {
        message.success('提报成功')
      }
    }
    showModal.value = false
    await load()
  } catch (e) {
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  await deleteOvertime(row.id)
  message.success('已删除')
  await load()
}

function goLinkage() {
  router.push({ name: 'linkage' })
}

onMounted(async () => {
  await Promise.all([load(), loadLocked()])
  const [empData, deptData] = await Promise.all([getEmployees(), getDepartments()])
  employees.value = empData
  departments.value = deptData

  // 处理联动请求接受后的跳转参数：预填加班提报
  const q = route.query
  if (q.ot_date) {
    dateVal.value = dayjs(String(q.ot_date)).startOf('day').valueOf()
    form.value = {
      ...emptyForm(),
      ot_date: dayjs(String(q.ot_date)).startOf('day').valueOf(),
      ot_type: String(q.ot_type || '延时加班'),
      work_content: String(q.linkage_note || ''),
      linkage_from: String(q.linkage_from || '')
    }
    await load()
    if (q.linkage_note) {
      message.info(`已从联动请求跳转，请补录加班明细（联动方：${departments.value.find(d => d.id === Number(q.linkage_from))?.name || ''}）`)
      showModal.value = true
    }
  }
})

// 日期或类型变化时重新加载
watch([dateVal, typeFilter], () => load())
watch(() => form.value.ot_date, () => refreshLimit())
</script>
