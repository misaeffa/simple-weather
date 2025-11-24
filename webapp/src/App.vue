<template>
  <div :class="['app', isDark ? 'theme-dark' : 'theme-light']">
    <!-- Main content -->
    <div
      class="content"
      @touchstart="handleTouchStart"
      @touchmove="handleTouchMove"
      @touchend="handleTouchEnd"
    >
      <!-- Header: Location and Date/Time -->
      <div class="header-section">
        <div class="header-left">
          <div class="location-wrapper">
            <svg class="location-icon" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none">
              <path d="M12 14L12 22M12 14C15.3137 14 18 11.3137 18 8C18 4.68629 15.3137 2 12 2C8.68629 2 6 4.68629 6 8C6 11.3137 8.68629 14 12 14Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <div v-if="!editingLocation" class="location-text" @click="startEditLocation">
              {{ userLocation ? userLocation.name : 'Выберите город' }}
            </div>
            <input
              v-else
              ref="locationInput"
              v-model="citySearch"
              class="location-input"
              placeholder="Введите город"
              @blur="cancelEditLocation"
              @input="handleCitySearch"
            />

            <!-- City autocomplete dropdown -->
            <div v-if="editingLocation && (searchingCities || cityOptions.length > 0)" class="city-dropdown">
              <div v-if="searchingCities" class="city-option loading">
                ищу на карте<span class="dots"></span>
              </div>
              <div
                v-else
                v-for="city in cityOptions"
                :key="city.value"
                class="city-option"
                @mousedown.prevent="handleCitySelect(city.value)"
              >
                {{ city.label }}
              </div>
            </div>
          </div>

          <!-- Time selector for desktop (hidden on mobile) -->
          <div v-if="userLocation" class="time-selector time-selector-header">
            <span
              :class="['time-option', { active: activeTime === 'today' }]"
              @click="selectTime('today')"
            >
              сегодня
            </span>
            <span class="separator">/</span>
            <span
              :class="['time-option', { active: activeTime === 'tomorrow' }]"
              @click="selectTime('tomorrow')"
            >
              завтра
            </span>
            <span class="separator">/</span>
            <span
              :class="['time-option', { active: activeTime === 'week' }]"
              @click="selectTime('week')"
            >
              неделя
            </span>
          </div>
        </div>

        <div class="header-right">
          <div v-if="currentWeather" class="current-weather">
            <WeatherIcon
              :weather-code="currentWeather.weather_code"
              :is-day="currentWeather.is_day"
              :size="16"
            />
            <span class="temperature">{{ Math.round(currentWeather.temp) }}°</span>
          </div>
          <div class="datetime-column">
            {{ currentDateTime }}
          </div>
        </div>
      </div>

      <!-- Main content area -->
      <div v-if="userLocation" class="main-content">
        <!-- Time selector for mobile (hidden on desktop) -->
        <div class="time-selector time-selector-mobile">
          <span
            :class="['time-option', { active: activeTime === 'today' }]"
            @click="selectTime('today')"
          >
            сегодня
          </span>
          <span class="separator">/</span>
          <span
            :class="['time-option', { active: activeTime === 'tomorrow' }]"
            @click="selectTime('tomorrow')"
          >
            завтра
          </span>
          <span class="separator">/</span>
          <span
            :class="['time-option', { active: activeTime === 'week' }]"
            @click="selectTime('week')"
          >
            неделя
          </span>
        </div>

        <!-- Weather content -->
        <div class="weather-section" :class="{ 'editing-location': editingLocation }">
          <!-- Weather text -->
          <div
            class="weather-text"
            :class="{ 'transitioning': isTransitioning }"
            :style="{ transform: isSwiping ? `translateX(${touchDeltaX}px)` : 'translateX(0)' }"
          >
            <span v-if="loadingWeather" class="loading-text">
              {{ loadingMessage }}<span class="dots"></span>
            </span>
            <span v-else>{{ currentWeatherText || 'Нет данных' }}</span>
          </div>
        </div>
      </div>

      <!-- Info button -->
      <button v-if="userLocation" class="info-button" @click="openInfoModal">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M12 6.01953V6M12 10V18M22 12C22 17.5228 17.5228 22 12 22C6.47715 22 2 17.5228 2 12C2 6.47715 6.47715 2 12 2C17.5228 2 22 6.47715 22 12Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </button>

      <!-- Swipe hint -->
      <div v-if="userLocation" class="swipe-hint">
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M18 7L13 12L18 17M11 7L6 12L11 17" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <span class="swipe-text">свайпай</span>
        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" style="transform: scaleX(-1)">
          <path d="M18 7L13 12L18 17M11 7L6 12L11 17" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
    </div>

    <!-- Info Modal -->
    <div v-if="showInfo" class="modal-backdrop" @click="closeInfoModal">
      <div class="modal-content" @click.stop>
        <p class="modal-text">
          weather — это самое простое приложение погоды. ничего лишнего — только текст.
        </p>
        <button class="modal-button" @click="closeInfoModal">
          понятно
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, nextTick, defineAsyncComponent } from 'vue'
import { useTelegram } from './composables/useTelegram'
import { useWeather } from './composables/useWeather'
import { setInitData } from './api/client'

