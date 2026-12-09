<script setup lang="ts">
import { reactive, ref } from 'vue'
import { request } from '../api/client'
import type { Subject } from '../api/types'
import { loadMeta, meta } from '../stores/meta'
import { notify } from '../stores/toast'

const props = withDefaults(
  defineProps<{
    modelValue: number
    allowCreate?: boolean
  }>(),
  { allowCreate: true },
)

const emit = defineEmits<{
  'update:modelValue': [value: number]
  created: [subject: Subject]
}>()

const creating = ref(false)
const saving = ref(false)
const form = reactive({ name: '', code: '' })

function onSelect(event: Event): void {
  emit('update:modelValue', Number((event.target as HTMLSelectElement).value))
}

async function create(): Promise<void> {
  if (!form.name.trim()) {
    notify('请输入科目名称', 'error')
    return
  }
  saving.value = true
  try {
    const subject = await request<Subject>('/subjects', {
      method: 'POST',
      body: { name: form.name.trim(), code: form.code.trim() },
    })
    await loadMeta(true)
    emit('update:modelValue', subject.id)
    emit('created', subject)
    notify('科目已创建')
    creating.value = false
    form.name = ''
    form.code = ''
  } catch (error) {
    notify((error as Error).message, 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="picker">
    <div class="picker-row">
      <select :value="modelValue" @change="onSelect">
        <option v-for="subject in meta.subjects" :key="subject.id" :value="subject.id">{{ subject.name }}</option>
      </select>
      <button v-if="allowCreate" class="mini-button" type="button" @click="creating = !creating">
        {{ creating ? '收起' : '＋ 新建' }}
      </button>
    </div>
    <div v-if="creating" class="inline-create">
      <input v-model="form.name" maxlength="32" placeholder="科目名称，例如：专业课">
      <input v-model="form.code" maxlength="16" placeholder="代码（可选）">
      <button class="mini-button primary-mini" type="button" :disabled="saving" @click="create">
        {{ saving ? '创建中…' : '创建' }}
      </button>
    </div>
  </div>
</template>
