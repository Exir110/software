<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import type { Component } from 'vue'
import { request } from './api/client'
import type { Dashboard } from './api/types'
import { loadMeta, resetMeta } from './stores/meta'
import { logout, restoreSession, session } from './stores/session'
import { notify, toast } from './stores/toast'
import { weekdayLabel } from './utils'
import AccountDialog from './components/AccountDialog.vue'
import GoalDialog from './components/GoalDialog.vue'
import PomodoroTimer from './components/PomodoroTimer.vue'
import StudyCalendar from './components/StudyCalendar.vue'
import KnowledgePage from './pages/KnowledgePage.vue'
import LoginPage from './pages/LoginPage.vue'
import OverviewPage from './pages/OverviewPage.vue'
import PlanPage from './pages/PlanPage.vue'
import ReviewPage from './pages/ReviewPage.vue'
import TasksPage from './pages/TasksPage.vue'
import WrongPage from './pages/WrongPage.vue'

const navItems = [
  { id: 'overview', label: '学习总览', icon: '⌂' },
  { id: 'tasks', label: '今日任务', icon: '✓' },
  { id: 'knowledge', label: '知识追踪', icon: '◔' },
  { id: 'wrong', label: '错题本', icon: '▱' },
  { id: 'review', label: '学习复盘', icon: '◈' },
  { id: 'plan', label: '备考计划', icon: '◫' },
] as const

const pages: Record<string, Component> = {
  overview: OverviewPage,
  tasks: TasksPage,
  knowledge: KnowledgePage,
  wrong: WrongPage,
  review: ReviewPage,
  plan: PlanPage,
}

const validPages = new Set<string>(navItems.map((item) => item.id))

