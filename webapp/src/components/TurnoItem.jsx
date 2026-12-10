import { Link } from 'react-router-dom'

import { ESTADO_TURNO, dinero, horaCorta } from '../utils/format.js'
import Badge from './Badge.jsx'

export default function TurnoItem({ turno, enlace = true }) {
  const estado = ESTADO_TURNO[turno.estado] || {
    texto: turno.estado,
    tono: 'neutro',
  }
  const cliente = turno.cliente || {}
  const profesional = turno.profesional || {}
  const servicio = turno.servicio || {}

  const contenido = (
    <>
      <div className="turno__hora" aria-hidden="true">
        <span className="turno__hora-valor">
          {horaCorta(turno.fecha_hora_inicio)}
        </span>
        <span className="turno__hora-duracion">
          {servicio.duracion_minutos ? `${servicio.duracion_minutos} min` : '—'}
        </span>
      </div>

      <div className="item__cuerpo">
        <div className="item__cabecera">
          <p className="item__titulo">
            {cliente.apellido ? `${cliente.apellido}, ` : ''}
            {cliente.nombre || 'Cliente'}
          </p>
          <Badge tono={estado.tono}>{estado.texto}</Badge>
        </div>
        <p className="texto-suave texto-chico turno__meta">
          {servicio.nombre || 'Servicio'}
          {profesional.apellido ? ` · ${profesional.apellido}` : ''}
        </p>
        <p className="texto-suave texto-chico turno__meta">
          <span className="dinero">{dinero(turno.precio_acordado)}</span>
          {Number(turno.saldo) > 0 ? ' · saldo pendiente' : ''}
        </p>
      </div>
    </>
  )

  if (!enlace) {
    return <div className="item turno">{contenido}</div>
  }

  return (
    <Link className="item item--enlace turno" to={`/turnos/${turno.id}`}>
      {contenido}
    </Link>
  )
}
