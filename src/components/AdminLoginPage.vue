<template>
  <div class="login-page">
    <img src="@/asset/logotext.png" alt="" class="logo-text" />

    <div class="login-container">
        <div class="logo-section">
          <img src="@/asset/logo.png" alt="Logo" class="main-logo" />
        </div>
        <div class="login-box">
          <h2>管理员登录 · 成信大数字校园</h2>

          <div v-if="isLogin" class="login-form">
            <div class="input-item">
              <label>管理员账号</label>
              <input v-model="username" type="text" placeholder="请输入管理员账号" />
            </div>
            <div class="input-item">
              <label>密码</label>
              <input v-model="password" type="password" placeholder="请输入密码" />
            </div>
            <button class="login-btn" type="button" @click="loginHandle">登录</button>
            <div v-if="msgText" class="msg">{{ msgText }}</div>
            <div class="switch-text">
              还没有管理员账号？<span class="link" @click="toggleForm">立即注册</span>
            </div>
            <div class="switch-text sub">
              <router-link class="link-plain" to="/">返回学生登录</router-link>
            </div>
          </div>

          <div v-else class="register-form">
            <div class="input-item">
              <label>管理员账号</label>
              <input v-model="regUsername" type="text" placeholder="3-50 个字符" />
            </div>
            <div class="input-item">
              <label>显示名称</label>
              <input v-model="regDisplayName" type="text" placeholder="选填" />
            </div>
            <div class="input-item">
              <label>密码</label>
              <input v-model="regPassword" type="password" placeholder="至少 6 位" />
            </div>
            <div class="input-item">
              <label>确认密码</label>
              <input v-model="regConfirmPassword" type="password" placeholder="请再次输入密码" />
            </div>
            <button class="register-btn" type="button" @click="registerHandle">注册</button>
            <div v-if="msgText" class="msg">{{ msgText }}</div>
            <div class="switch-text">
              已有账号？<span class="link" @click="toggleForm">立即登录</span>
            </div>
            <div class="switch-text sub">
              <router-link class="link-plain" to="/">返回学生登录</router-link>
            </div>
          </div>
        </div>
      </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { adminLogin, adminRegister } from '@/api'

const router = useRouter()
const isLogin = ref(true)
const username = ref('')
const password = ref('')
const regUsername = ref('')
const regDisplayName = ref('')
const regPassword = ref('')
const regConfirmPassword = ref('')
const msgText = ref('')

const toggleForm = () => {
  isLogin.value = !isLogin.value
  msgText.value = ''
  username.value = ''
  password.value = ''
  regUsername.value = ''
  regDisplayName.value = ''
  regPassword.value = ''
  regConfirmPassword.value = ''
}

const validateRegister = () => {
  if (!regUsername.value || regUsername.value.length < 3 || regUsername.value.length > 50) {
    msgText.value = '管理员账号长度须在 3-50 个字符之间'
    return false
  }
  if (!regPassword.value || regPassword.value.length < 6) {
    msgText.value = '密码长度不能少于 6 个字符'
    return false
  }
  if (regPassword.value !== regConfirmPassword.value) {
    msgText.value = '两次输入的密码不一致'
    return false
  }
  return true
}

const loginHandle = async () => {
  if (!username.value || !password.value) {
    msgText.value = '账号和密码不能为空'
    return
  }
  try {
    const res = await adminLogin({ username: username.value, password: password.value })
    if (res.code === 1) {
      sessionStorage.setItem('adminInfo', JSON.stringify(res.data))
      sessionStorage.setItem('adminIsLogin', 'true')
      if (res.data.token) {
        sessionStorage.setItem('adminToken', res.data.token)
      }
      ElMessage.success('欢迎，' + (res.data.displayName || res.data.username))
      router.push('/admin/overview')
    } else {
      msgText.value = res.msg
    }
  } catch {
    msgText.value = '登录失败，请检查后端服务是否启动'
  }
}

const registerHandle = async () => {
  if (!validateRegister()) return
  try {
    const res = await adminRegister({
      username: regUsername.value,
      password: regPassword.value,
      displayName: regDisplayName.value || ''
    })
    if (res.code === 1) {
      ElMessage.success('注册成功，请登录')
      toggleForm()
    } else {
      msgText.value = res.msg
    }
  } catch {
    msgText.value = '注册失败，请检查后端服务是否启动'
  }
}
</script>

<style scoped>
.logo-text {
  position: fixed;
  top: 20px;
  left: 20px;
  width: 400px;
  z-index: 9999;
  mix-blend-mode: multiply;
}
.login-page {
  width: 100vw;
  min-height: 100vh;
  background-image: url('@/asset/bgc.png');
  background-size: cover;
  background-position: center;
  display: flex;
  align-items: center;
  justify-content: center;
}
.login-container {
  display: flex;
  align-items: stretch;
  background: rgb(247, 249, 251);
  border-radius: 12px;
  box-shadow: 0 0 20px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}
.logo-section {
  width: 300px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f8fafc;
  padding: 40px;
}
.main-logo {
  mix-blend-mode: multiply;
  width: 200px;
  height: auto;
}
.login-box {
  width: 400px;
  padding: 40px;
}
.login-box h2 {
  text-align: center;
  margin-bottom: 30px;
  font-size: 18px;
}
.input-item {
  margin-bottom: 20px;
}
.input-item label {
  display: block;
  margin-bottom: 8px;
}
.input-item input {
  width: 100%;
  height: 44px;
  padding: 0 12px;
  border: 1px solid #ddd;
  border-radius: 6px;
  box-sizing: border-box;
}
.login-btn,
.register-btn {
  width: 100%;
  height: 46px;
  background: #0f766e;
  color: white;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 16px;
}
.login-btn:hover,
.register-btn:hover {
  background: #0d9488;
}
.msg {
  margin-top: 15px;
  text-align: center;
  color: #ef4444;
  font-size: 14px;
}
.switch-text {
  margin-top: 20px;
  text-align: center;
  font-size: 14px;
  color: #666;
}
.switch-text.sub {
  margin-top: 10px;
}
.switch-text .link {
  color: #0f766e;
  cursor: pointer;
  text-decoration: underline;
}
.link-plain {
  color: #64748b;
  text-decoration: none;
  font-size: 13px;
}
.link-plain:hover {
  color: #0f766e;
  text-decoration: underline;
}
</style>
