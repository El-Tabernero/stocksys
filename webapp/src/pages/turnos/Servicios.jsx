import { useState } from 'react'
import { Link } from 'react-router-dom'

import { crearServicioTurno, editarServicioTurno } from '../../api/turnos.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import Badge from '../../components/Badge.jsx'
import Encabezado from '../../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../../components/Estados.jsx'
import { useApi } from '../../hooks/useApi.js'
import { dinero, parsePrecio } from '../../utils/format.js'

const FORMULARIO_VACIO = {
  id: null,
  rubro: '',
  nombre: '',
  descripcion: '',
  duracion_minutos: '30',
  precio: '',
  activo: true,
}

export default function Servicios() {
  const { token } = useAuth()
  const { datos, cargando, error, recargar } = useApi(
    '/api/mobile/turnos/servicios/?todos=1',
  )
  const { datos: rubrosData } = useApi('/api/mobile/turnos/rubros/')
  const [formulario, setFormulario] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const [errorForm, setErrorForm] = useState(null)

  const servicios = datos?.results || []
  const rubros = rubrosData?.results || []

  function abrirNuevo() {
    setErrorForm(null)
    setFormulario({
      ...FORMULARIO_VACIO,
      rubro: rubros[0]?.id || '',
    })
  }

  function abrirEditar(servicio) {
    setErrorForm(null)
    setFormulario({
      id: servicio.id,
      rubro: servicio.rubro,
      nombre: servicio.nombre,
      descripcion: servicio.descripcion || '',
      duracion_minutos: String(servicio.duracion_minutos),
      precio: String(servicio.precio),
      activo: servicio.activo,
    })
  }

  async function guardar(evento) {
    evento.preventDefault()
    setErrorForm(null)

    if (!formulario.rubro || !formulario.nombre.trim()) {
      setErrorForm('Elegí un rubro y escribí un nombre.')
      return
    }
    const duracion = Number(formulario.duracion_minutos)
    if (!Number.isInteger(duracion) || duracion <= 0) {
      setErrorForm('La duración debe ser mayor que cero.')
      return
    }
    const precio = parsePrecio(formulario.precio)
    if (precio === null || precio < 0) {
      setErrorForm('Ingresá un precio válido. Ejemplos: 15000 o 15.000,50.')
      return
    }

    const payload = {
      rubro: Number(formulario.rubro),
      nombre: formulario.nombre.trim(),
      descripcion: formulario.descripcion.trim(),
      duracion_minutos: duracion,
      precio,
      activo: formulario.activo,
    }

    setEnviando(true)
    try {
      if (formulario.id) {
        await editarServicioTurno(token, formulario.id, payload)
      } else {
        await crearServicioTurno(token, payload)
      }
      setFormulario(null)
      recargar()
    } catch (err) {
      setErrorForm(err.message || 'No pudimos guardar el servicio.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="pagina">
      <Encabezado
        titulo="Servicios"
        subtitulo="Configuración de turnos"
        volver
      />

      {formulario ? (
        <form className="tarjeta formulario" onSubmit={guardar}>
          <h2 className="seccion__titulo">
            {formulario.id ? 'Editar servicio' : 'Nuevo servicio'}
          </h2>

          {rubros.length === 0 ? (
            <p className="aviso aviso--info">
              Primero creá un rubro en{' '}
              <Link to="/turnos/rubros">Rubros</Link>.
            </p>
          ) : null}

          <label className="campo">
            <span className="campo__label">Rubro</span>
            <select
              className="input"
              value={formulario.rubro}
              onChange={(evento) =>
                setFormulario({ ...formulario, rubro: evento.target.value })
              }
              required
            >
              <option value="">Elegir rubro…</option>
              {rubros.map((rubro) => (
                <option key={rubro.id} value={rubro.id}>
                  {rubro.nombre}
                </option>
              ))}
            </select>
          </label>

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
            <span className="campo__label">Descripción (opcional)</span>
            <textarea
              className="input"
              rows="2"
              value={formulario.descripcion}
              onChange={(evento) =>
                setFormulario({
                  ...formulario,
                  descripcion: evento.target.value,
                })
              }
            />
          </label>

          <div className="form-grilla">
            <label className="campo">
              <span className="campo__label">Duración (minutos)</span>
              <input
                className="input"
                type="number"
                min="1"
                inputMode="numeric"
                value={formulario.duracion_minutos}
                onChange={(evento) =>
                  setFormulario({
                    ...formulario,
                    duracion_minutos: evento.target.value,
                  })
                }
                required
              />
            </label>
            <label className="campo">
              <span className="campo__label">Precio</span>
              <input
                className="input"
                inputMode="decimal"
                placeholder="15000 o 15.000,50"
                value={formulario.precio}
                onChange={(evento) =>
                  setFormulario({ ...formulario, precio: evento.target.value })
                }
                required
              />
            </label>
          </div>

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
              disabled={enviando || rubros.length === 0}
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
            + Nuevo servicio
          </button>

          {rubros.length === 0 ? (
            <p className="aviso aviso--info seccion">
              Antes de cargar servicios, creá un rubro en{' '}
              <Link to="/turnos/rubros">Rubros</Link>.
            </p>
          ) : null}

          <div className="seccion">
            {cargando ? <EsqueletoLista filas={5} /> : null}
            {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

            {!cargando && !error && servicios.length === 0 ? (
              <Vacio
                titulo="Todavía no hay servicios"
                detalle="Cargá el primero para poder reservar turnos."
              />
            ) : null}

            {servicios.length > 0 ? (
              <ul className="lista">
                {servicios.map((servicio) => (
                  <li key={servicio.id}>
                    <button
                      type="button"
                      className="item item--enlace item--boton"
                      onClick={() => abrirEditar(servicio)}
                    >
                      <div className="item__cuerpo">
                        <p className="item__titulo">{servicio.nombre}</p>
                        <p className="texto-suave texto-chico">
                          {servicio.rubro_nombre} ·{' '}
                          {servicio.duracion_minutos} min ·{' '}
                          <span className="dinero">
                            {dinero(servicio.precio)}
                          </span>
                        </p>
                      </div>
                      <Badge tono={servicio.activo ? 'verde' : 'neutro'}>
                        {servicio.activo ? 'Activo' : 'Inactivo'}
                      </Badge>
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
