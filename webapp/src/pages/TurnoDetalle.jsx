import { useState } from 'react'
import { useParams } from 'react-router-dom'

import { cambiarEstadoTurno, registrarPago } from '../api/turnos.js'
import { useAuth } from '../auth/AuthContext.jsx'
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
  parsePrecio,
} from '../utils/format.js'

const METODOS = [
  { valor: 'EFECTIVO', etiqueta: 'Efectivo' },
  { valor: 'TRANSFERENCIA', etiqueta: 'Transferencia' },
  { valor: 'TARJETA', etiqueta: 'Tarjeta' },
  { valor: 'OTRO', etiqueta: 'Otro' },
]

const CONCEPTOS = [
  { valor: 'SENIA', etiqueta: 'Seña' },
  { valor: 'SALDO', etiqueta: 'Saldo' },
  { valor: 'PAGO_TOTAL', etiqueta: 'Pago total' },
  { valor: 'REEMBOLSO', etiqueta: 'Reembolso' },
]

export default function TurnoDetalle() {
  const { id } = useParams()
  const { token } = useAuth()
  const { datos, cargando, error, recargar } = useApi(
    `/api/mobile/turnos/${id}/`,
  )

  const [mensaje, setMensaje] = useState(null)
  const [procesando, setProcesando] = useState(false)
  const [mostrarPago, setMostrarPago] = useState(false)
  const [monto, setMonto] = useState('')
  const [metodo, setMetodo] = useState('EFECTIVO')
  const [concepto, setConcepto] = useState('SALDO')
  const [referencia, setReferencia] = useState('')
  const [errorPago, setErrorPago] = useState(null)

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
  const acciones = datos.acciones || []

  async function cambiarEstado(nuevo) {
    setProcesando(true)
    setMensaje(null)
    try {
      await cambiarEstadoTurno(token, datos.id, nuevo)
      setMensaje({ tono: 'exito', texto: 'Estado actualizado.' })
      recargar()
    } catch (err) {
      setMensaje({
        tono: 'error',
        texto: err.message || 'No pudimos cambiar el estado.',
      })
    } finally {
      setProcesando(false)
    }
  }

  function abrirPago() {
    setErrorPago(null)
    setMostrarPago(true)
    setMonto(saldo > 0 ? String(saldo) : '')
    setConcepto(saldo > 0 ? 'SALDO' : 'PAGO_TOTAL')
  }

  async function enviarPago(evento) {
    evento.preventDefault()
    setErrorPago(null)

    const valor = parsePrecio(monto)
    if (valor === null || valor <= 0) {
      setErrorPago('Ingresá un monto mayor que cero.')
      return
    }

    setProcesando(true)
    try {
      await registrarPago(token, datos.id, {
        monto: valor,
        metodo,
        concepto,
        referencia: referencia.trim(),
      })
      setMostrarPago(false)
      setMensaje({ tono: 'exito', texto: 'Pago registrado.' })
      recargar()
    } catch (err) {
      setErrorPago(err.message || 'No pudimos registrar el pago.')
    } finally {
      setProcesando(false)
    }
  }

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

      {mensaje ? (
        <p
          className={`aviso aviso--${mensaje.tono} seccion`}
          role={mensaje.tono === 'error' ? 'alert' : 'status'}
        >
          {mensaje.texto}
        </p>
      ) : null}

      {acciones.length > 0 ? (
        <section className="seccion" aria-labelledby="titulo-acciones">
          <h2 className="seccion__titulo" id="titulo-acciones">
            Cambiar estado
          </h2>
          <div className="acciones-turno">
            {acciones.map((accion) => (
              <button
                key={accion.valor}
                type="button"
                className="boton boton--fantasma"
                onClick={() => cambiarEstado(accion.valor)}
                disabled={procesando}
              >
                {accion.etiqueta}
              </button>
            ))}
          </div>
        </section>
      ) : null}

      <section className="seccion" aria-labelledby="titulo-pagos">
        <div className="tarjeta__cabecera">
          <h2 className="seccion__titulo" id="titulo-pagos">
            Pagos
          </h2>
          <button type="button" className="chip chip--activo" onClick={abrirPago}>
            + Registrar pago
          </button>
        </div>

        {mostrarPago ? (
          <form className="tarjeta formulario pago-form" onSubmit={enviarPago}>
            <div className="form-grilla">
              <label className="campo">
                <span className="campo__label">Monto</span>
                <input
                  className="input"
                  inputMode="decimal"
                  value={monto}
                  onChange={(evento) => setMonto(evento.target.value)}
                  required
                />
              </label>
              <label className="campo">
                <span className="campo__label">Método</span>
                <select
                  className="input"
                  value={metodo}
                  onChange={(evento) => setMetodo(evento.target.value)}
                >
                  {METODOS.map((opcion) => (
                    <option key={opcion.valor} value={opcion.valor}>
                      {opcion.etiqueta}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="campo">
              <span className="campo__label">Concepto</span>
              <select
                className="input"
                value={concepto}
                onChange={(evento) => setConcepto(evento.target.value)}
              >
                {CONCEPTOS.map((opcion) => (
                  <option key={opcion.valor} value={opcion.valor}>
                    {opcion.etiqueta}
                  </option>
                ))}
              </select>
            </label>

            <label className="campo">
              <span className="campo__label">Referencia (opcional)</span>
              <input
                className="input"
                value={referencia}
                onChange={(evento) => setReferencia(evento.target.value)}
              />
            </label>

            {errorPago ? (
              <p className="aviso aviso--error" role="alert">
                {errorPago}
              </p>
            ) : null}

            <div className="form-acciones">
              <button
                type="button"
                className="boton boton--fantasma"
                onClick={() => setMostrarPago(false)}
              >
                Cancelar
              </button>
              <button
                type="submit"
                className="boton boton--primario"
                disabled={procesando}
              >
                {procesando ? 'Guardando…' : 'Registrar pago'}
              </button>
            </div>
          </form>
        ) : null}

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
    </div>
  )
}
