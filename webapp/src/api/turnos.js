import { apiFetch } from './client.js'

const BASE = '/api/mobile/turnos'

export function crearTurno(token, datos) {
  return apiFetch(`${BASE}/`, { method: 'POST', body: datos, token })
}

export function cambiarEstadoTurno(token, id, estado) {
  return apiFetch(`${BASE}/${id}/estado/`, {
    method: 'POST',
    body: { estado },
    token,
  })
}

export function registrarPago(token, id, datos) {
  return apiFetch(`${BASE}/${id}/pagos/`, {
    method: 'POST',
    body: datos,
    token,
  })
}

export function crearClienteTurno(token, datos) {
  return apiFetch(`${BASE}/clientes/`, { method: 'POST', body: datos, token })
}

export function editarClienteTurno(token, id, datos) {
  return apiFetch(`${BASE}/clientes/${id}/`, {
    method: 'PATCH',
    body: datos,
    token,
  })
}

export function crearProfesionalTurno(token, datos) {
  return apiFetch(`${BASE}/profesionales/`, {
    method: 'POST',
    body: datos,
    token,
  })
}

export function editarProfesionalTurno(token, id, datos) {
  return apiFetch(`${BASE}/profesionales/${id}/`, {
    method: 'PATCH',
    body: datos,
    token,
  })
}

export function crearServicioTurno(token, datos) {
  return apiFetch(`${BASE}/servicios/`, {
    method: 'POST',
    body: datos,
    token,
  })
}

export function editarServicioTurno(token, id, datos) {
  return apiFetch(`${BASE}/servicios/${id}/`, {
    method: 'PATCH',
    body: datos,
    token,
  })
}

export function crearRubroTurno(token, datos) {
  return apiFetch(`${BASE}/rubros/`, { method: 'POST', body: datos, token })
}

export function editarRubroTurno(token, id, datos) {
  return apiFetch(`${BASE}/rubros/${id}/`, {
    method: 'PATCH',
    body: datos,
    token,
  })
}
