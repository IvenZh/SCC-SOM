<template>
  <n-card title="部门加班人数额度设置">
    <n-alert type="info" :show-icon="true" style="margin-bottom: 16px">
      生产管理部可为单个部门或「全部部门」设置每日/每周/每月加班人数上限。各部门提报加班时，若某周期人数将超过上限，该记录需生产管理部终审。
    </n-alert>

    <n-space style="margin-bottom: 12px">
      <n-button type="primary" size="small" @click="openModal()">新增额度</n-button>
      <n-button size="small" @click="load">刷新</n-button>
    </n-space>

    <n-data-table
      :columns="columns"
      :data="quotas"
      :loading="loading"
      :pagination="{ pageSize: 15 }"
      :scroll-x="900"
      size="small"
    />
  </n-card>

  <n-modal v-model:show="showModal" preset="card" title="设置部门人数额度" style="width: 480px; max-width: 94vw">
    <n-form label-placement="top">
      <n-form-item label="适用范围" required>
        <n-select
          v-model:value="form.department_id"
          :options="deptOptions"
          placeholder="选择部门（选「全部部门」则对所有部门生效）"
        />
      </n-form-item>
      <n-form-item label="周期" required>
        <n-select v-model:value="form.period" :options="periodOptions" />
      </n-form-item>
      <n-form-item label="人数上限" required>
        <n-input-number v-model:value="form.max_people" :min="1" :max="10000" style="width: 100%" />
      </n-form-item>
      <n-form-item label="启用">
        <n-switch v-model:value="form.enabled" />
      </n-form-item>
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
import { createDiscreteApi, NButton, NSpace, NPopconfirm, NTag } from 'naive-ui'
import { getQuotas, upsertQuota, deleteQuota, getDepartments } from '../api'

const { message } = createDiscreteApi(['message'])
const quotas = ref([])
const departments = ref([])
const loading = ref(false)
const saving = ref(false)
const showModal = ref(false)

const form = ref({ department_id: null, period: 'month', max_people: 100, enabled: true })

const deptOptions = computed(() => {
  const opts = [{ label: '全部部门（通用）', value: null }]
  departments.value.forEach((d) => opts.push({ label: d.name, value: d.id }))
  return opts
})

const periodOptions = [
  { label: '每日', value: 'day' },
  { label: '每周', value: 'week' },
  { label: '每月', value: 'month' }
]

const periodLabel = { day: '每日', week: '每周', month: '每月' }

const columns = computed(() => [
  {
    title: '适用范围', key: 'department_name',
    render: (r) => r.department_name || h(NTag, { size: 'small', type: 'info' }, { default: () => '全部部门' })
  },
  { title: '周期', key: 'period', render: (r) => periodLabel[r.period] || r.period },
  { title: '人数上限', key: 'max_people', render: (r) => h('b', null, r.max_people) },
  {
    title: '启用', key: 'enabled',
    render: (r) => h(NTag, { size: 'small', type: r.enabled ? 'success' : 'default' }, { default: () => (r.enabled ? '启用' : '停用') })
  },
  {
    title: '操作', key: 'actions', width: 130,
    render: (r) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'tiny', onClick: () => openModal(r) }, { default: () => '编辑' }),
          h(NPopconfirm, { onPositiveClick: () => remove(r) }, {
            trigger: () => h(NButton, { size: 'tiny', type: 'error' }, { default: () => '删除' }),
            default: () => '确认删除该额度？'
          })
        ]
      })
  }
])

async function load() {
  loading.value = true
  try {
    quotas.value = await getQuotas()
  } finally {
    loading.value = false
  }
}

function openModal(row) {
  form.value = row
    ? { department_id: row.department_id, period: row.period, max_people: row.max_people, enabled: row.enabled }
    : { department_id: null, period: 'month', max_people: 100, enabled: true }
  showModal.value = true
}

async function save() {
  if (!form.value.max_people || form.value.max_people < 1) {
    message.warning('请输入有效的人数上限')
    return
  }
  saving.value = true
  try {
    await upsertQuota(form.value)
    message.success('已保存')
    showModal.value = false
    await load()
  } catch (e) {
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  await deleteQuota(row.id)
  message.success('已删除')
  await load()
}

onMounted(async () => {
  const [q, d] = await Promise.all([getQuotas(), getDepartments()])
  quotas.value = q
  departments.value = d
})
</script>
