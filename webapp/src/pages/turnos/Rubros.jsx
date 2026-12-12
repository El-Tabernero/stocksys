import { useState } from 'react'

import { crearRubroTurno, editarRubroTurno } from '../../api/turnos.js'
import { useAuth } from '../../auth/AuthContext.jsx'
import Badge from '../../components/Badge.jsx'
import Encabezado from '../../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../../components/Estados.jsx'
import { useApi } from '../../hooks/useApi.js'

export default function Rubros() {
  const { token } = useAuth()
  const { datos, cargando, error, recargar } = useApi(
    '/api/mobile/turnos/rubros/',
  )
  const [formulario, setFormulario] = useState(null)
  const [enviando, setEnviando] = useState(false)
  const [errorForm, setErrorForm] = useState(null)

  const rubros = datos?.results || []

  function abrirNuevo() {
    setErrorForm(null)
    setFormulario({ id: null, nombre: '', descripcion: '', activo: true })
  }

  function abrirEditar(rubro) {
    setErrorForm(null)
    setFormulario({
      id: rubro.id,
      nombre: rubro.nombre,
      descripcion: rubro.descripcion || '',
      activo: rubro.activo,
    })
  }

  async function guardar(evento) {
    evento.preventDefault()
    setErrorForm(null)
    if (!formulario.nombre.trim()) {
      setErrorForm('Ingresá un nombre.')
      return
    }

    const payload = {
      nombre: formulario.nombre.trim(),
      descripcion: formulario.descripcion.trim(),
      activo: formulario.activo,
    }

    setEnviando(true)
    try {
      if (formulario.id) {
        await editarRubroTurno(token, formulario.id, payload)
      } else {
        await crearRubroTurno(token, payload)
      }
      setFormulario(null)
      recargar()
    } catch (err) {
      setErrorForm(err.message || 'No pudimos guardar el rubro.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="pagina">
      <Encabezado titulo="Rubros" subtitulo="Configuración de turnos" volver />

      {formulario ? (
        <form className="tarjeta formulario" onSubmit={guardar}>
          <h2 className="seccion__titulo">
            {formulario.id ? 'Editar rubro' : 'Nuevo rubro'}
          </h2>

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
            + Nuevo rubro
          </button>

          <div className="seccion">
            {cargando ? <EsqueletoLista filas={4} /> : null}
            {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

            {!cargando && !error && rubros.length === 0 ? (
              <Vacio
                titulo="Todavía no hay rubros"
                detalle="Creá el primero para agrupar tus servicios."
              />
            ) : null}

            {rubros.length > 0 ? (
              <ul className="lista">
                {rubros.map((rubro) => (
                  <li key={rubro.id}>
                    <button
                      type="button"
                      className="item item--enlace item--boton"
                      onClick={() => abrirEditar(rubro)}
                    >
                      <div className="item__cuerpo">
                        <p className="item__titulo">{rubro.nombre}</p>
                        <p className="texto-suave texto-chico">
                          {rubro.servicios_count}{' '}
                          {rubro.servicios_count === 1
                            ? 'servicio'
                            : 'servicios'}
                          {rubro.descripcion ? ` · ${rubro.descripcion}` : ''}
                        </p>
                      </div>
                      <Badge tono={rubro.activo ? 'verde' : 'neutro'}>
                        {rubro.activo ? 'Activo' : 'Inactivo'}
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
