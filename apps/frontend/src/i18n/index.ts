import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import type { Lang } from '@/lib/types'
import en from './en.json'
import ru from './ru.json'
import uz from './uz.json'

export const LANGS: { code: Lang; label: string; short: string }[] = [
  { code: 'uz', label: "O'zbekcha", short: 'UZ' },
  { code: 'ru', label: 'Русский', short: 'RU' },
  { code: 'en', label: 'English', short: 'EN' },
]

export const LOCALES: Record<Lang, string> = { uz: 'uz-Latn-UZ', ru: 'ru-RU', en: 'en-US' }

function detect(): Lang {
  const saved = localStorage.getItem('str.lang')
  if (saved === 'uz' || saved === 'ru' || saved === 'en') return saved
  const nav = (navigator.language || 'uz').toLowerCase()
  if (nav.startsWith('ru')) return 'ru'
  if (nav.startsWith('en')) return 'en'
  return 'uz'
}

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, uz: { translation: uz }, ru: { translation: ru } },
  lng: detect(),
  fallbackLng: 'en',
  interpolation: { escapeValue: false }, // React already escapes
  returnNull: false,
})

i18n.on('languageChanged', (lng) => {
  localStorage.setItem('str.lang', lng)
  document.documentElement.lang = lng
})
document.documentElement.lang = i18n.language

export function currentLang(): Lang {
  const l = i18n.language as Lang
  return l === 'uz' || l === 'ru' || l === 'en' ? l : 'en'
}

export default i18n