function readHash(): string {
  const raw = window.location.hash.replace(/^#\/?/, '').split('?')[0]
  return validPages.has(raw) ? raw : 'overview'
}

const activeNav = ref(readHash())
const showMobileNav = ref(false)
const showGoalDialog = ref(false)
const showAccountDialog = ref(false)
const showNotifications = ref(false)
const showCalendar = ref(false)
const reminderEnabled = ref(localStorage.getItem('ytx-reminders') === '1')
const shell = reactive({
  daysToExam: 0,
  todayCompleted: 0,
  todayTotal: 0,
  overdue: 0,
  streak: 0,
  average: 0,
})
const dataVersion = ref(0)

const currentPage = computed<Component>(() => pages[activeNav.value] ?? OverviewPage)
const activePageTitle = computed(
  () => navItems.find((item) => item.id === activeNav.value)?.label ?? '学习总览',
)
const pendingCount = computed(() => Math.max(shell.todayTotal - shell.todayCompleted, 0))
const todayRate = computed(() =>
  shell.todayTotal ? Math.round((shell.todayCompleted / shell.todayTotal) * 100) : 0,
)
const notifications = computed(() => {
  const items: { title: string; desc: string; page: string }[] = []
  if (shell.overdue) {
    items.push({ title: `${shell.overdue} 个任务已逾期`, desc: '去任务页一键顺延', page: 'tasks' })
  }
  if (pendingCount.value) {
    items.push({ title: `${pendingCount.value} 个今日任务待完成`, desc: '查看今天的任务队列', page: 'tasks' })
  }
  if (!items.length) {
    items.push({ title: '今天没有待办', desc: '可以安排一次错题回顾', page: 'wrong' })
  }
  return items
})
const formattedDate = computed(() => {
  const now = new Date()
  return `${now.getMonth() + 1}月${now.getDate()}日 · ${weekdayLabel(now)}`
})

const notifyTitle = computed(() => {
  if (shell.overdue) return `${shell.overdue} 个任务已逾期，${pendingCount.value} 个今日待完成`
  if (!shell.todayTotal) return '今天还没有任务'
  return pendingCount.value ? `还有 ${pendingCount.value} 个任务待完成` : '今日任务已完成'
})

function enableReminders(): void {
  if (!('Notification' in window)) {
    notify('当前浏览器不支持系统通知', 'error')
    return
  }
  void Notification.requestPermission().then((permission) => {
    if (permission === 'granted') {
      localStorage.setItem('ytx-reminders', '1')
      reminderEnabled.value = true
      notify('浏览器提醒已开启')
    } else {
      notify('未授予通知权限', 'error')
    }
  })
}

function maybeShowBrowserReminder(): void {
  if (!reminderEnabled.value || !('Notification' in window)) return
  if (Notification.permission !== 'granted') return
  if (!shell.todayTotal && !shell.overdue) return
  const today = new Date().toISOString().slice(0, 10)
  if (localStorage.getItem('ytx-reminder-date') === today) return
  localStorage.setItem('ytx-reminder-date', today)
  new Notification('研途智学', {
    body: shell.overdue
      ? `有 ${shell.overdue} 个任务已逾期，${pendingCount.value} 个今日待完成`
      : `今天还有 ${pendingCount.value} 个任务待完成`,
  })
}

async function refreshShell(): Promise<void> {
  if (!session.user) return
  try {
    const dashboard = await request<Dashboard>('/dashboard')
    shell.daysToExam = dashboard.days_to_exam
    shell.todayCompleted = dashboard.today_completed
    shell.todayTotal = dashboard.today_total
    shell.overdue = dashboard.overdue_count
    shell.streak = dashboard.streak_days
    shell.average = dashboard.average_mastery
    maybeShowBrowserReminder()
  } catch {
    // 页面自己会显示具体错误，这里静默失败即可
  }
}

function openNotification(page: string): void {
  showNotifications.value = false
  changePage(page)
}

function toggleNotifications(): void {
  showNotifications.value = !showNotifications.value
  showCalendar.value = false
}

function toggleCalendar(): void {
  showCalendar.value = !showCalendar.value
  showNotifications.value = false
}

function openTaskDate(date: string): void {
  showCalendar.value = false
  showMobileNav.value = false
  activeNav.value = 'tasks'
  window.location.hash = `#/tasks?date=${date}`
}

function onFocusSaved(): void {
  void refreshShell()
}

function changePage(id: string): void {
  if (!validPages.has(id)) return
  activeNav.value = id
  showMobileNav.value = false
  if (window.location.hash !== `#/${id}`) window.location.hash = `#/${id}`
}

function onHashChange(): void {
  activeNav.value = readHash()
}

function handleUnauthorized(): void {
  logout()
  activeNav.value = 'overview'
  window.history.replaceState(null, '', window.location.pathname + window.location.search)
}

function onGoalSaved(): void {
  dataVersion.value += 1
  void refreshShell()
}

function handleLogout(): void {
  logout()
  activeNav.value = 'overview'
  window.history.replaceState(null, '', window.location.pathname + window.location.search)
}

watch(activeNav, () => {
  void refreshShell()
})

watch(
  () => session.user,
  (user) => {
    if (user) {
      void loadMeta(true).catch(() => {})
      void refreshShell()
    } else {
      resetMeta()
    }
  },
)

onMounted(async () => {
  window.addEventListener('hashchange', onHashChange)
  window.addEventListener('ytx-unauthorized', handleUnauthorized)
  window.addEventListener('ytx-focus-saved', onFocusSaved)
  await restoreSession()
})

onBeforeUnmount(() => {
  window.removeEventListener('hashchange', onHashChange)
  window.removeEventListener('ytx-unauthorized', handleUnauthorized)
  window.removeEventListener('ytx-focus-saved', onFocusSaved)
})
</script>

<template>
  <div v-if="session.checking" class="boot-screen">正在恢复登录状态…</div>
  <LoginPage v-else-if="!session.user" />

  <div v-else class="app-shell">
    <div v-if="showMobileNav" class="mobile-nav-backdrop" @click="showMobileNav = false"></div>
    <aside class="sidebar" :class="{ 'sidebar-open': showMobileNav }">
      <div class="brand">
        <div class="brand-mark">研</div>
        <div>
          <strong>研途智学</strong>
          <span>个人备考工作台</span>
        </div>
      </div>

      <nav class="primary-nav" aria-label="主导航">
        <button
          v-for="item in navItems"
          :key="item.id"
          class="nav-item"
          :class="{ active: activeNav === item.id }"
          type="button"
          @click="changePage(item.id)"
        >
          <span class="nav-icon">{{ item.icon }}</span>
          <span>{{ item.label }}</span>
          <span v-if="item.id === 'tasks' && pendingCount" class="nav-count">{{ pendingCount }}</span>
        </button>
      </nav>

      <div class="sidebar-spacer"></div>

      <div class="goal-mini-card">
        <span class="eyebrow">距离考试</span>
        <strong>{{ shell.daysToExam }}<small> 天</small></strong>
        <div class="mini-progress"><span :style="{ width: `${todayRate}%` }"></span></div>
        <span class="muted-text">
          今日完成 {{ shell.todayCompleted }}/{{ shell.todayTotal }} · 掌握度 {{ shell.average }}%
          <template v-if="shell.overdue"> · 逾期 {{ shell.overdue }}</template>
        </span>
      </div>

      <div class="profile-row">
        <button class="profile-button" type="button" @click="showGoalDialog = true">
          <span class="avatar">{{ session.user.display_name.slice(0, 1) }}</span>
          <span class="profile-copy"><strong>{{ session.user.display_name }}</strong><small>考研目标设置</small></span>
        </button>
        <button class="icon-button" type="button" title="账户设置" aria-label="账户设置" @click="showAccountDialog = true">⚙</button>
        <button class="icon-button" type="button" title="退出登录" aria-label="退出登录" @click="handleLogout">⎋</button>
      </div>
    </aside>

    <main class="main-content">
      <header class="topbar">
        <button class="mobile-menu" type="button" aria-label="打开导航" @click="showMobileNav = !showMobileNav">☰</button>
        <div class="breadcrumb"><span>我的空间</span><b>/</b><strong>{{ activePageTitle }}</strong></div>
        <div class="topbar-actions">
          <span class="sync-badge" title="数据已保存到后端数据库">后端数据</span>
          <div class="notification-wrap">
            <button
              class="icon-button notification-button"
              type="button"
              :title="notifyTitle"
              @click="toggleNotifications"
            >♧<i v-if="pendingCount || shell.overdue"></i></button>
            <div v-if="showNotifications" class="notification-backdrop" @click="showNotifications = false"></div>
            <div v-if="showNotifications" class="notification-panel" @click.stop>
              <p class="overline">Reminders</p>
              <button
                v-for="(item, index) in notifications"
                :key="index"
                class="notification-item"
                type="button"
                @click="openNotification(item.page)"
              >
                <strong>{{ item.title }}</strong>
                <span>{{ item.desc }}</span>
              </button>
              <button class="notification-item reminder-toggle" type="button" @click="enableReminders">
                <strong>{{ reminderEnabled ? '浏览器提醒已开启' : '开启浏览器提醒' }}</strong>
                <span>每天首次打开时提醒待办与逾期</span>
              </button>
            </div>
          </div>
          <div class="calendar-wrap">
            <button
              class="date-chip"
              type="button"
              :title="`已连续学习 ${shell.streak} 天，点击查看学习日历`"
              @click="toggleCalendar"
            >◷ <span class="date-chip-label">{{ formattedDate }}</span></button>
            <StudyCalendar v-if="showCalendar" @close="showCalendar = false" @select="openTaskDate" />
          </div>
        </div>
      </header>

      <component :is="currentPage" :key="`${activeNav}-${dataVersion}`" @navigate="changePage" @open-goal="showGoalDialog = true" />
    </main>
    <PomodoroTimer />
  </div>

  <Transition name="toast">
    <div v-if="toast.message" class="toast-message" :class="{ 'toast-error': toast.kind === 'error' }">
      {{ toast.kind === 'error' ? '!' : '✓' }} {{ toast.message }}
    </div>
  </Transition>

  <AccountDialog v-if="showAccountDialog" @close="showAccountDialog = false" />

  <GoalDialog
    v-if="showGoalDialog"
    @close="showGoalDialog = false"
    @saved="onGoalSaved"
  />
</template>


