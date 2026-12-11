import { useCallback } from 'react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from './AuthContext.jsx'
import { marcarSalida } from './sesion.js'

/**
 * Cierra la sesión y vuelve al login.
 * Pide confirmación para que un toque accidental no saque al usuario.
 */
export function useCerrarSesion() {
  const { cerrarSesion } = useAuth()
  const navegar = useNavigate()

  return useCallback(() => {
    if (!window.confirm('¿Querés cerrar sesión?')) return
    marcarSalida()
    navegar('/login', { replace: true, state: { desde: '/' } })
    cerrarSesion()
  }, [cerrarSesion, navegar])
}
