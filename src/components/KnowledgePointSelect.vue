<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { request } from '../api/client'
import type { Knowledge } from '../api/types'
import { loadMeta, meta, pointsOf } from '../stores/meta'
import { notify } from '../stores/toast'

const props = withDefaults(
  defineProps<{
    modelValue: number | null
    subjectId: number
    allowCreate?: boolean
  }>(),
  { allowCreate: true },
)

const emit = defineEmits<{
  'update:modelValue': [value: number | null]
  created: [point: Knowledge]
}>()

const points = computed(() => pointsOf(props.subjectId || null))
const creating = ref(false)
const saving = ref(false)
const form = reactive({ name: '', chapter: '', importance: 3 })

function onSelect(event: Event): void {
  const value = (event.target as HTMLSelectElement).value
  emit('update:modelValue', value ? Number(value) : null)
}

async function create(): Promise<void> {
  if (!props.subjectId) {
    notify('请先选择科目', 'error')
    return
  }
  if (!form.name.trim()) {
    notify('请输入知识点名称', 'error')
    return
  }
  saving.value = true
  try {
    const point = await request<Knowledge>('/knowledge', {
      method: 'POST',
      body: {
        subject_id: props.subjectId,
        name: form.name.trim(),
        chapter: form.chapter.trim(),
        importance: form.importance,
        difficulty: 3,
      },
    })
    await loadMeta(true)
    emit('update:modelValue', point.id)
    emit('created', point)
    notify('知识点已创建')
    creating.value = false
    form.name = ''
    form.chapter = ''
    form.importance = 3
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
      <select :value="modelValue ?? ''" @change="onSelect">
        <option value="">不关联知识点</option>
        <option v-for="point in points" :key="point.id" :value="point.id">{{ point.name }}</option>
      </select>
      <button v-if="allowCreate" class="mini-button" type="button" :disabled="!subjectId" @click="creating = !creating">
        {{ creating ? '收起' : '＋ 新建' }}
      </button>
    </div>
    <div v-if="creating" class="inline-create">
      <input v-model="form.name" maxlength="64" placeholder="知识点名称，例如：条件概率">
      <input v-model="form.chapter" maxlength="64" placeholder="章节（可选）">
      <input v-model.number="form.importance" type="number" min="1" max="5" aria-label="重要度">
      <button class="mini-button primary-mini" type="button" :disabled="saving" @click="create">
        {{ saving ? '创建中…' : '创建' }}
      </button>
    </div>
    <p v-if="creating" class="picker-hint">新知识点只对当前账号可见，并建立 50% 初始掌握度。</p>
  </div>
</template>
