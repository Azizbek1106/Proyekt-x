/**
 * Android-only glue. Plugins are imported lazily so the web build never loads them.
 */
import { isNativeApp } from './server'

export async function initNative(): Promise<void> {
  if (!isNativeApp()) return
  try {
    const { App } = await import('@capacitor/app')
    // hardware back button: navigate back inside the app, leave only from the first screen
    await App.addListener('backButton', ({ canGoBack }) => {
      if (canGoBack) window.history.back()
      else void App.exitApp()
    })
  } catch (e) {
    console.warn('native init skipped', e) // never let a missing plugin break the UI
  }
}

export async function setNativeTheme(theme: 'dark' | 'light'): Promise<void> {
  if (!isNativeApp()) return
  try {
    const { StatusBar, Style } = await import('@capacitor/status-bar')
    await StatusBar.setStyle({ style: theme === 'dark' ? Style.Dark : Style.Light })
  } catch {
    /* status bar styling is cosmetic */
  }
}
