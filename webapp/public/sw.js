/* StockSys WebApp â€” service worker sin dependencias.
 *
 * Estrategias:
 *  - NavegaciÃ³n (HTML): network-first, con App Shell cacheado como respaldo.
 *  - EstÃ¡ticos (assets, iconos): cache-first con revalidaciÃ³n en segundo plano.
 *  - API GET (/api/): network-first, respaldo en cachÃ© SOLO para respuestas ok.
 *    La cachÃ© de API se separa por token (hash del header Authorization) para
 *    que dos cuentas en el mismo celular no se mezclen. Al cerrar sesiÃ³n la
 *    pÃ¡gina borra las cachÃ©s que empiezan con "stocksys-api".
 */

const VERSION = 'stocksys-v2'
const CACHE_SHELL = `${VERSION}-shell`
const CACHE_API = `${VERSION}-api`

const APP_SHELL = [
  '/',
  '/index.html',
  '/manifest.webmanifest',
  '/icons/favicon-16.png',
  '/icons/favicon-32.png',
  '/icons/apple-touch-icon.png',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-maskable-512.png',
  '/logos/marca-clara.png',
  '/logos/marca-oscura.png',
  '/logos/stocksys-claro.jpg',
  '/logos/stocksys-oscuro.jpg',
]

self.addEventListener('install', (evento) => {
  evento.waitUntil(
    caches
      .open(CACHE_SHELL)
      .then((cache) => cache.addAll(APP_SHELL))
      .then(() => precachearAssets())
      .then(() => self.skipWaiting()),
  )
})

self.addEventListener('activate', (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((claves) =>
        Promise.all(
          claves
            .filter((clave) => !clave.startsWith(VERSION))
            .map((clave) => caches.delete(clave)),
        ),
      )
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (evento) => {
  const { request } = evento
  if (request.method !== 'GET') return

  const url = new URL(request.url)

  if (url.pathname.startsWith('/api/')) {
    evento.respondWith(apiNetworkFirst(request))
    return
  }

  if (url.origin !== self.location.origin) return

  if (request.mode === 'navigate') {
    evento.respondWith(navegacion(request))
    return
  }

  evento.respondWith(estaticoCacheFirst(request))
})

self.addEventListener('message', (evento) => {
  if (evento.data?.type === 'LIMPIAR_API') {
    evento.waitUntil(caches.delete(CACHE_API))
  }
})

/**
 * Cachea los assets con hash referenciados por index.html.
 * Sin esto, el primer arranque offline fallarÃ­a hasta que el SW controle
 * la pÃ¡gina y los assets se cacheen en una segunda visita.
 */
async function precachearAssets() {
  const cache = await caches.open(CACHE_SHELL)
  const respuesta = await fetch('/index.html', { cache: 'reload' })
  if (!respuesta.ok) return

  const html = await respuesta.clone().text()
  await cache.put('/index.html', respuesta)

  const rutas = new Set()
  const patron = /(?:src|href)="(\/assets\/[^"]+)"/g
  let coincidencia = patron.exec(html)
  while (coincidencia) {
    rutas.add(coincidencia[1])
    coincidencia = patron.exec(html)
  }

  await Promise.all(
    [...rutas].map(async (ruta) => {
      const asset = await fetch(ruta, { cache: 'reload' })
      if (asset.ok) await cache.put(ruta, asset)
    }),
  )
}

async function claveDeCache(request) {  const autorizacion = request.headers.get('Authorization')
  if (!autorizacion) return request

  const datos = new TextEncoder().encode(autorizacion)
  const resumen = await crypto.subtle.digest('SHA-256', datos)
  const hash = Array.from(new Uint8Array(resumen))
    .slice(0, 8)
    .map((byte) => byte.toString(16).padStart(2, '0'))
    .join('')

  const url = new URL(request.url)
  url.searchParams.set('__auth', hash)
  return new Request(url.toString(), { method: 'GET' })
}

async function apiNetworkFirst(request) {
  const cache = await caches.open(CACHE_API)
  const clave = await claveDeCache(request)

  try {
    const respuesta = await fetch(request)
    if (respuesta.ok) {
      cache.put(clave, respuesta.clone()).catch(() => {})
    }
    return respuesta
  } catch (error) {
    const guardada = await cache.match(clave, { ignoreVary: true })
    if (guardada) return guardada
    throw error
  }
}

async function navegacion(request) {
  const cache = await caches.open(CACHE_SHELL)
  try {
    const respuesta = await fetch(request)
    if (respuesta.ok) {
      cache.put('/index.html', respuesta.clone()).catch(() => {})
    }
    return respuesta
  } catch {
    return (
      (await cache.match(request, { ignoreVary: true })) ||
      (await cache.match('/index.html', { ignoreVary: true })) ||
      Response.error()
    )
  }
}

async function estaticoCacheFirst(request) {
  const cache = await caches.open(CACHE_SHELL)
  const guardada = await cache.match(request, { ignoreVary: true })

  if (guardada) {
    fetch(request)
      .then((respuesta) => {
        if (respuesta.ok) cache.put(request, respuesta.clone())
      })
      .catch(() => {})
    return guardada
  }

  const respuesta = await fetch(request)
  if (respuesta.ok) cache.put(request, respuesta.clone()).catch(() => {})
  return respuesta
}
