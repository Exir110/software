<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { request } from '../api/client'
import type {
  Achievements,
  HeatmapData,
  HeatmapDay,
  ReviewQueue,
  WeeklyReport,
} from '../api/types'
import { session } from '../stores/session'
import { notify } from '../stores/toast'
import { fmtDate, todayISO } from '../utils'

const emit = defineEmits<{ navigate: [page: string] }>()

const report = ref<WeeklyReport | null>(null)
const queue = ref<ReviewQueue | null>(null)
const heatmap = ref<HeatmapData | null>(null)
const achievements = ref<Achievements | null>(null)
const loading = ref(true)
const refreshing = ref(false)
const error = ref('')
const weekStart = ref<string | null>(null)
const today = todayISO()

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

function isoOf(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

async function loadAll(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [weekly, review, map, badge] = await Promise.all([
      request<WeeklyReport>('/stats/weekly-report'),
      request<ReviewQueue>('/review/queue'),
      request<HeatmapData>('/stats/heatmap?days=365'),
      request<Achievements>('/stats/achievements'),
    ])
    report.value = weekly
    queue.value = review
    heatmap.value = map
    achievements.value = badge
    syncBadges(badge)
  } catch (err) {
    error.value = (err as Error).message
  } finally {
    loading.value = false
  }
}

async function loadReport(): Promise<void> {
  refreshing.value = true
  try {
    const suffix = weekStart.value ? `?week_start=${weekStart.value}` : ''
    report.value = await request<WeeklyReport>(`/stats/weekly-report${suffix}`)
  } catch (err) {
    notify((err as Error).message, 'error')
  } finally {
    refreshing.value = false
  }
}

async function shiftWeek(delta: number): Promise<void> {
  const base = report.value ? new Date(`${report.value.week_start}T00:00:00`) : new Date()
  base.setDate(base.getDate() + delta * 7)
  weekStart.value = isoOf(base)
  await loadReport()
}

async function backToThisWeek(): Promise<void> {
  weekStart.value = null
  await loadReport()
}

function syncBadges(data: Achievements): void {
  if (!session.user) return
  const key = `ytx-badges-${session.user.id}`
  const unlocked = data.badges.filter((badge) => badge.unlocked).map((badge) => badge.code)
  try {
    const raw = localStorage.getItem(key)
    if (raw === null) {
      localStorage.setItem(key, JSON.stringify(unlocked))
      if (unlocked.length) notify(`当前已解锁 ${unlocked.length} 枚学习成就徽章`)
      return
    }
    const previous = JSON.parse(raw) as string[]
    const fresh = unlocked.filter((code) => !previous.includes(code))
    if (fresh.length) {
      const names = data.badges
        .filter((badge) => fresh.includes(badge.code))
        .map((badge) => `${badge.name}（${badge.threshold_hours}h）`)
      notify(`解锁新成就：${names.join('、')}`)
    }
    localStorage.setItem(key, JSON.stringify(unlocked))
  } catch {
    // 本地存储异常时不影响页面展示
  }
}

const weekMax = computed(() => Math.max(...(report.value?.daily ?? []).map((day) => day.minutes), 30))
const canNextWeek = computed(() => Boolean(report.value && report.value.week_end < today))

const heatmapColumns = computed<(HeatmapDay | null)[][]>(() => {
  const days = heatmap.value?.days ?? []
  if (!days.length) return []
  const first = new Date(`${days[0].date}T00:00:00`)
  const offset = (first.getDay() + 6) % 7
  const cells: (HeatmapDay | null)[] = []
  for (let index = 0; index < offset; index += 1) cells.push(null)
  cells.push(...days)
  while (cells.length % 7 !== 0) cells.push(null)
  const columns: (HeatmapDay | null)[][] = []
  for (let index = 0; index < cells.length; index += 7) {
    columns.push(cells.slice(index, index + 7))
  }
  return columns
})

const monthLabels = computed(() => {
  const labels: { index: number; label: string }[] = []
  let last = ''
  heatmapColumns.value.forEach((column, index) => {
    const first = column.find((item): item is HeatmapDay => item !== null)
    if (!first) return
    const key = first.date.slice(0, 7)
    if (key !== last) {
      labels.push({ index, label: `${Number(first.date.slice(5, 7))}月` })
      last = key
    }
  })
  return labels
})

const activeDays = computed(
  () => (heatmap.value?.days ?? []).filter((day) => day.minutes > 0).length,
)

