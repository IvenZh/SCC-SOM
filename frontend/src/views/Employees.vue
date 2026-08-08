<template>
  <n-card title="员工管理">
    <template #header-extra>
      <n-button type="primary" size="small" @click="openModal()">新增员工</n-button>
    </template>

    <n-data-table
      :columns="columns"
      :data="employees"
      :pagination="{ pageSize: 12 }"
      :loading="loading"
      :scroll-x="900"
      size="small"
    />
  </n-card>

  <!-- 新增/编辑弹窗 -->
  <n-modal v-model:show="showModal" preset="card" :title="editingId ? '编辑员工' : '新增员工'" style="width: 520px; max-width: 94vw">
    <n-form label-placement="top" :model="form">
      <n-grid :cols="2" :x-gap="12">
        <n-form-item label="部门" required>
          <n-select
            v-model:value="form.department_id"
            :options="deptOptions"
            placeholder="选择部门"
            :disabled="authStore.role !== 'management' && authStore.role !== 'admin' && !!editingId"
          />
        </n-form-item>
        <n-form-item label="姓名" required>
          <n-input v-model:value="form.name" placeholder="员工姓名" :disabled="!!editingId" />
        </n-form-item>
        <n-form-item label="职务">
          <n-select v-model:value="form.position" :options="positionOptions" />
        </n-form-item>
        <n-form-item label="班组">
          <n-select v-model:value="form.team" :options="teamOptions" clearable filterable placeholder="选择班组" />
        </n-form-item>
        <n-form-item label="工位/机床号/设备">
          <n-input v-model:value="form.workstation" placeholder="如 L1206" />
        </n-form-item>
        <n-form-item label="工厂">
          <n-select v-model:value="form.factory" :options="factoryOptions" clearable />
        </n-form-item>
        <n-form-item label="楼层">
          <n-select v-model:value="form.floor" :options="floorOptions" clearable />
        </n-form-item>
        <n-form-item label="车间">
          <n-input v-model:value="form.workshop" placeholder="根据部门自动填充" />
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
import { createDiscreteApi, NButton, NSpace, NPopconfirm } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import {
  getEmployees, getDepartments, createEmployee, updateEmployee, deleteEmployee
} from '../api'

const { message } = createDiscreteApi(['message'])
const authStore = useAuthStore()

const employees = ref([])
const departments = ref([])
const loading = ref(false)
const saving = ref(false)
const showModal = ref(false)
const editingId = ref(null)

const emptyForm = () => ({
  department_id: null,
  name: '',
  position: '工人',
  team: null,
  workstation: '',
  factory: null,
  floor: null,
  workshop: ''
})
const form = ref(emptyForm())

const deptOptions = computed(() =>
  departments.value.map((d) => ({ label: d.name, value: d.id }))
)
const positionOptions = [
  { label: '工人', value: '工人' },
  { label: '班长', value: '班长' }
]
const teamOptions = [
  '小阀1组', '小阀2组', '大阀组', '预组装组', '物料组', '蝶阀组', 'Vortuna组', 'SED/定位器组'
].map((t) => ({ label: t, value: t }))
const factoryOptions = ['一厂', '二厂', '三厂'].map((f) => ({ label: f, value: f }))
const floorOptions = ['一层', '二层', '三层'].map((f) => ({ label: f, value: f }))

const columns = computed(() => [
  { title: '姓名', key: 'name' },
  { title: '部门', key: 'department_name' },
  { title: '职务', key: 'position' },
  { title: '班组', key: 'team' },
  { title: '工位/设备', key: 'workstation' },
  { title: '工厂', key: 'factory' },
  { title: '楼层', key: 'floor' },
  { title: '车间', key: 'workshop' },
  {
    title: '操作',
    key: 'actions',
    width: 130,
    render: (row) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'tiny', onClick: () => openModal(row) }, { default: () => '编辑' }),
          h(NPopconfirm, { onPositiveClick: () => remove(row) }, {
            trigger: () => h(NButton, { size: 'tiny', type: 'error' }, { default: () => '删除' }),
            default: () => `确认删除 ${row.name}？`
          })
        ]
      })
  }
])

async function load() {
  loading.value = true
  try {
    employees.value = await getEmployees()
  } finally {
    loading.value = false
  }
}

function openModal(row) {
  editingId.value = row?.id || null
  form.value = row
    ? { ...row }
    : { ...emptyForm(), department_id: authStore.user?.department_id || null }
  showModal.value = true
}

async function save() {
  if (!form.value.name) {
    message.warning('请输入姓名')
    return
  }
  if (!form.value.department_id) {
    message.warning('请选择部门')
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await updateEmployee(editingId.value, form.value)
      message.success('已更新')
    } else {
      await createEmployee(form.value)
      message.success('已新增')
    }
    showModal.value = false
    await load()
  } catch (e) {
    // 错误已提示
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  await deleteEmployee(row.id)
  message.success('已删除')
  await load()
}

onMounted(async () => {
  await load()
  departments.value = await getDepartments()
})
</script>