// Lazy load WeatherIcon component for better performance
const WeatherIcon = defineAsyncComponent(() =>
  import('./components/WeatherIcon.vue')
)

// Telegram WebApp
const { initData, isDark, isReady, isTelegramWebApp, hapticFeedback } = useTelegram()

// Weather API
const { loading, getUser, getWeather, searchCities, setLocation, getCurrentWeather, getWeatherPublic, getCurrentWeatherPublic } = useWeather()

// Loading messages
const LOADING_MESSAGES = [
  'смотрю в окно',
  'советуюсь с облаками',
  'спрашиваю у синоптиков',
  'проверяю термометр',
  'анализирую погоду',
  'измеряю температуру'
]

// State
const userLocation = ref(null)
const locationTimezone = ref(null)
const editingLocation = ref(false)
const citySearch = ref('')
const cityOptions = ref([])
const searchingCities = ref(false)
const locationInput = ref(null)

// Weather state
const activeTime = ref('today')
const loadingWeather = ref(false)
const loadingMessage = ref('')
const weatherToday = ref('')
const weatherTomorrow = ref('')
const weatherWeek = ref('')

// Swipe state
const touchStartX = ref(0)
const touchEndX = ref(0)
const touchDeltaX = ref(0)
const isSwiping = ref(false)
const isTransitioning = ref(false)

// Date/time state
const currentDateTime = ref('')

// Current weather state
const currentWeather = ref(null)

// Info modal state
const showInfo = ref(false)

// Open/close info modal with haptic feedback
const openInfoModal = () => {
  hapticFeedback('impact', 'light')
  showInfo.value = true
}

const closeInfoModal = () => {
  hapticFeedback('impact', 'light')
  showInfo.value = false
}

// localStorage functions
const saveLocationToStorage = (location, timezone = null) => {
  const data = { ...location, timezone }
  localStorage.setItem('selected_location', JSON.stringify(data))
}

const loadLocationFromStorage = () => {
  try {
    const stored = localStorage.getItem('selected_location')
    if (!stored) return null
    const data = JSON.parse(stored)
    // Extract timezone separately
    if (data.timezone) {
      locationTimezone.value = data.timezone
    }
    return data
  } catch (err) {
    console.error('Failed to load location from localStorage:', err)
    return null
  }
}

// Get random loading message
const getRandomLoadingMessage = () => {
  const index = Math.floor(Math.random() * LOADING_MESSAGES.length)
  return LOADING_MESSAGES[index]
}

