import { useCallback, useEffect, useState } from 'react'

import { apiFetch } from '../api/client.js'
import { useAuth } from '../auth/AuthContext.jsx'

/**
 * GET autenticado con estados de carga/error y reintento.
 * Si `ruta` es null (o `activo` es false) no dispara la petición.
 */
export function useApi(ruta, { activo = true } = {}) {
  const { token } = useAuth()
  const [estado, setEstado] = useState({
    datos: null,
    cargando: true,
    error: null,
  })
  const [refresco, setRefresco] = useState(0)

  const recargar = useCallback(() => setRefresco((numero) => numero + 1), [])

  useEffect(() => {
    if (!activo || !token || !ruta) {
      setEstado({ datos: null, cargando: false, error: null })
      return undefined
    }

    const control = new AbortController()
    setEstado({ datos: null, cargando: true, error: null })

    apiFetch(ruta, { token, signal: control.signal })
      .then((datos) => {
        setEstado({ datos, cargando: false, error: null })
      })
      .catch((error) => {
        if (error.name === 'AbortError') return
        setEstado({ datos: null, cargando: false, error })
      })

    return () => control.abort()
  }, [ruta, token, activo, refresco])

  return { ...estado, recargar }
}
