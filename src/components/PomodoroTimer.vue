<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { request } from '../api/client'
import type { FocusSession, FocusStats, Task } from '../api/types'
import { session } from '../stores/session'
import { notify } from '../stores/toast'
import { todayISO } from '../utils'

type Phase = 'focus' | 'break'
type TimerStatus = 'idle' | 'running' | 'paused'

interface StoredTimer {
  phase: Phase
  status: TimerStatus
  focusMinutes: number
  breakMinutes: number
  remainingMs: number
  accumulatedMs: number
  runStartedAt: number | null
  sessionStartedAt: string | null
  taskId: number | null
  note: string
  lastCompletion: string
}

const FOCUS_OPTIONS = [25, 45]
const BREAK_OPTIONS = [5, 10]
const RING_CIRCUMFERENCE = 2 * Math.PI * 52

const open = ref(false)
const phase = ref<Phase>('focus')
const status = ref<TimerStatus>('idle')
const focusMinutes = ref(25)
const breakMinutes = ref(5)
const remainingMs = ref(25 * 60_000)
const accumulatedMs = ref(0)
const runStartedAt = ref<number | null>(null)
const sessionStartedAt = ref<string | null>(null)
const taskId = ref<number | null>(null)
const note = ref('')
const tasks = ref<Task[]>([])
const stats = ref<FocusStats | null>(null)
const lastCompletion = ref('')
const nowTick = ref(Date.now())
const finishing = ref(false)
const panelError = ref('')

let tickHandle = 0
let originalTitle = '研途智学'

const storageKey = `ytx-pomodoro-${session.user?.id ?? 'guest'}`
const plannedMinutes = computed(() =>
  phase.value === 'focus' ? focusMinutes.value : breakMinutes.value,
)
const totalMs = computed(() => plannedMinutes.value * 60_000)
const liveRemaining = computed(() => {
  if (status.value === 'running' && runStartedAt.value !== null) {
    return Math.max(0, remainingMs.value - (nowTick.value - runStartedAt.value))
  }
  return remainingMs.value
})
const progress = computed(() => {
  if (!totalMs.value) return 0
  return Math.min(1, Math.max(0, 1 - liveRemaining.value / totalMs.value))
})
const ringOffset = computed(() => RING_CIRCUMFERENCE * (1 - progress.value))
const display = computed(() => {
  const totalSeconds = Math.max(0, Math.ceil(liveRemaining.value / 1000))
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
})
const statusText = computed(() => {
  if (status.value === 'running') return phase.value === 'focus' ? '专注进行中' : '休息中'
  if (status.value === 'paused') return '已暂停'
  return phase.value === 'focus' ? '准备专注' : '准备休息'
})
const activeTask = computed(() => tasks.value.find((task) => task.id === taskId.value) ?? null)
const weekHours = computed(() => {
  const minutes = stats.value?.week_minutes ?? 0
  return minutes >= 60 ? `${(minutes / 60).toFixed(1)}h` : `${minutes}m`
})

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

function localISO(date = new Date()): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

function save(): void {
  const payload: StoredTimer = {
    phase: phase.value,
    status: status.value,
    focusMinutes: focusMinutes.value,
    breakMinutes: breakMinutes.value,
    remainingMs: remainingMs.value,
    accumulatedMs: accumulatedMs.value,
    runStartedAt: runStartedAt.value,
    sessionStartedAt: sessionStartedAt.value,
    taskId: taskId.value,
    note: note.value,
    lastCompletion: lastCompletion.value,
  }
  try {
    localStorage.setItem(storageKey, JSON.stringify(payload))
  } catch {
    // 存储不可用时只影响刷新恢复，不阻断计时
  }
}

