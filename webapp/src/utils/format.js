export function dinero(valor) {
  const numero = Number(valor)
  if (!Number.isFinite(numero)) return '—'
  return numero.toLocaleString('es-AR', {
    style: 'currency',
    currency: 'ARS',
    maximumFractionDigits: 0,
  })
}

export function fechaCorta(iso) {
  if (!iso) return ''
  const fecha = new Date(iso)
  if (Number.isNaN(fecha.getTime())) return ''
  const dia = fecha.toLocaleDateString('es-AR', {
    day: '2-digit',
    month: '2-digit',
  })
  const hora = fecha.toLocaleTimeString('es-AR', {
    hour: '2-digit',
    minute: '2-digit',
  })
  return `${dia} ${hora}`
}

export function cantidadConSigno(tipo, cantidad) {
  if (tipo === 'IN') return `+${cantidad}`
  if (tipo === 'OUT') return `−${cantidad}`
  return `±${cantidad}`
}

export const TIPO_MOVIMIENTO = {
  IN: { texto: 'Entrada', tono: 'verde' },
  OUT: { texto: 'Salida', tono: 'rojo' },
  ADJ: { texto: 'Ajuste', tono: 'ambar' },
}

export const ESTADO_PRODUCTO = {
  en: { texto: 'En stock', tono: 'verde' },
  bajo: { texto: 'Stock bajo', tono: 'ambar' },
  sin: { texto: 'Sin stock', tono: 'rojo' },
}

export const ESTADO_COMPRA = {
  PENDIENTE: { texto: 'Pendiente', tono: 'ambar' },
  PAGADA: { texto: 'Pagada', tono: 'neutro' },
  ENVIADA: { texto: 'Enviada', tono: 'verde' },
  CANCELADA: { texto: 'Cancelada', tono: 'rojo' },
}

export function rolLegible(usuario) {
  if (usuario?.es_invitado) return 'Invitado'
  if (usuario?.rol === 'ADMIN') return 'Administrador'
  if (usuario?.rol === 'EMPLEADO') return 'Empleado'
  return '—'
}

export function iniciales(nombre) {
  return (nombre || '?')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase() || '')
    .join('')
}
