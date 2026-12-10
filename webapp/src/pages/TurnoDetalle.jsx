import { useParams } from 'react-router-dom'

import Badge from '../components/Badge.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { Esqueleto, EstadoError } from '../components/Estados.jsx'
import { useApi } from '../hooks/useApi.js'
import {
  ESTADO_TURNO,
  dinero,
  fechaCorta,
  fechaDia,
  horaCorta,
} from '../utils/format.js'

export default function TurnoDetalle() {
  const { id } = useParams()
  const { datos, cargando, error, recargar } = useApi(
    `/api/mobile/turnos/${id}/`,
  )

  if (cargando) {
    return (
      <div className="pagina">
        <Encabezado titulo="Turno" volver />
        <div aria-hidden="true">
          <Esqueleto alto={120} />
          <div style={{ height: 12 }} />
          <Esqueleto alto={180} />
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="pagina">
        <Encabezado titulo="Turno" volver />
        <EstadoError error={error} onReintentar={recargar} />
      </div>
    )
  }

  if (!datos) return null

  const estado = ESTADO_TURNO[datos.estado] || {
    texto: datos.estado,
    tono: 'neutro',
  }
  const cliente = datos.cliente || {}
  const profesional = datos.profesional || {}
  const servicio = datos.servicio || {}
  const saldo = Number(datos.saldo)

  return (
    <div className="pagina">
      <Encabezado
        titulo="Turno"
        subtitulo={fechaDia(datos.fecha_hora_inicio)}
        volver
      />

      <section className="tarjeta seccion turno-detalle">
        <div className="turno-detalle__cabecera">
          <div>
            <p className="turno-detalle__hora">
              {horaCorta(datos.fecha_hora_inicio)}
            </p>
            <p className="texto-suave texto-chico">
              hasta {horaCorta(datos.fecha_hora_fin)}
            </p>
          </div>
          <Badge tono={estado.tono}>{estado.texto}</Badge>
        </div>

        <div className="mini-grid">
          <div className="mini-dato mini-dato--ancho">
            <span className="mini-dato__etiqueta">Cliente</span>
            <span className="mini-dato__valor">
              {cliente.codigo ? `${cliente.codigo} · ` : ''}
              {cliente.apellido}, {cliente.nombre}
            </span>
          </div>
          {cliente.telefono ? (
            <div className="mini-dato">
              <span className="mini-dato__etiqueta">Teléfono</span>
              <span className="mini-dato__valor">{cliente.telefono}</span>
            </div>
          ) : null}
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Servicio</span>
            <span className="mini-dato__valor">{servicio.nombre || '—'}</span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Profesional</span>
            <span className="mini-dato__valor">
              {profesional.apellido
                ? `${profesional.apellido}, ${profesional.nombre}`
                : '—'}
            </span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Precio</span>
            <span className="mini-dato__valor dinero">
              {dinero(datos.precio_acordado)}
            </span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Pagado</span>
            <span className="mini-dato__valor dinero">
              {dinero(datos.total_pagado)}
            </span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Saldo</span>
            <span
              className={`mini-dato__valor dinero ${
                saldo > 0 ? 'turno-detalle__saldo' : ''
              }`}
            >
              {dinero(datos.saldo)}
            </span>
          </div>
        </div>

        {datos.observaciones ? (
          <p className="texto-suave texto-chico turno-detalle__nota">
            {datos.observaciones}
          </p>
        ) : null}
      </section>

      <section className="seccion" aria-labelledby="titulo-pagos">
        <h2 className="seccion__titulo" id="titulo-pagos">
          Pagos
        </h2>

        {datos.pagos.length === 0 ? (
          <p className="texto-suave texto-chico">
            Todavía no hay pagos registrados.
          </p>
        ) : (
          <ul className="lista">
            {datos.pagos.map((pago) => (
              <li key={pago.id} className="item">
                <div className="item__cuerpo">
                  <p className="item__titulo">
                    {pago.concepto_display} · {pago.metodo_display}
                  </p>
                  <p className="texto-suave texto-chico">
                    {fechaCorta(pago.fecha_pago)}
                    {pago.referencia ? ` · ${pago.referencia}` : ''}
                  </p>
                </div>
                <div className="item__derecha">
                  <span className="dinero turno-detalle__pago">
                    {dinero(pago.monto)}
                  </span>
                  <span className="texto-suave texto-chico">
                    {pago.estado_display}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <p className="texto-suave texto-chico">
        Los cambios de estado y los pagos se registran desde el panel web.
      </p>
    </div>
  )
}
