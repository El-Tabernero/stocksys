const BASE = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(
  /\/+$/,
  '',
)

export class ApiError extends Error {
  constructor(mensaje, estado, datos) {
    super(mensaje)
    this.name = 'ApiError'
    this.estado = estado
    this.datos = datos
  }
}

function mensajeDesde(datos, estado) {
  if (!datos) return `No pudimos completar la operación (${estado}).`
  if (typeof datos === 'string') return datos
  if (typeof datos.detail === 'string') return datos.detail

  for (const valor of Object.values(datos)) {
    if (Array.isArray(valor) && typeof valor[0] === 'string') return valor[0]
    if (typeof valor === 'string') return valor
  }
  return `No pudimos completar la operación (${estado}).`
}

export function urlApi(ruta) {
  return `${BASE}${ruta}`
}

export async function apiFetch(
  ruta,
  { method = 'GET', body, token, signal, headers } = {},
) {
  const opciones = {
    method,
    signal,
    headers: { Accept: 'application/json', ...headers },
  }

  if (body !== undefined) {
    opciones.headers['Content-Type'] = 'application/json'
    opciones.body = JSON.stringify(body)
  }
  if (token) {
    opciones.headers.Authorization = `Token ${token}`
  }

  let respuesta
  try {
    respuesta = await fetch(urlApi(ruta), opciones)
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError(
      'Sin conexión. Revisá tu red e intentá de nuevo.',
      0,
      null,
    )
  }

  const texto = await respuesta.text()
  let datos = null
  if (texto) {
    try {
      datos = JSON.parse(texto)
    } catch {
      datos = texto
    }
  }

  if (respuesta.status === 401) {
    if (token) {
      // Sesión vencida o token inválido: el AuthProvider limpia la sesión.
      window.dispatchEvent(new Event('stocksys:401'))
      throw new ApiError('Tu sesión venció. Volvé a ingresar.', 401, datos)
    }
    throw new ApiError(mensajeDesde(datos, 401), 401, datos)
  }

  if (!respuesta.ok) {
    throw new ApiError(mensajeDesde(datos, respuesta.status), respuesta.status, datos)
  }

  return datos
}

/**
 * Descarga una respuesta binaria (por ejemplo el JPEG de una publicación).
 * No usa `apiFetch` porque ese parsea JSON y acá el cuerpo es una imagen.
 */
export async function apiBlob(ruta, { token } = {}) {
  const opciones = { headers: {} }
  if (token) opciones.headers.Authorization = `Token ${token}`

  let respuesta
  try {
    respuesta = await fetch(urlApi(ruta), opciones)
  } catch (error) {
    throw new ApiError(
      'Sin conexión. Revisá tu red e intentá de nuevo.',
      0,
      null,
    )
  }

  if (respuesta.status === 401) {
    window.dispatchEvent(new Event('stocksys:401'))
    throw new ApiError('Tu sesión venció. Volvé a ingresar.', 401, null)
  }
  if (!respuesta.ok) {
    throw new ApiError(
      `No pudimos generar la imagen (${respuesta.status}).`,
      respuesta.status,
      null,
    )
  }
  return respuesta.blob()
}

/** Borra las cachés de la API (al cerrar sesión o cambiar de usuario). */
export function limpiarCacheApi() {  if (typeof caches === 'undefined') return
  caches
    .keys()
    .then((claves) => {
      claves
        .filter((clave) => clave.startsWith('stocksys-api'))
        .forEach((clave) => caches.delete(clave))
    })
    .catch(() => {})
}
