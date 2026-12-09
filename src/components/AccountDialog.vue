<script setup lang="ts">
import { reactive, ref } from 'vue'
import { request } from '../api/client'
import type { User } from '../api/types'
import { session } from '../stores/session'
import { notify } from '../stores/toast'
import ModalShell from './ModalShell.vue'

const emit = defineEmits<{ close: [] }>()

const profile = reactive({
  display_name: session.user?.display_name ?? '',
})
const password = reactive({
  old_password: '',
  new_password: '',
  confirm: '',
})
const savingProfile = ref(false)
const savingPassword = ref(false)

async function saveProfile(): Promise<void> {
  if (!profile.display_name.trim()) {
    notify('显示名称不能为空', 'error')
    return
  }
  savingProfile.value = true
  try {
    const user = await request<User>('/auth/me', {
      method: 'PATCH',
      body: { display_name: profile.display_name.trim() },
    })
    if (session.user) session.user.display_name = user.display_name
    notify('昵称已更新')
  } catch (error) {
    notify((error as Error).message, 'error')
  } finally {
    savingProfile.value = false
  }
}

async function changePassword(): Promise<void> {
  if (password.new_password.length < 6) {
    notify('新密码至少 6 个字符', 'error')
    return
  }
  if (password.new_password !== password.confirm) {
    notify('两次输入的新密码不一致', 'error')
    return
  }
  savingPassword.value = true
  try {
    await request('/auth/password', {
      method: 'POST',
      body: {
        old_password: password.old_password,
        new_password: password.new_password,
      },
    })
    password.old_password = ''
    password.new_password = ''
    password.confirm = ''
    notify('密码已修改')
  } catch (error) {
    notify((error as Error).message, 'error')
  } finally {
    savingPassword.value = false
  }
}
</script>

<template>
  <ModalShell title="账户设置" overline="Account" @close="emit('close')">
    <label>显示名称<input v-model="profile.display_name" maxlength="64"></label>
    <button class="outline-button full-button" type="button" :disabled="savingProfile" @click="saveProfile">
      {{ savingProfile ? '保存中…' : '保存昵称' }}
    </button>

    <p class="analysis-subtitle">修改密码</p>
    <label>旧密码<input v-model="password.old_password" type="password" autocomplete="current-password"></label>
    <div class="form-row">
      <label>新密码<input v-model="password.new_password" type="password" autocomplete="new-password"></label>
      <label>确认新密码<input v-model="password.confirm" type="password" autocomplete="new-password"></label>
    </div>
    <button class="primary-button full-button" type="button" :disabled="savingPassword" @click="changePassword">
      {{ savingPassword ? '修改中…' : '修改密码' }}
    </button>
  </ModalShell>
</template>
