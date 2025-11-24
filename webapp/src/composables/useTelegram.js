import { ref, computed, onMounted } from 'vue'

export function useTelegram() {
  const tg = window.Telegram?.WebApp
  const user = ref(null)
  const initData = ref('')
  const colorScheme = ref('light')
  const isReady = ref(false)
  const isTelegramWebApp = ref(false)

  onMounted(() => {
    // Check if we have real Telegram data (not just SDK loaded)
    if (tg && (tg.initData || tg.initDataUnsafe?.user)) {
      // Running in Telegram Mini App - SDK + real data
      isTelegramWebApp.value = true

      // Expand WebApp to full height
      tg.expand()

      // Get user data
      user.value = tg.initDataUnsafe?.user

      // Get initData for API authentication
      initData.value = tg.initData

      // Get color scheme
      colorScheme.value = tg.colorScheme

      // Enable close confirmation
      tg.enableClosingConfirmation()

      // Mark as ready
      tg.ready()
      isReady.value = true

      // Set header and background colors to match our theme
      const darkColor = '#0d0d0d'  // Obsidian black
      const lightColor = '#fafafa'  // Pearl white
      const bgColor = colorScheme.value === 'dark' ? darkColor : lightColor

      tg.setHeaderColor(bgColor)
      tg.setBackgroundColor(bgColor)
    } else {
      // Running as standalone website - SDK may be loaded but no Telegram data
      isTelegramWebApp.value = false
      isReady.value = true

      // Set default color scheme based on browser preference
      if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
        colorScheme.value = 'dark'
      } else {
        colorScheme.value = 'light'
      }
    }
  })

  // Computed properties
  const isDark = computed(() => colorScheme.value === 'dark')
  const userId = computed(() => user.value?.id)
  const userName = computed(() => {
    if (!user.value) return ''
    return user.value.first_name + (user.value.last_name ? ' ' + user.value.last_name : '')
  })

  // Methods
  const showAlert = (message) => {
    if (tg) {
      tg.showAlert(message)
    }
  }

  const showConfirm = (message) => {
    return new Promise((resolve) => {
      if (tg) {
        tg.showConfirm(message, resolve)
      } else {
        resolve(window.confirm(message))
      }
    })
  }

  const close = () => {
    if (tg) {
      tg.close()
    }
  }

  const hapticFeedback = (type = 'impact', style = 'medium') => {
    if (tg?.HapticFeedback) {
      if (type === 'impact') {
        tg.HapticFeedback.impactOccurred(style)
      } else if (type === 'notification') {
        tg.HapticFeedback.notificationOccurred(style)
      } else if (type === 'selection') {
        tg.HapticFeedback.selectionChanged()
      }
    }
  }

  return {
    tg,
    user,
    userId,
    userName,
    initData,
    colorScheme,
    isDark,
    isReady,
    isTelegramWebApp,
    showAlert,
    showConfirm,
    close,
    hapticFeedback
  }
}
