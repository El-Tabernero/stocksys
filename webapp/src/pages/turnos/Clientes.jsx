import { useMemo, useState } from 'react'

import { crearClienteTurno, editarClienteTurno } from '../../api/turnos.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import Encabezado from '../../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../../components/Estados.jsx'
import { IconoBuscar } from '../../components/Iconos.jsx'
import { useApi } from '../../hooks/useApi.js'

const FORMULARIO_VACIO = {
  id: null,
  nombre: '',
  apellido: '',
  dni: '',
  telefono: '',
  email: '',
  fecha_nacimiento: '',
  observaciones: '',
}

export default function ClientesTurnos() {
  const { token } = useAuth()
  const { datos, cargando, error, recargar } = useApi(
    '/api/mobile/turnos/clientes/',
  )
  const [formulario, setFormulario] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const [errorForm, setErrorForm] = useState(null)
  const [busqueda, setBusqueda] = useState('')

  const clientes = datos?.results || []
  const filtrados = useMemo(() => {
    const texto = busqueda.trim().toLowerCase()
    if (!texto) return clientes
    return clientes.filter((cliente) =>
      [
        cliente.nombre,
        cliente.apellido,
        cliente.dni,
        cliente.telefono,
        cliente.codigo,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(texto),
    )
  }, [clientes, busqueda])

  function abrirNuevo() {
    setErrorForm(null)
    setFormulario({ ...FORMULARIO_VACIO })
  }

  function abrirEditar(cliente) {
    setErrorForm(null)
    setFormulario({
      id: cliente.id,
      nombre: cliente.nombre,
      apellido: cliente.apellido,
      dni: cliente.dni || '',
      telefono: cliente.telefono || '',
      email: cliente.email || '',
      fecha_nacimiento: cliente.fecha_nacimiento || '',
      observaciones: cliente.observaciones || '',
    })
  }

  async function guardar(evento) {
    evento.preventDefault()
    setErrorForm(null)
    if (!formulario.nombre.trim() || !formulario.apellido.trim()) {
      setErrorForm('Completá nombre y apellido.')
      return
    }

    const payload = {
      nombre: formulario.nombre.trim(),
      apellido: formulario.apellido.trim(),
      dni: formulario.dni.trim(),
      telefono: formulario.telefono.trim(),
      email: formulario.email.trim(),
      fecha_nacimiento: formulario.fecha_nacimiento || null,
      observaciones: formulario.observaciones.trim(),
    }

    setEnviando(true)
    try {
      if (formulario.id) {
        await editarClienteTurno(token, formulario.id, payload)
      } else {
        await crearClienteTurno(token, payload)
      }
      setFormulario(null)
      recargar()
    } catch (err) {
      setErrorForm(err.message || 'No pudimos guardar el cliente.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="pagina">
      <Encabezado
        titulo="Clientes"
        subtitulo="Configuración de turnos"
        volver
      />

      {formulario ? (
        <form className="tarjeta formulario" onSubmit={guardar}>
          <h2 className="seccion__titulo">
            {formulario.id ? 'Editar cliente' : 'Nuevo cliente'}
          </h2>

          <div className="form-grilla">
            <label className="campo">
              <span className="campo__label">Nombre</span>
              <input
                className="input"
                value={formulario.nombre}
                onChange={(evento) =>
                  setFormulario({ ...formulario, nombre: evento.target.value })
                }
                required
              />
            </label>
            <label className="campo">
              <span className="campo__label">Apellido</span>
              <input
                className="input"
                value={formulario.apellido}
                onChange={(evento) =>
                  setFormulario({
                    ...formulario,
                    apellido: evento.target.value,
                  })
                }
                required
              />
            </label>
            <label className="campo">
              <span className="campo__label">DNI (opcional)</span>
              <input
                className="input"
                value={formulario.dni}
                onChange={(evento) =>
                  setFormulario({ ...formulario, dni: evento.target.value })
                }
                inputMode="numeric"
              />
            </label>
            <label className="campo">
              <span className="campo__label">Teléfono (opcional)</span>
              <input
                className="input"
                value={formulario.telefono}
                onChange={(evento) =>
                  setFormulario({
                    ...formulario,
                    telefono: evento.target.value,
                  })
                }
                inputMode="tel"
              />
            </label>
          </div>

          <label className="campo">
            <span className="campo__label">Email (opcional)</span>
            <input
              className="input"
              type="email"
              value={formulario.email}
              onChange={(evento) =>
                setFormulario({ ...formulario, email: evento.target.value })
              }
            />
          </label>

          <label className="campo">
            <span className="campo__label">Fecha de nacimiento (opcional)</span>
            <input
              className="input"
              type="date"
              value={formulario.fecha_nacimiento || ''}
              onChange={(evento) =>
                setFormulario({
                  ...formulario,
                  fecha_nacimiento: evento.target.value,
                })
              }
            />
          </label>

          <label className="campo">
            <span className="campo__label">Observaciones (opcional)</span>
            <textarea
              className="input"
              rows="2"
              value={formulario.observaciones}
              onChange={(evento) =>
                setFormulario({
                  ...formulario,
                  observaciones: evento.target.value,
                })
              }
            />
          </label>

          {errorForm ? (
            <p className="aviso aviso--error" role="alert">
              {errorForm}
            </p>
          ) : null}

          <div className="form-acciones">
            <button
              type="button"
              className="boton boton--fantasma"
              onClick={() => setFormulario(null)}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="boton boton--primario"
              disabled={enviando}
            >
              {enviando ? 'Guardando…' : 'Guardar'}
            </button>
          </div>
        </form>
      ) : (
        <>
          <button
            type="button"
            className="boton boton--primario boton--bloque"
            onClick={abrirNuevo}
          >
            + Nuevo cliente
          </button>

          <div className="barra-busqueda seccion">
            <IconoBuscar />
            <input
              className="input"
              type="search"
              placeholder="Buscar por nombre, DNI o teléfono"
              value={busqueda}
              onChange={(evento) => setBusqueda(evento.target.value)}
              aria-label="Buscar clientes"
            />
          </div>

          <div className="seccion">
            {cargando ? <EsqueletoLista filas={5} /> : null}
            {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

            {!cargando && !error && filtrados.length === 0 ? (
              <Vacio
                titulo={
                  busqueda ? 'No encontramos clientes' : 'Todavía no hay clientes'
                }
                detalle={
                  busqueda
                    ? 'Probá con otro nombre, DNI o teléfono.'
                    : 'Cargá el primero para reservar turnos.'
                }
              />
            ) : null}

            {filtrados.length > 0 ? (
              <ul className="lista">
                {filtrados.map((cliente) => (
                  <li key={cliente.id}>
                    <button
                      type="button"
                      className="item item--enlace item--boton"
                      onClick={() => abrirEditar(cliente)}
                    >
                      <div className="item__cuerpo">
                        <p className="item__titulo">
                          {cliente.codigo} · {cliente.apellido},{' '}
                          {cliente.nombre}
                        </p>
                        <p className="texto-suave texto-chico">
                          {[
                            cliente.dni ? `DNI ${cliente.dni}` : '',
                            cliente.telefono,
                          ]
                            .filter(Boolean)
                            .join(' · ') || 'Sin datos de contacto'}
                        </p>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        </>
      )}
    </div>
  )
}