// Remove emoji from text
const removeEmoji = (text) => {
  if (!text) return ''
  return text.replace(/[\u{1F600}-\u{1F64F}]|[\u{1F300}-\u{1F5FF}]|[\u{1F680}-\u{1F6FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]|[\u{1F1E0}-\u{1F1FF}]|[\u{1F900}-\u{1F9FF}]|[\u{1FA00}-\u{1FA6F}]|[\u{1FA70}-\u{1FAFF}]|[\u{FE00}-\u{FE0F}]|[\u{200D}]/gu, '').trim()
}

// Current weather text based on active time
const currentWeatherText = computed(() => {
  let text = ''
  if (activeTime.value === 'today') text = weatherToday.value
  else if (activeTime.value === 'tomorrow') text = weatherTomorrow.value
  else if (activeTime.value === 'week') text = weatherWeek.value
  return removeEmoji(text)
})

// Update date/time
const updateDateTime = () => {
  const now = new Date()

  // Use location timezone if available, otherwise use browser timezone
  const timeZone = locationTimezone.value || Intl.DateTimeFormat().resolvedOptions().timeZone

  try {
    // Format date/time for the location's timezone
    const formatter = new Intl.DateTimeFormat('ru-RU', {
      timeZone: timeZone,
      weekday: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    })

    const parts = formatter.formatToParts(now)
    const dayName = parts.find(p => p.type === 'weekday')?.value.toUpperCase() || ''
    const hours = parts.find(p => p.type === 'hour')?.value || '00'
    const minutes = parts.find(p => p.type === 'minute')?.value || '00'

    currentDateTime.value = `${dayName} • ${hours}:${minutes}`
  } catch (err) {
    console.error('Failed to format time:', err)
    // Fallback to simple format
    const days = ['ВС', 'ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ']
    const dayName = days[now.getDay()]
    const hours = String(now.getHours()).padStart(2, '0')
    const minutes = String(now.getMinutes()).padStart(2, '0')
    currentDateTime.value = `${dayName} • ${hours}:${minutes}`
  }
}

// Sync time updates with start of each minute
const startDateTimeSync = () => {
  // Update immediately
  updateDateTime()

  // Calculate ms until next minute starts
  const now = new Date()
  const msUntilNextMinute = (60 - now.getSeconds()) * 1000 - now.getMilliseconds()

  // First update at start of next minute
  setTimeout(() => {
    updateDateTime()
    // Then update every minute exactly
    setInterval(updateDateTime, 60000)
  }, msUntilNextMinute)
}

// Load current weather
const loadCurrentWeather = async () => {
  try {
    let data

    if (isTelegramWebApp.value) {
      // Mini App mode - authenticated API
      data = await getCurrentWeather()
    } else {
      // Browser mode - public API
      if (!userLocation.value) return
      data = await getCurrentWeatherPublic(userLocation.value.lat, userLocation.value.lon)
    }

    currentWeather.value = data

    // Save timezone from weather response
    if (data.timezone) {
      locationTimezone.value = data.timezone
      // Update time display immediately
      updateDateTime()
    }
  } catch (err) {
    console.error('Current weather load error:', err)
  }
}

// Load user data
const loadUser = async () => {
  try {
    if (isTelegramWebApp.value) {
      // Mini App mode - load from server
      const data = await getUser()
      userLocation.value = data.location
      // Extract timezone from location
      if (data.location?.timezone) {
        locationTimezone.value = data.location.timezone
        updateDateTime()
      }
    } else {
      // Browser mode - load from localStorage (timezone extracted in loadLocationFromStorage)
      userLocation.value = loadLocationFromStorage()
      if (locationTimezone.value) {
        updateDateTime()
      }
    }

    // Load all weather data in parallel if location exists
    if (userLocation.value) {
      loadingMessage.value = getRandomLoadingMessage()
      loadingWeather.value = true
      await Promise.all([
        loadWeatherData('today'),
        loadWeatherData('tomorrow'),
        loadWeatherData('week'),
        loadCurrentWeather()
      ])
      loadingWeather.value = false
    }
  } catch (err) {
    console.error('User load error:', err)
    loadingWeather.value = false
  }
}

// Load weather data (without managing loadingWeather state)
const loadWeatherData = async (type) => {
  try {
    let data

    if (isTelegramWebApp.value) {
      // Mini App mode - authenticated API
      data = await getWeather(type)
    } else {
      // Browser mode - public API
      if (!userLocation.value) return
      data = await getWeatherPublic(userLocation.value.name, userLocation.value.lat, userLocation.value.lon, type)
    }

    if (type === 'today') weatherToday.value = data.phrase
    else if (type === 'tomorrow') weatherTomorrow.value = data.phrase
    else if (type === 'week') weatherWeek.value = data.phrase
  } catch (err) {
    console.error('Weather load error:', err)
  }
}

// Internal time selection without animations/haptic (for swipe)
const selectTimeInternal = (time) => {
  activeTime.value = time
}

// Public time selection with smooth transition (for clicks)
const selectTime = async (time) => {
  if (isTransitioning.value || activeTime.value === time) return

  isTransitioning.value = true

  // Fade out
  await new Promise(resolve => setTimeout(resolve, 150))

  // Change content
  activeTime.value = time

  // Fade in
  await new Promise(resolve => setTimeout(resolve, 150))

  isTransitioning.value = false

  // Haptic feedback
  hapticFeedback('impact', 'light')
}

// Handle touch start
const handleTouchStart = (e) => {
  touchStartX.value = e.touches[0].clientX
  isSwiping.value = true
}

// Handle touch move
const handleTouchMove = (e) => {
  if (!isSwiping.value || !userLocation.value) return
  const currentX = e.touches[0].clientX
  touchDeltaX.value = currentX - touchStartX.value
}

// Handle touch end
const handleTouchEnd = (e) => {
  touchEndX.value = e.changedTouches[0].clientX
  handleSwipe()
  // Reset swipe state
  isSwiping.value = false
  touchDeltaX.value = 0
}

// Handle swipe gesture
const handleSwipe = () => {
  // Only handle swipes when location is set
  if (!userLocation.value) return

  const swipeDistance = touchEndX.value - touchStartX.value
  const minSwipeDistance = 50

  let didSwipe = false

  // Swipe left (next forecast)
  if (swipeDistance < -minSwipeDistance) {
    if (activeTime.value === 'today') {
      selectTimeInternal('tomorrow')
      didSwipe = true
    } else if (activeTime.value === 'tomorrow') {
      selectTimeInternal('week')
      didSwipe = true
    }
  }
  // Swipe right (previous forecast)
  else if (swipeDistance > minSwipeDistance) {
    if (activeTime.value === 'week') {
      selectTimeInternal('tomorrow')
      didSwipe = true
    } else if (activeTime.value === 'tomorrow') {
      selectTimeInternal('today')
      didSwipe = true
    }
  }

  // Single haptic feedback at the end if swipe was successful
  if (didSwipe) {
    hapticFeedback('impact', 'light')
  }
}

// Start editing location
const startEditLocation = () => {
  hapticFeedback('selection')
  editingLocation.value = true
  citySearch.value = ''
  cityOptions.value = []
  nextTick(() => {
    locationInput.value?.focus()
  })
}

// Cancel editing location
const cancelEditLocation = () => {
  setTimeout(() => {
    editingLocation.value = false
    citySearch.value = ''
    cityOptions.value = []
  }, 200) // Delay to allow city selection click
}

// City search with debounce
let searchTimeout
const handleCitySearch = async () => {
  if (searchTimeout) clearTimeout(searchTimeout)

  if (citySearch.value.length < 2) {
    cityOptions.value = []
    searchingCities.value = false
    return
  }

  searchingCities.value = true

  searchTimeout = setTimeout(async () => {
    try {
      const cities = await searchCities(citySearch.value)
      cityOptions.value = cities.map(city => ({
        label: removeEmoji(city.display_name),
        value: JSON.stringify(city)
      }))
    } catch (err) {
      console.error('City search error:', err)
    } finally {
      searchingCities.value = false
    }
  }, 300)
}

// Handle city select
const handleCitySelect = async (value) => {
  try {
    hapticFeedback('impact', 'medium')
    const city = JSON.parse(value)
    const location = { name: city.name, lat: city.lat, lon: city.lon }

    // Reset timezone - will be loaded with weather data
    locationTimezone.value = null

    if (isTelegramWebApp.value) {
      // Mini App mode - bind to user
      const response = await setLocation(location)
      // Save timezone from response if available
      if (response.location?.timezone) {
        locationTimezone.value = response.location.timezone
        updateDateTime()
      }
    } else {
      // Browser mode - timezone will be loaded with weather data
      // Just save location for now
      saveLocationToStorage(location, null)
    }

    userLocation.value = location
    editingLocation.value = false
    citySearch.value = ''
    cityOptions.value = []

    // Reload weather for new location (all in parallel)
    weatherToday.value = ''
    weatherTomorrow.value = ''
    weatherWeek.value = ''
    loadingMessage.value = getRandomLoadingMessage()
    loadingWeather.value = true
    await Promise.all([
      loadWeatherData('today'),
      loadWeatherData('tomorrow'),
      loadWeatherData('week'),
      loadCurrentWeather() // This will update timezone and time
    ])
    loadingWeather.value = false

    // Save timezone to localStorage for browser mode
    if (!isTelegramWebApp.value && locationTimezone.value) {
      saveLocationToStorage(location, locationTimezone.value)
    }
  } catch (err) {
    console.error('City select error:', err)
  }
}

// Initialize
watch(isReady, (ready) => {
  if (ready) {
    if (isTelegramWebApp.value && initData.value) {
      // Mini App mode - set auth data
      setInitData(initData.value)
    } else {
      // Browser mode - ensure no auth header is sent
      setInitData(null)
    }
    // Load user data (from server or localStorage)
    loadUser()
  }
})

onMounted(() => {
  // Initialize date/time with sync to start of each minute
  startDateTimeSync()

  if (isReady.value) {
    if (isTelegramWebApp.value && initData.value) {
      // Mini App mode - set auth data
      setInitData(initData.value)
    } else {
      // Browser mode - ensure no auth header is sent
      setInitData(null)
    }
    // Load user data (from server or localStorage)
    loadUser()
  }
})
</script>

<style scoped>
/* Reset */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

.app {
  min-height: 100vh;
  font-family: 'Commissioner', -apple-system, BlinkMacSystemFont, sans-serif;
  transition: background-color 0.3s ease, color 0.3s ease;
  padding: 32px 24px;
}

/* Light theme */
.theme-light {
  background-color: #fafafa;
  color: #1a1a1a;
}

/* Dark theme */
.theme-dark {
  background-color: #0d0d0d;
  color: #e8e8e8;
}

/* Content */
.content {
  max-width: 600px;
  margin: 0 auto;
  min-height: calc(100vh - 64px); /* Fill screen height minus padding */
  touch-action: pan-y; /* Allow vertical scroll, handle horizontal swipes */
  user-select: none; /* Prevent text selection during swipe */
  display: flex;
  flex-direction: column;
}

/* Main content area (time selector + weather) */
.main-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

/* Header section */
.header-section {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 24px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 24px;
}

.location-wrapper {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding-bottom: 3px;
  border-bottom: 1px solid currentColor;
}

.location-text {
  font-size: 18px;
  font-weight: 400;
  letter-spacing: 0.3px;
  cursor: pointer;
  transition: opacity 0.2s ease;
  text-transform: lowercase;
}

.location-text:hover {
  opacity: 0.7;
}

.location-icon {
  flex-shrink: 0;
  opacity: 0.8;
  transition: opacity 0.2s ease;
}

.location-wrapper:hover .location-icon {
  opacity: 1;
}

.header-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.current-weather {
  display: flex;
  align-items: center;
  gap: 4px;
  opacity: 0.5;
}

.temperature {
  font-size: 12px;
  font-weight: 400;
  letter-spacing: 0.3px;
  font-variant-numeric: tabular-nums;
}

.datetime-column {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.5px;
  text-transform: uppercase;
  opacity: 0.5;
  font-variant-numeric: tabular-nums;
}

.location-input {
  font-size: 18px;
  font-weight: 400;
  letter-spacing: 0.3px;
  background: transparent;
  border: none;
  outline: none;
  color: inherit;
  padding: 0;
  width: 200px;
  font-family: inherit;
  text-transform: lowercase;
}

.location-input::placeholder {
  opacity: 0.5;
  text-transform: lowercase;
}

/* Keyframe animations */
@keyframes fadeInScale {
  from {
    opacity: 0;
    transform: scale(0.95) translateY(-5px);
  }
  to {
    opacity: 1;
    transform: scale(1) translateY(0);
  }
}

@keyframes fadeInScaleModal {
  from {
    opacity: 0;
    transform: scale(0.9);
  }
  to {
    opacity: 1;
    transform: scale(1);
  }
}

/* City dropdown */
.city-dropdown {
  position: absolute;
  top: calc(100% + 8px);
  left: -6px;
  min-width: 250px;
  border-radius: 8px;
  overflow: hidden;
  z-index: 10;
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  animation: fadeInScale 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  transform-origin: top left;
}

.theme-light .city-dropdown {
  background: rgba(250, 250, 250, 0.7);
  border: 1px solid rgba(0, 0, 0, 0.08);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.12);
}

