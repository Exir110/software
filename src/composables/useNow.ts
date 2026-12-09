import { onBeforeUnmount, ref } from 'vue'

export function useNow(intervalMs = 15000) {
  const now = ref(Date.now())
  const timer = window.setInterval(() => {
    now.value = Date.now()
  }, intervalMs)
  onBeforeUnmount(() => window.clearInterval(timer))
  return now
}
