import { useCallback, useEffect, useState } from 'react'

import {
  appEstaInstalada,
  hayPromptInstalacion,
  lanzarInstalacion,
  suscribirInstalacion,
} from './instalacion.js'

function detectarIOS() {
  if (typeof navigator === 'undefined') return false
  return (
    /iphone|ipad|ipod/i.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
  )
}

export function useInstalacion() {
  const [puedeInstalar, setPuedeInstalar] = useState(hayPromptInstalacion)
  const [instalada, setInstalada] = useState(appEstaInstalada)
  const [esIOS] = useState(detectarIOS)

  useEffect(() => {
    const alCambiar = () => {
      setPuedeInstalar(hayPromptInstalacion())
      setInstalada(appEstaInstalada())
    }

    const desuscribir = suscribirInstalacion(alCambiar)
    const media = window.matchMedia('(display-mode: standalone)')
    media.addEventListener?.('change', alCambiar)

    return () => {
      desuscribir()
      media.removeEventListener?.('change', alCambiar)
    }
  }, [])

  const instalar = useCallback(async () => {
    const resultado = await lanzarInstalacion()
    setPuedeInstalar(hayPromptInstalacion())
    if (resultado === 'accepted') setInstalada(true)
    return resultado
  }, [])

  return { puedeInstalar, instalada, esIOS, instalar }
}