.theme-dark .city-dropdown {
  background: rgba(15, 15, 15, 0.7);
  border: 1px solid rgba(255, 255, 255, 0.12);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
}

.city-option {
  padding: 12px 16px;
  cursor: pointer;
  transition: opacity 0.2s ease;
  font-size: 16px;
  text-transform: lowercase;
}

.city-option.loading {
  cursor: default;
  opacity: 0.6;
}

.city-option:hover:not(.loading) {
  opacity: 0.7;
}

.theme-light .city-option:hover:not(.loading) {
  background: #f0f0f0;
}

.theme-dark .city-option:hover:not(.loading) {
  background: #1a1a1a;
}

/* Time selector */
.time-selector {
  font-size: 22px;
  font-weight: 500;
  letter-spacing: 0.5px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  position: relative;
  flex-shrink: 0;
}

/* Weather section */
.weather-section {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 0;
  margin-top: -8vh;
  transition: opacity 0.2s ease;
}

.weather-section.editing-location {
  opacity: 0;
  pointer-events: none;
}

.time-option {
  cursor: pointer;
  transition: opacity 0.2s ease, transform 0.2s ease;
  position: relative;
  padding-bottom: 6px;
  text-transform: lowercase;
}

.time-option:hover {
  opacity: 0.7;
  transform: scale(1.02);
}

