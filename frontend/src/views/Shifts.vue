<template>
  <n-card title="中班排班录入">
    <n-space style="margin-bottom: 12px" align="center" :wrap="true">
      <n-date-picker v-model:value="dateVal" type="date" :is-date-disabled="isLocked" style="width: 200px" />
      <n-button type="primary" size="small" @click="openModal()">新增排班</n-button>
      <n-button size="small" @click="load">刷新</n-button>
      <n-tag v-if="lockedDate" type="warning" round>该日期已锁定，不可修改</n-tag>
    </n-space>

    <n-data-table
      :columns="columns"
      :data="records"
      :loading="loading"
      :pagination="{ pageSize: 15 }"
      :scroll-x="1000"
      size="small"
    />
  </n-card>

  <n-modal v-model:show="showModal" preset="card" title="新增排班" style="width: 560px; max-width: 94vw">
    <n-form label-placement="top">
      <n-grid :cols="2" :x-gap="12">
        <n-form-item label="排班日期" required>
          <n-date-picker v-model:value="form.shift_date" type="date" style="width: 100%" />
        </n-form-item>
        <n-form-item label="班次">
          <n-select v-model:value="form.shift" :options="shiftOptions" />
        </n-form-item>
        <n-form-item label="姓名" required>
          <n-select
            v-model:value="form.employee_name"
            :options="empOptions"
            filterable
            clearable
            @update:value="onPickEmployee"
            placeholder="选择员工（自动带出信息）"
          />
        </n-form-item>
        <n-form-item label="位置">
          <n-select v-model:value="form.location" :options="locOptions" clearable />
        </n-form-item>
        <n-form-item label="设备/机床号">
          <n-input v-model:value="form.workstation" placeholder="设备/工位" />
        </n-form-item>
        <n-form-item label="本次加班小时（可空）">
          <n-input-number v-model:value="form.overtime_hours" :min="0" :max="24" style="width: 100%" placeholder="非加班可不填" />
        </n-form-item>
        <n-form-item label="工作内容" :span="2">
          <n-input v-model:value="form.work_content" placeholder="工作内容" />
        </n-form-item>
        <n-form-item label="备注" :span="2">
          <n-input v-model:value="form.remark" placeholder="备注" />
        </n-form-item>
      </n-grid>
    </n-form>
    <template #footer>
      <n-space justify="end">
        <n-button @click="showModal = false">取消</n-button>
        <n-button type="primary" :loading="saving" @click="save">保存</n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<script setup>
import { ref, computed, onMounted, h } from 'vue'
import dayjs from 'dayjs'
import { createDiscreteApi, NButton, NSpace, NPopconfirm, NTag } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import { getShifts, createShift, updateShift, deleteShift, getEmployees, listPublishes } from '../api'

const { message } = createDiscreteApi(['message'])
const authStore = useAuthStore()

const dateVal = ref(dayjs().startOf('day').valueOf())
const records = ref([])
const employees = ref([])
const loading = ref(false)
const saving = ref(false)
const showModal = ref(false)
const lockedDates = ref(new Set())

const emptyForm = () => ({
  shift_date: dateVal.value,
  department_id: authStore.user?.department_id || null,
  employee_name: '',
  shift: '中班',
  location: null,
  workstation: '',
  work_content: '',
  remark: '',
  overtime_hours: null
})
const form = ref(emptyForm())

const shiftOptions = ['早班', '中班', '晚班', '正常班'].map((s) => ({ label: s, value: s }))
const locOptions = ['一厂', '二厂', '三厂'].map((l) => ({ label: l, value: l }))
const empOptions = computed(() =>
  employees.value.map((e) => ({
    label: `${e.name}${e.team ? '（' + e.team + '）' : ''}`,
    value: e.name
  }))
)

const fmt = (v) => dayjs(v).format('YYYY-MM-DD')
const lockedDate = computed(() => lockedDates.value.has(fmt(dateVal.value)))

const isLocked = (ts) => lockedDates.value.has(dayjs(ts).format('YYYY-MM-DD'))

const columns = computed(() => [
  { title: '日期', key: 'shift_date', render: (r) => fmt(r.shift_date) },
  { title: '部门', key: 'department_name' },
  { title: '姓名', key: 'employee_name' },
  { title: '班次', key: 'shift' },
  { title: '位置', key: 'location' },
  { title: '设备', key: 'workstation' },
  { title: '工作内容', key: 'work_content' },
  { title: '加班小时', key: 'overtime_hours', render: (r) => r.overtime_hours ?? '' },
  {
    title: '状态', key: 'status',
    render: (r) => h(NTag, { type: r.locked ? 'warning' : 'info', size: 'small' },
      { default: () => (r.locked ? '已锁定' : r.status) })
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

function onPickEmployee(name) {
  const emp = employees.value.find((e) => e.name === name)
  if (emp) {
    form.value.workstation = emp.workstation || form.value.workstation
    form.value.location = emp.factory || form.value.location
  }
}

async function load() {
  loading.value = true
  try {
    const params = { shift_date: fmt(dateVal.value) }
    records.value = await getShifts(params)
  } finally {
    loading.value = false
  }
}

async function loadLocked() {
  try {
    const list = await listPublishes()
    lockedDates.value = new Set(list.map((p) => p.publish_date))
  } catch (e) {
    // 计划员无权限，忽略
  }
}

function openModal(row) {
  if (row) {
    form.value = {
      ...row,
      shift_date: dayjs(row.shift_date).startOf('day').valueOf(),
      department_id: row.department_id
    }
  } else {
    form.value = emptyForm()
  }
  showModal.value = true
}

async function save() {
  if (!form.value.employee_name) {
    message.warning('请选择员工')
    return
  }
  saving.value = true
  try {
    const payload = { ...form.value, shift_date: fmt(form.value.shift_date) }
    if (form.value.id) {
      await updateShift(form.value.id, payload)
      message.success('已更新')
    } else {
      await createShift(payload)
      message.success('已录入')
    }
    showModal.value = false
    await load()
  } catch (e) {
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  await deleteShift(row.id)
  message.success('已删除')
  await load()
}

onMounted(async () => {
  await Promise.all([load(), loadLocked()])
  if (authStore.isManagement) {
    employees.value = await getEmployees()
  } else {
    employees.value = await getEmployees()
  }
})
</script>
