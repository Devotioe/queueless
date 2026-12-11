import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { I18nProvider } from './i18n'
import { AuthProvider } from './auth'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <I18nProvider>
      <AuthProvider portal="store">
        <App />
      </AuthProvider>
    </I18nProvider>
  </StrictMode>,
)
