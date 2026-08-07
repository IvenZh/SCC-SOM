<template>
  <div class="login-wrap">
    <n-card class="login-card" title="SOM 排班 & 加班管理系统" :bordered="false">      <n-form label-placement="top" @submit.prevent="handleLogin">
        <n-form-item label="用户名">
          <n-input v-model:value="username" placeholder="请输入用户名" />
        </n-form-item>
        <n-form-item label="密码">
          <n-input v-model:value="password" type="password" show-password-on="click" placeholder="请输入密码" @keyup.enter="handleLogin" />
        </n-form-item>
        <n-button type="primary" block :loading="loading" @click="handleLogin">
          登 录
        </n-button>
      </n-form>
      <n-divider />
      <div class="demo-hint">
        <p>演示账号（密码均为 123456）：</p>
        <p>组装计划员 planner_zz / 车间主任 director_zz</p>
        <p>机加工一厂二厂 planner_jg1 / director_jg1</p>
        <p>生产管理部 manager / 管理员 admin</p>
      </div>
      <div class="help-link">
        <a href="/help.html" target="_blank">使用说明书</a>
      </div>
    </n-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const message = useMessage()
const authStore = useAuthStore()

const username = ref('planner_zz')
const password = ref('123456')
const loading = ref(false)

async function handleLogin() {
  if (!username.value || !password.value) {
    message.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await authStore.login(username.value, password.value)
    message.success('登录成功')
    router.push('/dashboard')
  } catch (e) {
    // 错误已由拦截器提示
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #e8f5e9 0%, #e3f2fd 100%);
}
.login-card {
  width: 380px;
  max-width: 92vw;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.08);
}
.demo-hint {
  font-size: 12px;
  color: #999;
  line-height: 1.8;
}
.help-link {
  text-align: center;
  margin-top: 14px;
  font-size: 12px;
}
.help-link a {
  color: #c0c0c0;
  text-decoration: none;
}
.help-link a:hover {
  color: #18a058;
}
</style>
