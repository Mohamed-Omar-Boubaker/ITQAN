import { useCallback, useEffect, useState } from 'react'

type Theme = 'light' | 'dark'
const read = (): Theme => {
  try {
    const s = localStorage.getItem('llmforge.theme')
    if (s === 'light' || s === 'dark') return s
  } catch { /* storage unavailable */ }
  return 'dark'
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(read)
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    document.documentElement.classList.toggle('light', theme === 'light')
    try { localStorage.setItem('llmforge.theme', theme) } catch { /* ignore */ }
  }, [theme])
  const toggle = useCallback(() => setTheme((t) => (t === 'dark' ? 'light' : 'dark')), [])
  return { theme, toggle }
}
