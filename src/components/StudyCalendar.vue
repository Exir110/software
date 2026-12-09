<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { request } from '../api/client'
import type { CalendarData, CalendarDay } from '../api/types'
import { todayISO } from '../utils'

interface CalendarCell {
  date: string
  day: number
  info: CalendarDay | null
}

const emit = defineEmits<{ close: []; select: [date: string] }>()

const cursor = ref(startOfMonth(new Date()))
const data = ref<CalendarData | null>(null)
const loading = ref(true)
const error = ref('')
const today = todayISO()

function pad(value: number): string {
  return String(value).padStart(2, '0')
}

function isoOf(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

function startOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1)
}

function monthKey(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}`
}

const monthLabel = computed(
  () => `${cursor.value.getFullYear()} 年 ${cursor.value.getMonth() + 1} 月`,
)
const isCurrentMonth = computed(() => monthKey(cursor.value) === today.slice(0, 7))

const cells = computed<CalendarCell[]>(() => {
  const first = cursor.value
  const offset = (first.getDay() + 6) % 7
  const daysInMonth = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate()
  const infoMap = new Map((data.value?.days ?? []).map((day) => [day.date, day]))
  const list: CalendarCell[] = []
  for (let index = 0; index < offset; index += 1) {
    list.push({ date: '', day: 0, info: null })
  }
  for (let day = 1; day <= daysInMonth; day += 1) {
    const date = isoOf(new Date(first.getFullYear(), first.getMonth(), day))
    list.push({ date, day, info: infoMap.get(date) ?? null })
  }
  while (list.length % 7 !== 0) {
    list.push({ date: '', day: 0, info: null })
  }
  return list
})

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    data.value = await request<CalendarData>(`/stats/calendar?month=${monthKey(cursor.value)}`)
  } catch (err) {
    error.value = (err as Error).message
  } finally {
    loading.value = false
  }
}

function shiftMonth(delta: number): void {
  cursor.value = new Date(cursor.value.getFullYear(), cursor.value.getMonth() + delta, 1)
  void load()
}

function goToday(): void {
  cursor.value = startOfMonth(new Date())
  void load()
}

function cellClass(cell: CalendarCell): Record<string, boolean> {
  const info = cell.info
  return {
    empty: !cell.date,
    today: cell.date === today,
    future: cell.date > today,
    missed: Boolean(cell.date) && cell.date < today && !info?.studied,
    studied: Boolean(info?.studied),
    [`level-${info?.level ?? 0}`]: Boolean(info?.studied),
  }
}

function badgeText(info: CalendarDay | null): string {
  if (!info) return ''
  if (info.badges.includes('4h')) return '4h'
  if (info.badges.includes('2h')) return '2h'
  return ''
}

function pick(date: string): void {
  if (!date) return
  emit('select', date)
}

function tooltip(cell: CalendarCell): string {
  if (!cell.date) return ''
  if (!cell.info) return `${cell.date} · 暂无数据`
  const parts = [`${cell.info.minutes} 分钟`]
  if (cell.info.tasks_completed) parts.push(`完成 ${cell.info.tasks_completed} 个任务`)
  if (cell.info.pomodoros) parts.push(`${cell.info.pomodoros} 个番茄`)
  return `${cell.date} · ${parts.join(' · ')}`
}

onMounted(load)
</script>

<template>
  <div class="calendar-layer" @click.self="emit('close')">
    <section class="calendar-popover" role="dialog" aria-label="学习日历">
      <header class="calendar-head">
        <div>
          <p class="overline">Study calendar</p>
          <h2>{{ monthLabel }}</h2>
        </div>
        <div class="calendar-nav">
          <button type="button" aria-label="上个月" @click="shiftMonth(-1)">‹</button>
          <button type="button" aria-label="下个月" @click="shiftMonth(1)">›</button>
          <button class="calendar-close" type="button" aria-label="关闭日历" @click="emit('close')">×</button>
        </div>
      </header>

      <div class="calendar-weekdays">
        <span v-for="label in ['一', '二', '三', '四', '五', '六', '日']" :key="label">{{ label }}</span>
      </div>

      <div v-if="loading" class="calendar-state">正在加载学习记录…</div>
      <div v-else-if="error" class="calendar-state error">
        {{ error }}
        <button class="text-button" type="button" @click="load">重试</button>
      </div>
      <div v-else class="calendar-grid">
        <template v-for="(cell, index) in cells" :key="cell.date || `empty-${index}`">
          <span v-if="!cell.date" class="cal-cell empty"></span>
          <button
            v-else
            class="cal-cell"
            :class="cellClass(cell)"
            type="button"
            :title="tooltip(cell)"
            @click="pick(cell.date)"
          >
            <span class="cal-day">{{ cell.day }}</span>
            <span v-if="cell.info?.minutes" class="cal-minutes">{{ cell.info.minutes }}m</span>
            <span class="cal-badges">
              <i v-if="badgeText(cell.info)" class="cal-badge hours">{{ badgeText(cell.info) }}</i>
              <i v-if="cell.info?.pomodoros" class="cal-badge tomato" :title="`${cell.info.pomodoros} 个番茄`"></i>
            </span>
          </button>
        </template>
      </div>

      <footer class="calendar-foot">
        <div class="calendar-legend">
          <span><i class="cal-dot missed"></i>未学习</span>
          <span><i class="cal-dot studied"></i>已学习</span>
          <span><i class="cal-badge hours legend-hours">2h</i>学习 2 小时</span>
          <span><i class="cal-badge tomato"></i>有番茄</span>
        </div>
        <button v-if="!isCurrentMonth" class="text-button" type="button" @click="goToday">回到本月</button>
      </footer>
      <p class="calendar-hint">点击任意日期可跳转到该日的任务安排。</p>
    </section>
  </div>
</template>