function restore(): void {
  try {
    const raw = localStorage.getItem(storageKey)
    if (!raw) return
    const stored = JSON.parse(raw) as Partial<StoredTimer>
    if (stored.focusMinutes === 25 || stored.focusMinutes === 45) focusMinutes.value = stored.focusMinutes
    if (stored.breakMinutes === 5 || stored.breakMinutes === 10) breakMinutes.value = stored.breakMinutes
    if (stored.phase === 'focus' || stored.phase === 'break') phase.value = stored.phase
    if (stored.status === 'idle' || stored.status === 'running' || stored.status === 'paused') {
      status.value = stored.status
    }
    if (typeof stored.remainingMs === 'number') remainingMs.value = Math.max(0, stored.remainingMs)
    if (typeof stored.accumulatedMs === 'number') accumulatedMs.value = Math.max(0, stored.accumulatedMs)
    if (typeof stored.runStartedAt === 'number') runStartedAt.value = stored.runStartedAt
    if (typeof stored.sessionStartedAt === 'string') sessionStartedAt.value = stored.sessionStartedAt
    if (typeof stored.taskId === 'number') taskId.value = stored.taskId
    if (typeof stored.note === 'string') note.value = stored.note
    if (typeof stored.lastCompletion === 'string') lastCompletion.value = stored.lastCompletion

    if (status.value === 'running' && runStartedAt.value !== null) {
      const left = remainingMs.value - (Date.now() - runStartedAt.value)
      if (left <= 0) {
        const lateMinutes = Math.round(-left / 60_000)
        if (lateMinutes > 360) {
          beginPhase('focus', 'idle')
        } else {
          remainingMs.value = 0
          window.setTimeout(() => void finishPhase(), 300)
        }
      }
    }
  } catch {
    // 损坏的本地状态直接忽略
  }
}

function beginPhase(next: Phase, nextStatus: TimerStatus): void {
  phase.value = next
  status.value = nextStatus
  accumulatedMs.value = 0
  remainingMs.value = (next === 'focus' ? focusMinutes.value : breakMinutes.value) * 60_000
  runStartedAt.value = nextStatus === 'running' ? Date.now() : null
  sessionStartedAt.value = next === 'focus' && nextStatus !== 'idle' ? localISO() : null
  save()
}

function startOrResume(): void {
  panelError.value = ''
  if (status.value === 'idle') {
    accumulatedMs.value = 0
    remainingMs.value = totalMs.value
    sessionStartedAt.value = phase.value === 'focus' ? localISO() : null
    runStartedAt.value = Date.now()
    status.value = 'running'
  } else if (status.value === 'paused') {
    runStartedAt.value = Date.now()
    status.value = 'running'
  }
  save()
}

function pause(): void {
  if (status.value !== 'running' || runStartedAt.value === null) return
  accumulatedMs.value += Date.now() - runStartedAt.value
  remainingMs.value = Math.max(0, totalMs.value - accumulatedMs.value)
  runStartedAt.value = null
  status.value = 'paused'
  save()
}

async function recordSession(actualMinutes: number): Promise<void> {
  const started = sessionStartedAt.value ?? localISO(new Date(Date.now() - actualMinutes * 60_000))
  try {
    await request<FocusSession>('/focus/sessions', {
      method: 'POST',
      body: {
        task_id: taskId.value,
        planned_minutes: focusMinutes.value,
        actual_minutes: actualMinutes,
        started_at: started,
        ended_at: localISO(),
        note: note.value.trim(),
      },
    })
    window.dispatchEvent(new CustomEvent('ytx-focus-saved'))
    await refreshStats()
  } catch (error) {
    panelError.value = `记录失败：${(error as Error).message}`
    notify(panelError.value, 'error')
  }
}

