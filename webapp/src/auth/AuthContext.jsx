import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'

import { apiFetch, limpiarCacheApi } from '../api/client.js'

const TOKEN_KEY = 'stocksys.token'
const USER_KEY = 'stocksys.usuario'

const AuthContext = createContext(null)

function leerUsuarioGuardado() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY))
  } catch {
    return null
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY))
  const [usuario, setUsuario] = useState(leerUsuarioGuardado)

  const guardarSesion = useCallback((nuevoToken, nuevoUsuario) => {
    limpiarCacheApi()
    localStorage.setItem(TOKEN_KEY, nuevoToken)
    localStorage.setItem(USER_KEY, JSON.stringify(nuevoUsuario))
    setToken(nuevoToken)
    setUsuario(nuevoUsuario)
  }, [])

  const cerrarSesion = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
    setToken(null)
    setUsuario(null)
    limpiarCacheApi()
  }, [])

  useEffect(() => {
    const alVencer = () => cerrarSesion()
    window.addEventListener('stocksys:401', alVencer)
    return () => window.removeEventListener('stocksys:401', alVencer)
  }, [cerrarSesion])

  // Refresca /me/ al abrir la app para tener rol/empresa al día.
  useEffect(() => {
    if (!token) return undefined
    let cancelado = false

    apiFetch('/api/mobile/me/', { token })
      .then((datos) => {
        if (cancelado) return
        setUsuario(datos)
        localStorage.setItem(USER_KEY, JSON.stringify(datos))
      })
      .catch(() => {
        if (cancelado) return
        // Sesiones guardadas antes de los módulos: asumimos inventario para
        // no dejar la app bloqueada si /me/ no responde.
        setUsuario((actual) => {
          if (!actual || Array.isArray(actual.modulos)) return actual
          const conModulos = { ...actual, modulos: ['inventario'] }
          localStorage.setItem(USER_KEY, JSON.stringify(conModulos))
          return conModulos
        })
      })

    return () => {
      cancelado = true
    }
  }, [token])

  const login = useCallback(
    async (username, password) => {
      const datos = await apiFetch('/api/mobile/auth/token/', {
        method: 'POST',
        body: { username, password },
      })
      guardarSesion(datos.token, datos.usuario)
      return datos.usuario
    },
    [guardarSesion],
  )

  const loginInvitado = useCallback(
    async (clave) => {
      const datos = await apiFetch('/api/mobile/auth/invitado/', {
        method: 'POST',
        body: { clave },
      })
      guardarSesion(datos.token, datos.usuario)
      return datos.usuario
    },
    [guardarSesion],
  )

  const valor = useMemo(
    () => ({
      token,
      usuario,
      modulos: Array.isArray(usuario?.modulos) ? usuario.modulos : null,
      esAdmin: usuario?.rol === 'ADMIN' && !usuario?.es_invitado,
      tieneModulo: (codigo) =>
        Array.isArray(usuario?.modulos) && usuario.modulos.includes(codigo),
      login,
      loginInvitado,
      cerrarSesion,
    }),
    [token, usuario, login, loginInvitado, cerrarSesion],
  )

  return <AuthContext.Provider value={valor}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const contexto = useContext(AuthContext)
  if (!contexto) throw new Error('useAuth debe usarse dentro de <AuthProvider>')
  return contexto
}
