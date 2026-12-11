/**
 * Instalación de la PWA.
 *
 * El navegador dispara `beforeinstallprompt` cuando la app es instalable.
 * Guardamos ese evento a nivel de módulo para no perderlo si ocurre antes de
 * que React monte los componentes.
 */

let promptGuardado = null
const suscriptores = new Set()

function notificar() {
  suscriptores.forEach((fn) => fn())
}

if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (evento) => {
    evento.preventDefault()
    promptGuardado = evento
    notificar()
  })

  window.addEventListener('appinstalled', () => {
    promptGuardado = null
    notificar()
  })
}

export function suscribirInstalacion(fn) {
  suscriptores.add(fn)
  return () => suscriptores.delete(fn)
}

export function hayPromptInstalacion() {
  return Boolean(promptGuardado)
}

export async function lanzarInstalacion() {
  if (!promptGuardado) return 'no-disponible'

  const evento = promptGuardado
  promptGuardado = null
  await evento.prompt()
  const eleccion = await evento.userChoice
  notificar()
  return eleccion?.outcome || 'descartado'
}

export function appEstaInstalada() {
  if (typeof window === 'undefined') return false
  return (
    window.matchMedia('(display-mode: standalone)').matches ||
    window.navigator.standalone === true
  )
}
