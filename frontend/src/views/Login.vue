<template>
  <div class="login-wrap">
    <!-- 工业背景：机械网格 + 警示条纹 -->
    <div class="bg-grid"></div>
    <div class="bg-stripes"></div>

    <div class="login-card">
      <div class="brand">
        <div class="brand-mark">SOM</div>
        <div class="brand-sub">SHIFT &amp; OVERTIME</div>
        <h1>排班 &amp; 加班管理系统</h1>
        <p class="brand-desc">Samson 生产部 · 车间计划管理平台</p>
      </div>

      <div class="divider"><span></span></div>

      <n-form label-placement="top" @submit.prevent="handleLogin">
        <n-form-item label="用户名">
          <n-input v-model:value="username" placeholder="请输入用户名" size="large" />
        </n-form-item>
        <n-form-item label="密码">
          <n-input v-model:value="password" type="password" show-password-on="click" placeholder="请输入密码" size="large" @keyup.enter="handleLogin" />
        </n-form-item>
        <n-button type="primary" block size="large" :loading="loading" @click="handleLogin">
          登 录
        </n-button>
      </n-form>

      <div class="meta">
        <div class="demo-hint">
          <span class="meta-label">演示账号（密码均 123456）</span>
          <p>组装计划员 <b>planner_zz</b> / 主任 <b>director_zz</b></p>
          <p>机加工一厂二厂 <b>planner_jg1</b> / <b>director_jg1</b></p>
          <p>生产管理部 <b>manager</b> / 管理员 <b>admin</b></p>
        </div>
        <div class="help-link">
          <a href="/help.html" target="_blank">使用说明书</a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { createDiscreteApi } from 'naive-ui'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const { message } = createDiscreteApi(['message'])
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
  position: relative;
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #2B2F36;
  overflow: hidden;
}
/* 工业机械网格背景 */
.bg-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,0.05) 1px, transparent 1px);
  background-size: 40px 40px;
}
/* 底部警示条纹（工业安全色） */
.bg-stripes {
  position: absolute;
  left: 0; right: 0; bottom: 0;
  height: 8px;
  background: repeating-linear-gradient(
    45deg,
    #E8871E 0, #E8871E 24px,
    #2B2F36 24px, #2B2F36 48px
  );
}

.login-card {
  position: relative;
  width: 400px;
  max-width: 92vw;
  background: #F7F8F9;
  border: 1px solid #D8DCE0;
  border-top: 3px solid #E8871E;
  box-shadow: 0 20px 60px rgba(0,0,0,0.45);
  padding: 36px 34px 28px;
}

.brand { text-align: left; }
.brand-mark {
  display: inline-block;
  font-size: 26px;
  font-weight: 800;
  letter-spacing: 4px;
  color: #2B2F36;
  padding: 2px 10px 2px 4px;
  border-left: 4px solid #E8871E;
}
.brand-sub {
  font-size: 11px;
  letter-spacing: 5px;
  color: #8A9096;
  margin-top: 4px;
  font-weight: 600;
}
.brand h1 {
  font-size: 20px;
  color: #2B2F36;
  margin-top: 14px;
  font-weight: 700;
}
.brand-desc {
  font-size: 12px;
  color: #8A9096;
  margin-top: 6px;
}

.divider {
  display: flex;
  align-items: center;
  margin: 22px 0 20px;
}
.divider span {
  flex: 1;
  height: 1px;
  background: #D8DCE0;
}

.meta { margin-top: 20px; }
.demo-hint {
  font-size: 12px;
  color: #8A9096;
  line-height: 1.9;
  border-top: 1px dashed #D8DCE0;
  padding-top: 12px;
}
.meta-label {
  font-size: 11px;
  color: #B0B5BA;
  letter-spacing: 1px;
}
.demo-hint b { color: #4A5057; }
.help-link {
  text-align: center;
  margin-top: 14px;
  font-size: 12px;
}
.help-link a {
  color: #A0A5AA;
  text-decoration: none;
  border-bottom: 1px solid #D0D4D8;
  padding-bottom: 1px;
}
.help-link a:hover {
  color: #E8871E;
  border-bottom-color: #E8871E;
}
</style>
