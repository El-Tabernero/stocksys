import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'

import {
  MINUTOS_ALARMA,
  PREFERENCIAS_INICIALES,
} from './constantes.js'

const CLAVE = 'stocksys.preferencias'
const PreferenciasContext = createContext(null)

function leerPreferencias() {
  try {
    const guardadas = JSON.parse(localStorage.getItem(CLAVE))
    if (!guardadas || typeof guardadas !== 'object') {
      return { ...PREFERENCIAS_INICIALES }
    }

    const minutos = Number(guardadas.minutosAlarma)
    return {
      ...PREFERENCIAS_INICIALES,
      ...guardadas,
      alarmaTurnos: guardadas.alarmaTurnos !== false,
      minutosAlarma: MINUTOS_ALARMA.includes(minutos)
        ? minutos
        : PREFERENCIAS_INICIALES.minutosAlarma,
    }
  } catch {
    return { ...PREFERENCIAS_INICIALES }
  }
}

export function PreferenciasProvider({ children }) {
  const [preferencias, setPreferencias] = useState(leerPreferencias)

  useEffect(() => {
    localStorage.setItem(CLAVE, JSON.stringify(preferencias))
  }, [preferencias])

  const setPreferencia = useCallback((clave, valor) => {
    setPreferencias((actuales) => {
      if (clave === 'minutosAlarma') {
        const minutos = Number(valor)
        return {
          ...actuales,
          minutosAlarma: MINUTOS_ALARMA.includes(minutos)
            ? minutos
            : actuales.minutosAlarma,
        }
      }
      return { ...actuales, [clave]: valor }
    })
  }, [])

  const restablecer = useCallback(() => {
    setPreferencias({ ...PREFERENCIAS_INICIALES })
  }, [])

  const valor = useMemo(
    () => ({ preferencias, setPreferencia, restablecer }),
    [preferencias, setPreferencia, restablecer],
  )

  return (
    <PreferenciasContext.Provider value={valor}>
      {children}
    </PreferenciasContext.Provider>
  )
}

export function usePreferencias() {
  const contexto = useContext(PreferenciasContext)
  if (!contexto) {
    throw new Error('usePreferencias debe usarse dentro de <PreferenciasProvider>')
  }
  return contexto
}
