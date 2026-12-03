import { apiFetch } from './client.js'

function ruta(id) {
  return `/api/mobile/compras/${encodeURIComponent(id)}`
}

export function cambiarEstadoCompra(token, id, estado) {
  return apiFetch(`${ruta(id)}/estado/`, {
    method: 'POST',
    token,
    body: { estado },
  })
}

export function cancelarCompra(token, id, reponer) {
  return apiFetch(`${ruta(id)}/cancelar/`, {
    method: 'POST',
    token,
    body: { reponer },
  })
}

export function reponerStockCompra(token, id) {
  return apiFetch(`${ruta(id)}/reponer/`, {
    method: 'POST',
    token,
  })
}