async function finishPhase(): Promise<void> {
  if (finishing.value) return
  finishing.value = true
  try {
    if (phase.value === 'focus') {
      const elapsed =
        accumulatedMs.value + (runStartedAt.value !== null ? Date.now() - runStartedAt.value : 0)
      const actual = Math.min(
        focusMinutes.value,
        Math.max(1, Math.round(elapsed / 60_000)),
      )
      await recordSession(actual)
      const taskTitle = activeTask.value?.title
      lastCompletion.value = `${actual} 分钟${taskTitle ? ` · ${taskTitle}` : ''}`
      notify(`番茄完成：${actual} 分钟已计入学习时长`)
      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification('番茄钟完成', { body: `完成 ${actual} 分钟专注，休息一下吧。` })
      }
      beginPhase('break', 'running')
    } else {
      notify('休息结束，可以开始下一个番茄了')
      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification('休息结束', { body: '准备好后开始下一个 25 分钟专注。' })
      }
      beginPhase('focus', 'idle')
    }
  } finally {
    finishing.value = false
  }
}

async function endEarly(): Promise<void> {
  if (phase.value !== 'focus' || status.value === 'idle') return
  if (!window.confirm('提前结束本次专注？已完成的分钟数会按实际时长计入学习记录。')) return
  const elapsed =
    accumulatedMs.value + (runStartedAt.value !== null ? Date.now() - runStartedAt.value : 0)
  const actual = Math.min(focusMinutes.value, Math.max(0, Math.round(elapsed / 60_000)))
  if (actual >= 1) {
    await recordSession(actual)
    lastCompletion.value = `${actual} 分钟（提前结束）`
    notify(`已记录 ${actual} 分钟专注`)
  } else {
    notify('不足 1 分钟，本次不计入学习时长')
  }
  beginPhase('break', 'idle')
}

function skipBreak(): void {
  beginPhase('focus', 'idle')
}

function resetTimer(): void {
  if (status.value === 'running' && !window.confirm('正在计时，确定重置当前计时吗？')) return
  beginPhase(phase.value, 'idle')
  lastCompletion.value = ''
  panelError.value = ''
  notify('计时已重置')
}

function setFocus(minutes: number): void {
  if (status.value !== 'idle') return
  focusMinutes.value = minutes
  if (phase.value === 'focus') remainingMs.value = minutes * 60_000
  save()
}

function setBreak(minutes: number): void {
  if (status.value !== 'idle') return
  breakMinutes.value = minutes
  if (phase.value === 'break') remainingMs.value = minutes * 60_000
  save()
}

async function refreshStats(): Promise<void> {
  try {
    stats.value = await request<FocusStats>('/focus/stats')
  } catch {
    // 统计失败不影响计时
  }
}

async function loadPanel(): Promise<void> {
  panelError.value = ''
  try {
    const [list, stat] = await Promise.all([
      request<Task[]>(`/tasks?date=${todayISO()}`),
      request<FocusStats>('/focus/stats'),
    ])
    tasks.value = list.filter((task) => task.status !== '已完成')
    stats.value = stat
    if (
      status.value === 'idle' &&
      taskId.value !== null &&
      !tasks.value.some((task) => task.id === taskId.value)
    ) {
      taskId.value = null
      save()
    }
  } catch (error) {
    panelError.value = (error as Error).message
  }
}

function togglePanel(): void {
  open.value = !open.value
  if (open.value) void loadPanel()
}

function tick(): void {
  nowTick.value = Date.now()
  if (status.value === 'running' && liveRemaining.value <= 0) void finishPhase()
}

watch([display, status, phase], () => {
  if (status.value === 'running') {
    document.title = `${display.value} · ${phase.value === 'focus' ? '专注中' : '休息中'} · 研途智学`
  } else {
    document.title = originalTitle
  }
})

onMounted(() => {
  originalTitle = document.title
  restore()
  tickHandle = window.setInterval(tick, 500)
  nowTick.value = Date.now()
})

onBeforeUnmount(() => {
  window.clearInterval(tickHandle)
  document.title = originalTitle
  save()
})
</script>

