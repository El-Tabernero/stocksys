import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import App from './App.jsx'
import { AuthProvider } from './auth/AuthContext.jsx'
import { PreferenciasProvider } from './preferencias/PreferenciasContext.jsx'
import { TemaProvider } from './theme/TemaContext.jsx'
import './styles.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <TemaProvider>
        <PreferenciasProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </PreferenciasProvider>
      </TemaProvider>
    </BrowserRouter>
  </StrictMode>,
)

// El service worker se registra solo en producción (build/preview).
// En `npm run dev` se evita cachear módulos de Vite.
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // Sin service worker la app sigue funcionando, solo pierde el modo offline.
    })
  })
}
