import { useState } from 'react'
import { Link } from 'react-router-dom'

import {
  crearProfesionalTurno,
  editarProfesionalTurno,
} from '../../api/turnos.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import Badge from '../../components/Badge.jsx'
import Encabezado from '../../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../../components/Estados.jsx'
import { useApi } from '../../hooks/useApi.js'

const FORMULARIO_VACIO = {
  id: null,
  nombre: '',
  apellido: '',
  dni: '',
  telefono: '',
  email: '',
  activo: true,
  servicios: [],
}

export default function Profesionales() {
  const { token } = useAuth()
  const { datos, cargando, error, recargar } = useApi(
    '/api/mobile/turnos/profesionales/?todos=1',
  )
  const { datos: serviciosData } = useApi(
    '/api/mobile/turnos/servicios/?todos=1',
  )
  const [formulario, setFormulario] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const [errorForm, setErrorForm] = useState(null)

  const profesionales = datos?.results || []
  const servicios = serviciosData?.results || []

  function abrirNuevo() {
    setErrorForm(null)
    setFormulario({ ...FORMULARIO_VACIO })
  }

  function abrirEditar(profesional) {
    setErrorForm(null)
    setFormulario({
      id: profesional.id,
      nombre: profesional.nombre,
      apellido: profesional.apellido,
      dni: profesional.dni || '',
      telefono: profesional.telefono || '',
      email: profesional.email || '',
      activo: profesional.activo,
      servicios: profesional.servicios || [],
    })
  }

  function alternarServicio(id) {
    setFormulario((actual) => ({
      ...actual,
      servicios: actual.servicios.includes(id)
        ? actual.servicios.filter((servicio) => servicio !== id)
        : [...actual.servicios, id],
    }))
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
      activo: formulario.activo,
      servicios: formulario.servicios,
    }

    setEnviando(true)
    try {
      if (formulario.id) {
        await editarProfesionalTurno(token, formulario.id, payload)
      } else {
        await crearProfesionalTurno(token, payload)
      }
      setFormulario(null)
      recargar()
    } catch (err) {
      setErrorForm(err.message || 'No pudimos guardar el profesional.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="pagina">
      <Encabezado
        titulo="Profesionales"
        subtitulo="Configuración de turnos"
        volver
      />

      {formulario ? (
        <form className="tarjeta formulario" onSubmit={guardar}>
          <h2 className="seccion__titulo">
            {formulario.id ? 'Editar profesional' : 'Nuevo profesional'}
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

          <fieldset className="campo">
            <legend className="campo__label">Servicios que realiza</legend>
            {servicios.length === 0 ? (
              <p className="texto-suave texto-chico">
                Todavía no hay servicios.{' '}
                <Link to="/turnos/servicios">Crear servicios</Link>
              </p>
            ) : (
              <div className="lista-checks">
                {servicios.map((servicio) => (
                  <label key={servicio.id} className="check">
                    <input
                      type="checkbox"
                      checked={formulario.servicios.includes(servicio.id)}
                      onChange={() => alternarServicio(servicio.id)}
                    />
                    <span>
                      {servicio.nombre}
                      {!servicio.activo ? ' (inactivo)' : ''}
                    </span>
                  </label>
                ))}
              </div>
            )}
          </fieldset>

          <label className="campo campo--check">
            <input
              type="checkbox"
              checked={formulario.activo}
              onChange={(evento) =>
                setFormulario({ ...formulario, activo: evento.target.checked })
              }
            />
            <span>Activo</span>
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
            + Nuevo profesional
          </button>

          <div className="seccion">
            {cargando ? <EsqueletoLista filas={4} /> : null}
            {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

            {!cargando && !error && profesionales.length === 0 ? (
              <Vacio
                titulo="Todavía no hay profesionales"
                detalle="Cargá quién atiende y qué servicios realiza."
              />
            ) : null}

            {profesionales.length > 0 ? (
              <ul className="lista">
                {profesionales.map((profesional) => {
                  const asignados = servicios
                    .filter((servicio) =>
                      profesional.servicios.includes(servicio.id),
                    )
                    .map((servicio) => servicio.nombre)
                  return (
                    <li key={profesional.id}>
                      <button
                        type="button"
                        className="item item--enlace item--boton"
                        onClick={() => abrirEditar(profesional)}
                      >
                        <div className="item__cuerpo">
                          <p className="item__titulo">
                            {profesional.apellido}, {profesional.nombre}
                          </p>
                          <p className="texto-suave texto-chico">
                            {asignados.length
                              ? asignados.join(' · ')
                              : 'Sin servicios asignados'}
                          </p>
                        </div>
                        <Badge tono={profesional.activo ? 'verde' : 'neutro'}>
                          {profesional.activo ? 'Activo' : 'Inactivo'}
                        </Badge>
                      </button>
                    </li>
                  )
                })}
              </ul>
            ) : null}
          </div>
        </>
      )}
    </div>
  )
}
