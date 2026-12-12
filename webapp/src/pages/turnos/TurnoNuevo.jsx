import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { crearTurno } from '../../api/turnos.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import Encabezado from '../../components/Encabezado.jsx'
import { EstadoError } from '../../components/Estados.jsx'
import { useApi } from '../../hooks/useApi.js'
import {
  dinero,
  fechaISOlocal,
  parsePrecio,
} from '../../utils/format.js'

function fechaManana() {
  const fecha = new Date()
  fecha.setDate(fecha.getDate() + 1)
  return fechaISOlocal(fecha)
}

export default function TurnoNuevo() {
  const { token, esAdmin } = useAuth()
  const navegar = useNavigate()

  const { datos: clientesData, error: errorClientes } = useApi(
    '/api/mobile/turnos/clientes/',
  )
  const { datos: serviciosData, error: errorServicios } = useApi(
    '/api/mobile/turnos/servicios/',
  )
  const { datos: profesionalesData, error: errorProfesionales } = useApi(
    '/api/mobile/turnos/profesionales/',
  )

  const clientes = clientesData?.results || []
  const servicios = serviciosData?.results || []
  const profesionales = profesionalesData?.results || []

  const [clienteNuevo, setClienteNuevo] = useState(false)
  const [busquedaCliente, setBusquedaCliente] = useState('')
  const [clienteId, setClienteId] = useState('')
  const [nombre, setNombre] = useState('')
  const [apellido, setApellido] = useState('')
  const [dni, setDni] = useState('')
  const [telefono, setTelefono] = useState('')

  const [servicioId, setServicioId] = useState('')
  const [profesionalId, setProfesionalId] = useState('')
  const [fecha, setFecha] = useState(fechaManana)
  const [hora, setHora] = useState('10:00')
  const [precio, setPrecio] = useState('')
  const [observaciones, setObservaciones] = useState('')
  const [error, setError] = useState(null)
  const [enviando, setEnviando] = useState(false)

  const clientesFiltrados = useMemo(() => {
    const texto = busquedaCliente.trim().toLowerCase()
    if (!texto) return clientes
    return clientes.filter((cliente) =>
      [
        cliente.nombre,
        cliente.apellido,
        cliente.dni,
        cliente.codigo,
        cliente.telefono,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(texto),
    )
  }, [clientes, busquedaCliente])

  const servicioElegido = servicios.find(
    (servicio) => servicio.id === Number(servicioId),
  )

  const profesionalesDisponibles = useMemo(() => {
    if (!servicioId) return profesionales
    return profesionales.filter((profesional) =>
      profesional.servicios.includes(Number(servicioId)),
    )
  }, [profesionales, servicioId])

  function cambiarServicio(valor) {
    setServicioId(valor)
    const disponibles = profesionales.filter((profesional) =>
      profesional.servicios.includes(Number(valor)),
    )
    if (!disponibles.some((p) => p.id === Number(profesionalId))) {
      setProfesionalId('')
    }
  }

  async function enviar(evento) {
    evento.preventDefault()
    setError(null)

    if (!servicioId || !profesionalId) {
      setError('Elegí un servicio y un profesional.')
      return
    }
    if (clienteNuevo && (!nombre.trim() || !apellido.trim())) {
      setError('Completá nombre y apellido del cliente nuevo.')
      return
    }
    if (!clienteNuevo && !clienteId) {
      setError('Elegí un cliente o cargá uno nuevo.')
      return
    }

    const inicio = new Date(`${fecha}T${hora}:00`)
    if (Number.isNaN(inicio.getTime())) {
      setError('Revisá la fecha y la hora del turno.')
      return
    }

    const precioNumero = parsePrecio(precio)
    if (precio.trim() && precioNumero === null) {
      setError('El precio no es válido. Ejemplos: 15000 o 15.000,50.')
      return
    }

    const datos = {
      profesional: Number(profesionalId),
      servicio: Number(servicioId),
      fecha_hora_inicio: inicio.toISOString(),
      precio_acordado: precioNumero,
      observaciones: observaciones.trim(),
    }
    if (clienteNuevo) {
      datos.cliente_nombre = nombre.trim()
      datos.cliente_apellido = apellido.trim()
      datos.cliente_dni = dni.trim()
      datos.cliente_telefono = telefono.trim()
    } else {
      datos.cliente = Number(clienteId)
    }

    setEnviando(true)
    try {
      const turno = await crearTurno(token, datos)
      navegar(`/turnos/${turno.id}`, { replace: true })
    } catch (err) {
      setError(err.message || 'No pudimos crear el turno.')
    } finally {
      setEnviando(false)
    }
  }

  const errorDatos = errorClientes || errorServicios || errorProfesionales

  return (
    <div className="pagina">
      <Encabezado titulo="Nuevo turno" volver />

      {errorDatos ? <EstadoError error={errorDatos} /> : null}

      {servicios.length === 0 ? (
        <p className="aviso aviso--info seccion">
          Todavía no hay servicios activos.{' '}
          {esAdmin ? (
            <Link to="/turnos/config">Configurá rubros y servicios</Link>
          ) : (
            'Pedile al administrador que cargue los servicios.'
          )}
        </p>
      ) : null}

      <form className="seccion" onSubmit={enviar}>
        <section className="tarjeta formulario">
          <h2 className="seccion__titulo">Cliente</h2>

          <div className="tabs tabs--iguales" role="tablist" aria-label="Tipo de cliente">
            <button
              type="button"
              role="tab"
              aria-selected={!clienteNuevo}
              className={`tab ${!clienteNuevo ? 'tab--activo' : ''}`}
              onClick={() => setClienteNuevo(false)}
            >
              Existente
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={clienteNuevo}
              className={`tab ${clienteNuevo ? 'tab--activo' : ''}`}
              onClick={() => setClienteNuevo(true)}
            >
              Nuevo
            </button>
          </div>

          {clienteNuevo ? (
            <div className="form-grilla">
              <label className="campo">
                <span className="campo__label">Nombre</span>
                <input
                  className="input"
                  value={nombre}
                  onChange={(evento) => setNombre(evento.target.value)}
                  required
                />
              </label>
              <label className="campo">
                <span className="campo__label">Apellido</span>
                <input
                  className="input"
                  value={apellido}
                  onChange={(evento) => setApellido(evento.target.value)}
                  required
                />
              </label>
              <label className="campo">
                <span className="campo__label">DNI (opcional)</span>
                <input
                  className="input"
                  value={dni}
                  onChange={(evento) => setDni(evento.target.value)}
                  inputMode="numeric"
                />
              </label>
              <label className="campo">
                <span className="campo__label">Teléfono (opcional)</span>
                <input
                  className="input"
                  value={telefono}
                  onChange={(evento) => setTelefono(evento.target.value)}
                  inputMode="tel"
                />
              </label>
            </div>
          ) : (
            <>
              <label className="campo">
                <span className="campo__label">Buscar cliente</span>
                <input
                  className="input"
                  type="search"
                  placeholder="Nombre, DNI o número"
                  value={busquedaCliente}
                  onChange={(evento) => setBusquedaCliente(evento.target.value)}
                />
              </label>
              <label className="campo">
                <span className="campo__label">Cliente</span>
                <select
                  className="input"
                  aria-label="Cliente"
                  value={clienteId}
                  onChange={(evento) => setClienteId(evento.target.value)}
                  required
                >
                  <option value="">Elegir cliente...</option>
                  {clientesFiltrados.map((cliente) => (
                    <option key={cliente.id} value={cliente.id}>
                      {cliente.codigo} · {cliente.apellido}, {cliente.nombre}
                      {cliente.telefono ? ` · ${cliente.telefono}` : ''}
                    </option>
                  ))}
                </select>
              </label>
              {clientesFiltrados.length === 0 ? (
                <p className="texto-suave texto-chico">
                  No encontramos clientes con esa b?squeda. Prob? con la pesta?a ?Nuevo?.
                </p>
              ) : null}
            </>
          )}
        </section>

        <section className="tarjeta formulario seccion">
          <h2 className="seccion__titulo">Servicio y profesional</h2>

          <label className="campo">
            <span className="campo__label">Servicio</span>
            <select
              className="input"
              aria-label="Servicio"
              value={servicioId}
              onChange={(evento) => cambiarServicio(evento.target.value)}
              required
            >
              <option value="">Elegir servicio...</option>
              {servicios.map((servicio) => (
                <option key={servicio.id} value={servicio.id}>
                  {servicio.nombre} · {servicio.duracion_minutos} min ·{' '}
                  {dinero(servicio.precio)}
                </option>
              ))}
            </select>
          </label>

          <label className="campo">
            <span className="campo__label">Profesional</span>
            <select
              className="input"
              aria-label="Profesional"
              value={profesionalId}
              onChange={(evento) => setProfesionalId(evento.target.value)}
              required
            >
              <option value="">Elegir profesional...</option>
              {profesionalesDisponibles.map((profesional) => (
                <option key={profesional.id} value={profesional.id}>
                  {profesional.apellido}, {profesional.nombre}
                </option>
              ))}
            </select>
          </label>

          {servicioId && profesionalesDisponibles.length === 0 ? (
            <p className="aviso aviso--info">
              Ese servicio no tiene profesionales asignados.{' '}
              {esAdmin ? (
                <Link to="/turnos/profesionales">Asignar profesional</Link>
              ) : (
                'Pedile al administrador que lo asigne.'
              )}
            </p>
          ) : null}
        </section>

        <section className="tarjeta formulario seccion">
          <h2 className="seccion__titulo">Fecha y precio</h2>

          <div className="form-grilla">
            <label className="campo">
              <span className="campo__label">Fecha</span>
              <input
                className="input"
                type="date"
                value={fecha}
                onChange={(evento) => setFecha(evento.target.value)}
                required
              />
            </label>
            <label className="campo">
              <span className="campo__label">Hora</span>
              <input
                className="input"
                type="time"
                value={hora}
                onChange={(evento) => setHora(evento.target.value)}
                required
              />
            </label>
          </div>

          <label className="campo">
            <span className="campo__label">Precio acordado (opcional)</span>
            <input
              className="input"
              inputMode="decimal"
              placeholder={
                servicioElegido
                  ? `Precio del servicio: ${dinero(servicioElegido.precio)}`
                  : 'Si lo dejás vacío, se usa el precio del servicio'
              }
              value={precio}
              onChange={(evento) => setPrecio(evento.target.value)}
            />
          </label>

          <label className="campo">
            <span className="campo__label">Observaciones (opcional)</span>
            <textarea
              className="input"
              rows="3"
              value={observaciones}
              onChange={(evento) => setObservaciones(evento.target.value)}
            />
          </label>
        </section>

        {error ? (
          <p className="aviso aviso--error seccion" role="alert">
            {error}
          </p>
        ) : null}

        <button
          type="submit"
          className="boton boton--primario boton--bloque seccion"
          disabled={enviando || servicios.length === 0}
        >
          {enviando ? 'Guardando...' : 'Crear turno'}
        </button>
      </form>
    </div>
  )
}

