<template>
  <div>
    <deadline-notice />
    <!-- 联动请求（所有角色可见，被联动方响应） -->
    <n-card title="跨部门联动请求">
      <n-alert type="info" :show-icon="true" style="margin-bottom: 16px">
        某部门提报加班时会根据联动规则自动向相关部门发出请求；也可手动发起。被联动部门「接受」后可直接跳转加班提报补录加班明细。
      </n-alert>
      <n-space style="margin-bottom: 12px" align="center">
        <n-button type="primary" size="small" @click="openCreateModal">发起联动请求</n-button>
        <n-select
          v-model:value="statusFilter"
          :options="[{label:'全部', value:''},{label:'待处理', value:'待处理'},{label:'已接受', value:'已接受'},{label:'已拒绝', value:'已拒绝'}]"
          style="width: 140px"
        />
        <n-button size="small" @click="load">刷新</n-button>
      </n-space>
      <n-data-table
        :columns="reqColumns"
        :data="requests"
        :loading="loading"
        :pagination="{ pageSize: 10 }"
        :scroll-x="1000"
        size="small"
      />
    </n-card>

    <!-- 联动规则维护（生产管理部） -->
    <n-card v-if="authStore.isManagement" title="联动规则维护" style="margin-top: 16px">
      <n-space style="margin-bottom: 12px">
        <n-button type="primary" size="small" @click="openRuleModal()">新增规则</n-button>
      </n-space>
      <n-data-table
        :columns="ruleColumns"
        :data="rules"
        :loading="rulesLoading"
        :pagination="{ pageSize: 8 }"
        :scroll-x="800"
        size="small"
      />
    </n-card>
  </div>

  <!-- 规则弹窗 -->
  <n-modal v-model:show="showRuleModal" preset="card" title="新增联动规则" style="width: 480px; max-width: 94vw">
    <n-form label-placement="top">
      <n-form-item label="发起方部门" required>
        <n-select v-model:value="ruleForm.from_dept_id" :options="deptOptions" />
      </n-form-item>
      <n-form-item label="被联动部门" required>
        <n-select v-model:value="ruleForm.to_dept_id" :options="deptOptions" />
      </n-form-item>
      <n-form-item label="说明">
        <n-input v-model:value="ruleForm.note" placeholder="如：机加工加班需质检配合巡检" />
      </n-form-item>
    </n-form>
    <template #footer>
      <n-space justify="end">
        <n-button @click="showRuleModal = false">取消</n-button>
        <n-button type="primary" :loading="ruleSaving" @click="saveRule">保存</n-button>
      </n-space>
    </template>
  </n-modal>

  <!-- 手动发起联动请求弹窗 -->
  <n-modal v-model:show="showCreateModal" preset="card" title="发起联动加班请求" style="width: 480px; max-width: 94vw">
    <n-form label-placement="top">
      <n-form-item label="加班日期" required>
        <n-date-picker v-model:value="createForm.ot_date" type="date" style="width: 100%" />
      </n-form-item>
      <n-form-item label="被联动部门" required>
        <n-select v-model:value="createForm.to_dept_id" :options="deptOptions" placeholder="选择需要配合的部门" />
      </n-form-item>
      <n-form-item label="加班类型">
        <n-select v-model:value="createForm.ot_type" :options="otTypeOptions" />
      </n-form-item>
      <n-form-item label="需求说明">
        <n-input v-model:value="createForm.note" type="textarea" :rows="3" placeholder="如：本周六机加工有加班计划，需质检配合巡检 X 人" />
      </n-form-item>
    </n-form>
    <template #footer>
      <n-space justify="end">
        <n-button @click="showCreateModal = false">取消</n-button>
        <n-button type="primary" :loading="createSaving" @click="saveCreate">发起</n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<script setup>
import { ref, computed, onMounted, h } from 'vue'
import { useRouter } from 'vue-router'
import dayjs from 'dayjs'
import { createDiscreteApi, NButton, NSpace, NTag, NPopconfirm } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import {
  getLinkageRequests, respondLinkageRequest, createLinkageRequest,
  getLinkageRules, createLinkageRule, deleteLinkageRule,
  getDepartments
} from '../api'
import DeadlineNotice from '../components/DeadlineNotice.vue'

const { message } = createDiscreteApi(['message'])
const router = useRouter()
const authStore = useAuthStore()

const requests = ref([])
const rules = ref([])
const departments = ref([])
const loading = ref(false)
const rulesLoading = ref(false)
const ruleSaving = ref(false)
const statusFilter = ref('待处理')
const showRuleModal = ref(false)
const ruleForm = ref({ from_dept_id: null, to_dept_id: null, note: '' })

// 手动发起联动
const showCreateModal = ref(false)
const createForm = ref({ ot_date: dayjs().startOf('day').valueOf(), to_dept_id: null, ot_type: '延时加班', note: '' })
const createSaving = ref(false)

const deptOptions = computed(() =>
  departments.value.map((d) => ({ label: d.name, value: d.id }))
)

