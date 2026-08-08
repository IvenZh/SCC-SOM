<template>
  <n-layout has-sider style="height: 100vh">
    <n-layout-sider
      bordered
      collapse-mode="width"
      :collapsed-width="64"
      :width="220"
      show-trigger="bar"
      style="background: #23262B"
      v-model:collapsed="collapsed"
    >
      <div class="logo" :style="{ padding: collapsed ? '0 0 0 20px' : '0 20px' }">
        <span class="logo-mark">SOM</span>
        <span v-if="!collapsed" class="logo-text">排班 &amp; 加班管理</span>
      </div>
      <div class="logo-stripe"></div>
      <n-menu
        :collapsed="collapsed"
        :collapsed-width="64"
        :options="menuOptions"
        :value="activeKey"
        @update:value="onMenuSelect"
      />
      <div v-if="!collapsed" class="sider-footer">
        <span class="ver">v0.1.0</span>
      </div>
    </n-layout-sider>

    <n-layout>
      <n-layout-header bordered class="header">
        <div class="header-left">
          <span class="header-dot"></span>
          <n-tag :type="userTagType" size="small" round>{{ authStore.roleLabel }}</n-tag>
          <span class="user-name">{{ authStore.user?.display_name || authStore.user?.username }}</span>
        </div>
        <n-space align="center">
          <a href="/help.html" target="_blank" class="help-link">使用说明书</a>
          <n-button quaternary size="small" @click="handleLogout">退出登录</n-button>
        </n-space>
      </n-layout-header>
      <n-layout-content class="content">
        <router-view />
      </n-layout-content>
    </n-layout>
  </n-layout>
</template>

<script setup>
import { ref, computed, h } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NIcon } from 'naive-ui'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const collapsed = ref(false)

const icons = {
  dashboard: () => h(NIcon, null, { default: () => h('span', '📊') }),
  employees: () => h(NIcon, null, { default: () => h('span', '👥') }),
  shifts: () => h(NIcon, null, { default: () => h('span', '🗓️') }),
  overtime: () => h(NIcon, null, { default: () => h('span', '⏰') }),
  approvals: () => h(NIcon, null, { default: () => h('span', '✅') }),
  publish: () => h(NIcon, null, { default: () => h('span', '📦') }),
  quotas: () => h(NIcon, null, { default: () => h('span', '🎯') }),
  linkage: () => h(NIcon, null, { default: () => h('span', '🔗') }),
  history: () => h(NIcon, null, { default: () => h('span', '📜') })
}

// 菜单：按角色过滤
const menuOptions = computed(() => {
  // 计划员：只有排班录入 + 加班提报 + 联动请求
  if (authStore.role === 'planner') {
    return [
      { label: '排班录入', key: 'shifts', icon: icons.shifts },
      { label: '加班提报', key: 'overtime', icon: icons.overtime },
      { label: '联动请求', key: 'linkage', icon: icons.linkage }
    ]
  }
  const base = [
    { label: '工作台', key: 'dashboard', icon: icons.dashboard }
  ]
  if (authStore.role === 'director') {
    base.push(
      { label: '员工管理', key: 'employees', icon: icons.employees },
      { label: '排班录入', key: 'shifts', icon: icons.shifts },
      { label: '加班提报', key: 'overtime', icon: icons.overtime },
      { label: '联动请求', key: 'linkage', icon: icons.linkage },
      { label: '历史回顾', key: 'history', icon: icons.history }
    )
  }
  if (authStore.role === 'director' || authStore.isManagement) {
    base.push({ label: '审批中心', key: 'approvals', icon: icons.approvals })
  }
  if (authStore.isManagement) {
    base.push(
      { label: '清单生成', key: 'publish', icon: icons.publish },
      { label: '额度设置', key: 'quotas', icon: icons.quotas },
      { label: '联动规则', key: 'linkage', icon: icons.linkage },
      { label: '历史回顾', key: 'history', icon: icons.history }
    )
  }
  return base
})

const activeKey = computed(() => route.name || 'dashboard')

function onMenuSelect(key) {
  if (key !== route.name) router.push({ name: key })
}

const userTagType = computed(() => ({
  planner: 'info',
  director: 'warning',
  management: 'success',
  admin: 'error'
})[authStore.role] || 'default')

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.logo {
  height: 56px;
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
  overflow: hidden;
  background: #1E2125;
}
.logo-mark {
  font-weight: 800;
  font-size: 17px;
  letter-spacing: 2px;
  color: #E8871E;
}
.logo-text {
  font-size: 13px;
  color: #CFD3D7;
  font-weight: 600;
}
.logo-stripe {
  height: 3px;
  background: repeating-linear-gradient(
    90deg,
    #E8871E 0, #E8871E 20px,
    #3A3F45 20px, #3A3F45 28px
  );
}
.sider-footer {
  position: absolute;
  bottom: 12px;
  left: 0;
  right: 0;
  text-align: center;
  color: #6B7075;
  font-size: 11px;
  letter-spacing: 1px;
}
.header {
  height: 56px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  background: #FFFFFF;
  border-bottom: 1px solid #E4E7EA;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.header-dot {
  width: 8px;
  height: 8px;
  background: #E8871E;
  display: inline-block;
}
.user-name { font-size: 14px; color: #2B2F36; font-weight: 600; }
.help-link { font-size: 12px; color: #A0A5AA; text-decoration: none; }
.help-link:hover { color: #E8871E; }
.content {
  padding: 20px;
  overflow: auto;
  background: #EFF1F3;
}
</style>