function minutesText(minutes: number): string {
  return minutes >= 60 ? `${(minutes / 60).toFixed(1)}h` : `${minutes}m`
}

function barHeight(minutes: number): string {
  return `${Math.max((minutes / weekMax.value) * 100, minutes > 0 ? 6 : 0)}%`
}

function kindLabel(kind: string): string {
  if (kind === 'wrong') return '错题'
  if (kind === 'task') return '任务'
  return '知识'
}

function kindIcon(kind: string): string {
  if (kind === 'wrong') return '✕'
  if (kind === 'task') return '⏰'
  return '◔'
}

function onFocusSaved(): void {
  void loadAll()
}

onMounted(() => {
  window.addEventListener('ytx-focus-saved', onFocusSaved)
  void loadAll()
})

onBeforeUnmount(() => {
  window.removeEventListener('ytx-focus-saved', onFocusSaved)
})
</script>

<template>
  <div class="page-content inner-page review-page">
    <section class="page-title-row">
      <div>
        <p class="overline">Learning review</p>
        <h1>学习复盘</h1>
        <p>用数据看清节奏，把薄弱点和复习队列排进下一步。</p>
      </div>
      <button class="outline-button" type="button" @click="loadAll">刷新数据</button>
    </section>

    <div v-if="loading" class="loading-state">正在生成学习复盘…</div>
    <div v-else-if="error" class="error-state">
      <p>{{ error }}</p>
      <button class="outline-button" type="button" @click="loadAll">重试</button>
    </div>

    <template v-else-if="report">
      <section class="panel weekly-hero">
        <header class="weekly-hero-head">
          <div>
            <p class="overline">Weekly report</p>
            <h2>{{ weekStart ? '历史学习周报' : '本周学习周报' }}</h2>
            <span class="week-range">{{ fmtDate(report.week_start) }} — {{ fmtDate(report.week_end) }}</span>
          </div>
          <div class="week-nav">
            <button class="outline-button" type="button" :disabled="refreshing" @click="shiftWeek(-1)">← 上一周</button>
            <button v-if="weekStart" class="outline-button" type="button" :disabled="refreshing" @click="backToThisWeek">回到本周</button>
            <button class="outline-button" type="button" :disabled="refreshing || !canNextWeek" @click="shiftWeek(1)">下一周 →</button>
          </div>
        </header>

        <div class="weekly-stats">
          <div class="weekly-stat">
            <span>总学习时长</span>
            <strong>{{ minutesText(report.total_minutes) }}</strong>
          </div>
          <div class="weekly-stat">
            <span>学习天数</span>
            <strong>{{ report.study_days }}<small> / 7 天</small></strong>
          </div>
          <div class="weekly-stat">
            <span>任务完成率</span>
            <strong>{{ report.completion_rate }}<small>%</small></strong>
          </div>
          <div class="weekly-stat">
            <span>完成番茄</span>
            <strong>{{ report.pomodoros }}<small> 个</small></strong>
          </div>
        </div>

        <p class="weekly-summary">{{ report.summary }}</p>

        <div class="weekly-body">
          <div class="weekly-chart" aria-label="本周每日学习时长">
            <div v-for="day in report.daily" :key="day.date" class="weekly-column">
              <div class="weekly-bar-track">
                <div
                  class="weekly-bar"
                  :class="{ today: day.date === today }"
                  :style="{ height: barHeight(day.minutes) }"
                  :title="`${day.date} · ${day.minutes} 分钟 · ${day.pomodoros} 个番茄`"
                ></div>
              </div>
              <span :class="{ today: day.date === today }">周{{ day.day }}</span>
              <small>{{ day.minutes ? `${day.minutes}m` : '—' }}</small>
            </div>
          </div>

          <div class="weekly-side">
            <p class="side-title">本周薄弱知识点</p>
            <div v-if="report.weak_points.length" class="weak-chips">
              <button
                v-for="point in report.weak_points"
                :key="point.id"
                type="button"
                class="weak-chip"
                @click="emit('navigate', 'knowledge')"
              >
                <strong>{{ point.name }}</strong>
                <span>{{ point.mastery }}%</span>
              </button>
            </div>
            <p v-else class="muted-text">暂无薄弱知识点，保持得不错。</p>
            <button class="weekly-due" type="button" @click="emit('navigate', 'wrong')">
              <span>待复习错题</span>
              <strong>{{ report.due_wrong_count }} 道</strong>
              <i>→</i>
            </button>
          </div>
        </div>
      </section>

      <section class="review-grid">
        <article class="panel review-queue-panel">
          <div class="panel-heading">
            <div>
              <p class="overline">Review queue</p>
              <h2>今日复习队列</h2>
            </div>
            <span class="queue-total">
              共 {{ (queue?.wrong_count ?? 0) + (queue?.knowledge_count ?? 0) + (queue?.task_count ?? 0) }} 项
            </span>
          </div>
          <div class="queue-counts">
            <span>错题 {{ queue?.wrong_count ?? 0 }}</span>
            <span>薄弱知识 {{ queue?.knowledge_count ?? 0 }}</span>
            <span>逾期任务 {{ queue?.task_count ?? 0 }}</span>
          </div>
          <div v-if="queue?.items.length" class="queue-list">
            <button
              v-for="item in queue.items"
              :key="`${item.kind}-${item.id}`"
              class="queue-item"
              type="button"
              @click="emit('navigate', item.action)"
            >
              <span class="queue-icon" :class="`kind-${item.kind}`">{{ kindIcon(item.kind) }}</span>
              <span class="queue-main">
                <strong>{{ item.title }}</strong>
                <small>{{ item.reason }}</small>
              </span>
              <span class="queue-kind">{{ kindLabel(item.kind) }}</span>
              <i>→</i>
            </button>
          </div>
          <div v-else class="empty-state">复习队列已清空，今天可以安心推进新内容。</div>
        </article>

        <article class="panel achievement-panel">
          <div class="panel-heading">
            <div>
              <p class="overline">Milestones</p>
              <h2>学习成就</h2>
            </div>
            <span class="achievement-hours">{{ achievements?.total_hours ?? 0 }}h</span>
          </div>
          <div class="badge-list">
            <div
              v-for="badge in achievements?.badges ?? []"
              :key="badge.code"
              class="badge-row"
              :class="{ unlocked: badge.unlocked }"
            >
              <span class="badge-medal">{{ badge.unlocked ? '★' : '☆' }}</span>
              <div class="badge-main">
                <div class="badge-line">
                  <strong>{{ badge.name }}</strong>
                  <span>{{ badge.threshold_hours }}h</span>
                </div>
                <div class="badge-track"><span :style="{ width: `${badge.progress}%` }"></span></div>
              </div>
              <span class="badge-state">{{ badge.unlocked ? '已解锁' : `${badge.progress}%` }}</span>
            </div>
          </div>
          <p class="badge-hint">累计学习时长达到门槛后自动解锁，并记录在本账号下。</p>
        </article>
      </section>

      <section class="panel heatmap-panel">
        <div class="panel-heading">
          <div>
            <p class="overline">Study heatmap</p>
            <h2>过去一年学习热力图</h2>
          </div>
          <span class="heatmap-summary">
            {{ minutesText(heatmap?.total_minutes ?? 0) }} · 活跃 {{ activeDays }} 天
          </span>
        </div>
        <div v-if="heatmapColumns.length" class="heatmap-scroll">
          <div class="heatmap-months" :style="{ gridTemplateColumns: `repeat(${heatmapColumns.length}, 11px)` }">
            <span v-for="label in monthLabels" :key="`${label.index}-${label.label}`" :style="{ gridColumn: label.index + 1 }">
              {{ label.label }}
            </span>
          </div>
          <div class="heatmap" :style="{ gridTemplateColumns: `repeat(${heatmapColumns.length}, 11px)` }">
            <div v-for="(column, index) in heatmapColumns" :key="index" class="heatmap-column">
              <span
                v-for="(day, dayIndex) in column"
                :key="day?.date ?? `blank-${index}-${dayIndex}`"
                class="heatmap-cell"
                :class="day ? `level-${day.level}` : 'blank'"
                :title="day ? `${fmtDate(day.date)} · ${day.minutes ? `${day.minutes} 分钟` : '未学习'}` : ''"
              ></span>
            </div>
          </div>
        </div>
        <div class="heatmap-legend">
          <span>少</span>
          <i class="heatmap-cell level-0"></i>
          <i class="heatmap-cell level-1"></i>
          <i class="heatmap-cell level-2"></i>
          <i class="heatmap-cell level-3"></i>
          <i class="heatmap-cell level-4"></i>
          <span>多</span>
        </div>
      </section>
    </template>
  </div>
</template>
