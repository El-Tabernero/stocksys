export function dinero(valor) {
  const numero = Number(valor)
  if (!Number.isFinite(numero)) return '—'
  return numero.toLocaleString('es-AR', {
    style: 'currency',
    currency: 'ARS',
    maximumFractionDigits: 0,
  })
}

/** Convierte "20.000", "20000,50" o "20000.50" a número. */
export function parsePrecio(texto) {
  const limpio = String(texto ?? '').trim()
  if (!limpio) return null

  let normalizado = limpio
  if (limpio.includes(',')) {
    // Formato argentino: puntos de miles y coma decimal.
    normalizado = limpio.replace(/\./g, '').replace(',', '.')
  } else if (limpio.includes('.')) {
    const partes = limpio.split('.')
    const ultima = partes[partes.length - 1]
    // "15.000" y "1.250.000" son miles; "20000.50" es decimal.
    if (partes.length > 2 || ultima.length === 3) {
      normalizado = partes.join('')
    }
  }

  const numero = Number(normalizado)
  return Number.isFinite(numero) ? numero : null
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

export function horaCorta(iso) {
  if (!iso) return ''
  const fecha = new Date(iso)
  if (Number.isNaN(fecha.getTime())) return ''
  return fecha.toLocaleTimeString('es-AR', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

export function fechaDia(iso) {
  const fecha = parseFecha(iso)
  if (!fecha) return ''
  return fecha.toLocaleDateString('es-AR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  })
}

export function fechaHoraLarga(iso) {
  const fecha = parseFecha(iso)
  if (!fecha) return ''
  return fecha.toLocaleDateString('es-AR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

function parseFecha(iso) {
  if (!iso) return null
  // Las fechas sin hora (YYYY-MM-DD) se interpretan en horario local, no UTC.
  const texto = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00` : iso
  const fecha = new Date(texto)
  return Number.isNaN(fecha.getTime()) ? null : fecha
}

/** Fecha local en formato YYYY-MM-DD (sin pasar por UTC). */
export function fechaISOlocal(fecha = new Date()) {
  const anio = fecha.getFullYear()
  const mes = String(fecha.getMonth() + 1).padStart(2, '0')
  const dia = String(fecha.getDate()).padStart(2, '0')
  return `${anio}-${mes}-${dia}`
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

export const ESTADO_TURNO = {
  PENDIENTE: { texto: 'Pendiente', tono: 'ambar' },
  CONFIRMADO: { texto: 'Confirmado', tono: 'verde' },
  EN_CURSO: { texto: 'En curso', tono: 'verde' },
  COMPLETADO: { texto: 'Completado', tono: 'neutro' },
  CANCELADO: { texto: 'Cancelado', tono: 'rojo' },
  AUSENTE: { texto: 'Ausente', tono: 'rojo' },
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