.time-option.active {
  opacity: 1;
}

/* Animated underline */
.time-option.active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 2px;
  background-color: currentColor;
  animation: underlineSlide 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

@keyframes underlineSlide {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

.separator {
  opacity: 0.3;
  user-select: none;
  font-weight: 300;
}

/* Weather text */
.weather-text {
  font-family: 'JetBrains Mono', monospace;
  font-size: 26px;
  font-weight: 400;
  line-height: 1.4;
  letter-spacing: -0.02em;
  transition: opacity 0.3s cubic-bezier(0.4, 0, 0.2, 1), transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  will-change: transform, opacity;
  text-align: center;
  max-width: 500px;
  text-transform: lowercase;
}

.weather-text.transitioning {
  opacity: 0;
  transform: translateY(10px);
}


/* Loading text with animated dots */
.loading-text {
  display: inline-flex;
  align-items: center;
  font-size: 26px;
}

.dots::after {
  content: '...';
  display: inline-block;
  width: 30px;
  text-align: left;
  animation: dots 1.5s steps(4, end) infinite;
}

@keyframes dots {
  0%, 20% {
    content: '';
  }
  40% {
    content: '.';
  }
  60% {
    content: '..';
  }
  80%, 100% {
    content: '...';
  }
}

/* Swipe hint */
.swipe-hint {
  position: fixed;
  bottom: 20px;
  left: 0;
  right: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  opacity: 0.5;
  pointer-events: none;
}

.swipe-hint svg {
  flex-shrink: 0;
}

.swipe-text {
  font-size: 12px;
  font-weight: 400;
  letter-spacing: 0.5px;
  text-transform: lowercase;
}

/* Info button */
.info-button {
  position: fixed;
  bottom: 20px;
  left: 24px;
  background: none;
  border: none;
  padding: 0;
  margin: 0;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: inherit;
  opacity: 0.5;
  transition: opacity 0.2s ease;
  z-index: 10;
}

.info-button:hover {
  opacity: 0.7;
}

.info-button svg {
  flex-shrink: 0;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 24px;
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.theme-light .modal-backdrop {
  background: rgba(0, 0, 0, 0.4);
}

.theme-dark .modal-backdrop {
  background: rgba(0, 0, 0, 0.6);
}

.modal-content {
  max-width: 400px;
  width: 100%;
  padding: 32px 24px 24px;
  border-radius: 16px;
  display: flex;
  flex-direction: column;
  gap: 24px;
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  animation: fadeInScaleModal 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.theme-light .modal-content {
  background: rgba(250, 250, 250, 0.75);
  border: 1px solid rgba(0, 0, 0, 0.1);
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.15);
}

.theme-dark .modal-content {
  background: rgba(13, 13, 13, 0.75);
  border: 1px solid rgba(255, 255, 255, 0.15);
  box-shadow: 0 16px 48px rgba(0, 0, 0, 0.6);
}

.modal-text {
  font-size: 16px;
  font-weight: 400;
  line-height: 1.5;
  letter-spacing: 0.3px;
  text-align: center;
  text-transform: lowercase;
}

.modal-button {
  background: none;
  border: none;
  padding: 12px 24px;
  font-size: 16px;
  font-weight: 400;
  letter-spacing: 0.3px;
  text-transform: lowercase;
  cursor: pointer;
  font-family: inherit;
  color: inherit;
  transition: opacity 0.2s ease;
  align-self: center;
  border-bottom: 1px solid currentColor;
}

.modal-button:hover {
  opacity: 0.7;
}

/* Desktop adaptations */
@media (min-width: 768px) {
  /* Hide mobile time selector */
  .time-selector-mobile {
    display: none;
  }

  /* Show desktop time selector in header */
  .time-selector-header {
    display: flex;
  }

  /* Adjust time selector size for header */
  .time-selector-header {
    font-size: 16px;
  }

  /* Hide swipe hint on desktop */
  .swipe-hint {
    display: none;
  }

  /* Full width header on desktop */
  .app {
    padding: 32px 0;
  }

  .content {
    max-width: none;
    padding: 0;
  }

  /* Header spans full width */
  .header-section {
    align-items: center;
    padding: 0 24px;
    margin-bottom: 0;
  }

  .header-left {
    flex-wrap: wrap;
    align-items: center;
  }

  /* Center weather content */
  .main-content {
    max-width: 800px;
    margin: 0 auto;
    padding: 0 24px;
  }

  /* Adjust weather section for desktop */
  .weather-section {
    margin-top: 0;
  }

  /* Info button aligned to left edge */
  .info-button {
    left: 24px;
  }
}

/* Mobile: hide header time selector */
@media (max-width: 767px) {
  .time-selector-header {
    display: none;
  }
}

/* Respect prefers-reduced-motion */
@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
</style>