<template>
  <div class="pomodoro-root">
    <button
      class="pomodoro-fab"
      :class="{ running: status === 'running', break: phase === 'break' }"
      type="button"
      :aria-label="open ? '收起番茄钟' : '打开番茄钟'"
      @click="togglePanel"
    >
      <span class="pomo-fab-icon">◷</span>
      <span class="pomo-fab-text">{{ status === 'running' ? display : '专注' }}</span>
      <i v-if="status === 'running'" class="pomo-fab-dot"></i>
    </button>

    <Transition name="pomo-pop">
      <section v-if="open" class="pomodoro-panel" aria-label="番茄钟">
        <header class="pomo-head">
          <div>
            <p class="overline">Focus timer</p>
            <h2>番茄钟</h2>
          </div>
          <button class="icon-button" type="button" aria-label="收起番茄钟" @click="open = false">×</button>
        </header>

        <div class="pomo-ring-wrap">
          <div class="pomo-ring" :class="{ break: phase === 'break' }">
            <svg viewBox="0 0 120 120" aria-hidden="true">
              <circle class="pomo-ring-track" cx="60" cy="60" r="52"></circle>
              <circle
                class="pomo-ring-value"
                cx="60"
                cy="60"
                r="52"
                :style="{ strokeDasharray: RING_CIRCUMFERENCE, strokeDashoffset: ringOffset }"
              ></circle>
            </svg>
            <div class="pomo-ring-text">
              <strong>{{ display }}</strong>
              <span>{{ statusText }}</span>
            </div>
          </div>
          <p class="pomo-task-label">
            {{ activeTask ? activeTask.title : '自由专注' }}
            <small v-if="phase === 'break'">· 休息一下</small>
          </p>
        </div>

        <div v-if="status === 'idle'" class="pomo-durations">
          <span>专注</span>
          <button
            v-for="minutes in FOCUS_OPTIONS"
            :key="`focus-${minutes}`"
            type="button"
            :class="{ active: focusMinutes === minutes }"
            @click="setFocus(minutes)"
          >{{ minutes }}分</button>
          <span>休息</span>
          <button
            v-for="minutes in BREAK_OPTIONS"
            :key="`break-${minutes}`"
            type="button"
            :class="{ active: breakMinutes === minutes }"
            @click="setBreak(minutes)"
          >{{ minutes }}分</button>
        </div>

        <label class="pomo-field">
          关联任务
          <select v-model="taskId" :disabled="status !== 'idle'">
            <option :value="null">自由专注（不关联任务）</option>
            <option v-for="task in tasks" :key="task.id" :value="task.id">{{ task.title }}</option>
          </select>
        </label>

        <input
          v-model="note"
          class="pomo-note"
          type="text"
          maxlength="80"
          placeholder="这次专注要解决什么？"
          :disabled="status !== 'idle'"
        >

        <div class="pomo-actions">
          <button v-if="status !== 'running'" class="primary-button" type="button" @click="startOrResume">
            {{ status === 'paused' ? '继续' : phase === 'focus' ? '开始专注' : '开始休息' }}
          </button>
          <button v-else class="primary-button" type="button" @click="pause">暂停</button>
          <button
            v-if="phase === 'focus' && status !== 'idle'"
            class="outline-button"
            type="button"
            @click="endEarly"
          >提前结束</button>
          <button v-if="phase === 'break'" class="outline-button" type="button" @click="skipBreak">跳过休息</button>
          <button class="text-button pomo-reset" type="button" @click="resetTimer">重置</button>
        </div>

        <div class="pomo-stats">
          <div><strong>{{ stats?.today_sessions ?? 0 }}</strong><span>今日番茄</span></div>
          <div><strong>{{ stats?.today_minutes ?? 0 }}<small>分</small></strong><span>今日专注</span></div>
          <div><strong>{{ weekHours }}</strong><span>本周专注</span></div>
        </div>

        <p v-if="lastCompletion" class="pomo-last">✓ {{ lastCompletion }}</p>
        <p v-if="panelError" class="pomo-error">{{ panelError }}</p>
        <p class="pomo-hint">休息不计入学习时长；提前结束按实际专注分钟记录。</p>
      </section>
    </Transition>
  </div>
</template>