const otTypeOptions = [
  { label: '延时加班（工作日）', value: '延时加班' },
  { label: '节假日加班（周末）', value: '节假日加班' }
]

const fmt = (v) => dayjs(v).format('YYYY-MM-DD')

function openCreateModal() {
  createForm.value = {
    ot_date: dayjs().startOf('day').valueOf(),
    to_dept_id: null,
    ot_type: '延时加班',
    note: ''
  }
  showCreateModal.value = true
}

async function saveCreate() {
  if (!createForm.value.to_dept_id) {
    message.warning('请选择被联动部门')
    return
  }
  createSaving.value = true
  try {
    await createLinkageRequest({
      ot_date: fmt(createForm.value.ot_date),
      to_dept_id: createForm.value.to_dept_id,
      ot_type: createForm.value.ot_type,
      note: createForm.value.note
    })
    message.success('联动请求已发起')
    showCreateModal.value = false
    await load()
  } catch (e) {
  } finally {
    createSaving.value = false
  }
}

async function load() {
  loading.value = true
  try {
    const params = {}
    if (statusFilter.value) params.status = statusFilter.value
    requests.value = await getLinkageRequests(params)
  } finally {
    loading.value = false
  }
}

async function loadRules() {
  if (!authStore.isManagement) return
  rulesLoading.value = true
  try {
    rules.value = await getLinkageRules()
  } finally {
    rulesLoading.value = false
  }
}

async function respond(row, accept) {
  try {
    await respondLinkageRequest(row.id, {
      accept,
      comment: accept ? '已安排配合人员' : '本期无法配合'
    })
    if (accept) {
      message.success('已接受联动请求，正在跳转到加班提报...')
      // 跳转到加班提报页，并带上联动上下文（日期/类型/内容）
      const params = new URLSearchParams({
        ot_date: row.ot_date,
        ot_type: row.ot_type || '延时加班',
        linkage_from: row.from_dept_id,
        linkage_note: row.note || ''
      })
      await load()
      router.push({ name: 'overtime', query: params })
    } else {
      message.success('已拒绝')
      await load()
    }
  } catch (e) {
    // 错误已提示
  }
}

// 当前用户是否为被联动方
function canRespond(r) {
  if (authStore.isManagement) return r.status === '待处理'
  return r.status === '待处理' && r.to_dept_id === authStore.user?.department_id
}

const reqColumns = computed(() => [
  { title: '日期', key: 'ot_date', render: (r) => fmt(r.ot_date) },
  { title: '发起部门', key: 'from_dept_name' },
  { title: '被联动部门', key: 'to_dept_name', render: (r) => h(NTag, { size: 'small', type: 'info' }, { default: () => r.to_dept_name }) },
  { title: '类型', key: 'ot_type' },
  { title: '说明', key: 'note' },
  {
    title: '状态', key: 'status',
    render: (r) => h(NTag, { size: 'small', type: r.status === '已接受' ? 'success' : r.status === '已拒绝' ? 'error' : 'warning' }, { default: () => r.status })
  },
  { title: '响应备注', key: 'response_comment', render: (r) => r.response_comment || '' },
  {
    title: '操作', key: 'actions', width: 130,
    render: (r) => {
      if (!canRespond(r)) {
        return h('span', { style: 'color:#bbb;font-size:12px' }, '—')
      }
      return h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'tiny', type: 'primary', onClick: () => respond(r, true) }, { default: () => '接受' }),
          h(NButton, { size: 'tiny', type: 'error', onClick: () => respond(r, false) }, { default: () => '拒绝' })
        ]
      })
    }
  }
])

const ruleColumns = computed(() => [
  { title: '发起方', key: 'from_dept_name' },
  { title: '被联动', key: 'to_dept_name' },
  { title: '说明', key: 'note' },
  {
    title: '启用', key: 'enabled',
    render: (r) => h(NTag, { size: 'small', type: r.enabled ? 'success' : 'default' }, { default: () => (r.enabled ? '启用' : '停用') })
  },
  {
    title: '操作', key: 'actions', width: 90,
    render: (r) =>
      h(NPopconfirm, { onPositiveClick: () => removeRule(r) }, {
        trigger: () => h(NButton, { size: 'tiny', type: 'error' }, { default: () => '删除' }),
        default: () => '确认删除该规则？'
      })
  }
])

function openRuleModal() {
  ruleForm.value = { from_dept_id: null, to_dept_id: null, note: '' }
  showRuleModal.value = true
}

async function saveRule() {
  if (!ruleForm.value.from_dept_id || !ruleForm.value.to_dept_id) {
    message.warning('请选择部门')
    return
  }
  ruleSaving.value = true
  try {
    await createLinkageRule(ruleForm.value)
    message.success('已保存')
    showRuleModal.value = false
    await loadRules()
  } catch (e) {
  } finally {
    ruleSaving.value = false
  }
}

async function removeRule(row) {
  await deleteLinkageRule(row.id)
  message.success('已删除')
  await loadRules()
}

onMounted(async () => {
  await Promise.all([load(), loadRules()])
  departments.value = await getDepartments()
})
</script>
