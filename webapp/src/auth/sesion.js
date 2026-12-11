/**
 * Marca de "cierre de sesión explícito".
 *
 * React Router procesa la navegación en una transición; si el token se limpia
 * antes de que se confirme el cambio a /login, la guarda de la ruta privada
 * alcanza a guardar la pantalla actual como "destino" del próximo login. Con
 * esta marca, esa guarda manda al inicio y no a la pantalla del usuario anterior.
 */
const CLAVE = 'stocksys.saliendo'

export function marcarSalida() {
  try {
    sessionStorage.setItem(CLAVE, '1')
  } catch {
    // Si el navegador bloquea sessionStorage, el login sigue funcionando.
  }
}

export function haySalidaPendiente() {
  try {
    return sessionStorage.getItem(CLAVE) === '1'
  } catch {
    return false
  }
}

export function consumirSalida() {
  const pendiente = haySalidaPendiente()
  try {
    sessionStorage.removeItem(CLAVE)
  } catch {
    // Nada que limpiar.
  }
  return pendiente
}
