import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import Encabezado from '../components/Encabezado.jsx'
import {
  EsqueletoLista,
  EstadoError,
  Vacio,
} from '../components/Estados.jsx'
import { IconoBuscar } from '../components/Iconos.jsx'
import Interruptor from '../components/Interruptor.jsx'
import TurnoItem from '../components/TurnoItem.jsx'
import { useApi } from '../hooks/useApi.js'
import { usePreferencias } from '../preferencias/PreferenciasContext.jsx'
import {
  ESTADO_TURNO,
  fechaDia,
  fechaISOlocal,
} from '../utils/format.js'

const ESTADOS = [
  { valor: '', etiqueta: 'Todos' },
  ...Object.entries(ESTADO_TURNO).map(([valor, config]) => ({
    valor,
    etiqueta: config.texto,
  })),
]

export default function Turnos() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { esAdmin } = useAuth()
  const { preferencias, setPreferencia } = usePreferencias()
  const hoy = fechaISOlocal()

  const vista = searchParams.get('fecha') || 'hoy'
  const estado = searchParams.get('estado') || ''
  const qParam = searchParams.get('q') || ''
  const [texto, setTexto] = useState(qParam)

  const setParam = useCallback(
    (clave, valor) => {
      setSearchParams(
        (previos) => {
          const nuevos = new URLSearchParams(previos)
          if (!valor) nuevos.delete(clave)
          else nuevos.set(clave, String(valor))
          return nuevos
        },
        { replace: true },
      )
    },
    [setSearchParams],
  )

  useEffect(() => {
    setTexto(qParam)
  }, [qParam])

  useEffect(() => {
    if (texto === qParam) return undefined
    const temporizador = setTimeout(() => setParam('q', texto), 350)
    return () => clearTimeout(temporizador)
  }, [texto, qParam, setParam])

  const fechaConsulta =
    vista === 'todos' ? '' : vista === 'hoy' ? hoy : vista

  const params = new URLSearchParams()
  if (fechaConsulta) params.set('fecha', fechaConsulta)
  if (estado) params.set('estado', estado)
  if (qParam) params.set('q', qParam)

  const { datos, cargando, error, recargar } = useApi(
    `/api/mobile/turnos/?${params.toString()}`,
  )

  const grupos = useMemo(() => {
    const mapa = new Map()
    for (const turno of datos?.results || []) {
      const clave = fechaISOlocal(new Date(turno.fecha_hora_inicio))
      if (!mapa.has(clave)) mapa.set(clave, [])
      mapa.get(clave).push(turno)
    }
    return [...mapa.entries()]
  }, [datos])

  const total = datos?.count ?? 0

  return (
    <div className="pagina">
      <Encabezado
        titulo="Turnos"
        subtitulo={cargando ? 'Cargando…' : `${total} turno${total === 1 ? '' : 's'}`}
      />

      <section className="tarjeta avisos-turnos" aria-labelledby="titulo-avisos-agenda">
        <div className="avisos-turnos__texto">
          <p className="item__titulo" id="titulo-avisos-agenda">
            Avisos de turnos
          </p>
          <p className="texto-suave texto-chico">
            {preferencias.alarmaTurnos
              ? `Aviso general ${preferencias.minutosAlarma} min antes`
              : 'Avisos desactivados'}
          </p>
          <Link className="avisos-turnos__config" to="/perfil">
            Configurar minutos
          </Link>
        </div>
        <Interruptor
          activo={preferencias.alarmaTurnos}
          onChange={(valor) => setPreferencia('alarmaTurnos', valor)}
          etiqueta="Avisarme de los turnos"
        />
      </section>

      <div className="acciones-turnos">
        <Link className="boton boton--primario boton--bloque" to="/turnos/nuevo">
          + Nuevo turno
        </Link>
        {esAdmin ? (
          <Link className="chip" to="/turnos/config">
            Configurar
          </Link>
        ) : null}
      </div>

      <section className="filtros" aria-label="Filtros de turnos">
        <div className="fila-filtros">
          <div className="chips">
            <button
              type="button"
              className={`chip ${vista === 'hoy' ? 'chip--activo' : ''}`}
              aria-pressed={vista === 'hoy'}
              onClick={() => setParam('fecha', '')}
            >
              Hoy
            </button>
            <button
              type="button"
              className={`chip ${vista === 'todos' ? 'chip--activo' : ''}`}
              aria-pressed={vista === 'todos'}
              onClick={() => setParam('fecha', 'todos')}
            >
              Todos
            </button>
          </div>

          <label className="campo campo--compacto">
            <span className="campo__label">Fecha</span>
            <input
              type="date"
              className="input"
              value={vista !== 'hoy' && vista !== 'todos' ? vista : ''}
              onChange={(evento) => {
                setParam('fecha', evento.target.value || '')
              }}
            />
          </label>
        </div>

        <div className="barra-busqueda">
          <IconoBuscar />
          <input
            className="input"
            type="search"
            placeholder="Buscar cliente, servicio o profesional"
            value={texto}
            onChange={(evento) => setTexto(evento.target.value)}
            aria-label="Buscar turnos"
          />
        </div>

        <div className="tabs" role="tablist" aria-label="Estado del turno">
          {ESTADOS.map((opcion) => (
            <button
              key={opcion.valor || 'todos'}
              type="button"
              role="tab"
              aria-selected={estado === opcion.valor}
              className={`tab ${estado === opcion.valor ? 'tab--activo' : ''}`}
              onClick={() => setParam('estado', opcion.valor)}
            >
              {opcion.etiqueta}
            </button>
          ))}
        </div>
      </section>

      <div className="seccion">
        {cargando ? <EsqueletoLista filas={5} /> : null}

        {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

        {!cargando && !error && total === 0 ? (
          <Vacio
            titulo="No hay turnos"
            detalle={
              qParam || estado
                ? 'Probá con otro estado o quitá la búsqueda.'
                : 'Cuando se reserven turnos van a aparecer acá.'
            }
          />
        ) : null}

        {grupos.map(([dia, turnos]) => (
          <section key={dia} aria-labelledby={`dia-${dia}`}>
            <h2
              className="turno-grupo__fecha"
              id={`dia-${dia}`}
            >
              {fechaDia(dia)}
            </h2>
            <ul className="lista">
              {turnos.map((turno) => (
                <li key={turno.id}>
                  <TurnoItem turno={turno} />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  )
}
