import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import Encabezado from '../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../components/Estados.jsx'
import { IconoBuscar } from '../components/Iconos.jsx'
import TabsHistorial from '../components/TabsHistorial.jsx'
import { useApi } from '../hooks/useApi.js'
import {
  cantidadConSigno,
  fechaCorta,
  TIPO_MOVIMIENTO,
} from '../utils/format.js'

const TIPOS = [
  { valor: '', etiqueta: 'Todos' },
  { valor: 'IN', etiqueta: 'Entradas' },
  { valor: 'OUT', etiqueta: 'Salidas' },
  { valor: 'ADJ', etiqueta: 'Ajustes' },
]

export default function Movimientos() {
  const [searchParams, setSearchParams] = useSearchParams()

  const tipo = searchParams.get('tipo') || ''
  const desde = searchParams.get('desde') || ''
  const hasta = searchParams.get('hasta') || ''
  const qParam = searchParams.get('q') || ''
  const pagina = Math.max(1, Number(searchParams.get('page') || 1) || 1)

  const [texto, setTexto] = useState(qParam)

  const setParam = useCallback(
    (clave, valor) => {
      setSearchParams(
        (previos) => {
          const nuevos = new URLSearchParams(previos)
          if (valor === '' || valor === null || valor === undefined) nuevos.delete(clave)
          else nuevos.set(clave, String(valor))
          nuevos.delete('page')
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

  const params = new URLSearchParams()
  if (tipo) params.set('tipo', tipo)
  if (desde) params.set('desde', desde)
  if (hasta) params.set('hasta', hasta)
  if (qParam) params.set('q', qParam)
  params.set('page', String(pagina))

  const { datos, cargando, error, recargar } = useApi(
    `/api/mobile/movimientos/?${params.toString()}`,
  )

  const totalPaginas = Math.max(1, Math.ceil((datos?.count || 0) / 20))
  const hayFiltros = Boolean(tipo || desde || hasta || qParam)

  function limpiar() {
    setSearchParams({}, { replace: true })
  }

  function irAPagina(numero) {
    setSearchParams(
      (previos) => {
        const nuevos = new URLSearchParams(previos)
        if (numero <= 1) nuevos.delete('page')
        else nuevos.set('page', String(numero))
        return nuevos
      },
      { replace: true },
    )
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  return (
    <div className="pagina">
      <Encabezado
        titulo="Movimientos"
        subtitulo={
          datos
            ? `${datos.count} ${datos.count === 1 ? 'registrado' : 'registrados'}`
            : 'Historial de stock'
        }
      />

      <TabsHistorial />

      <section className="tarjeta filtros" aria-label="Filtros de movimientos">
        <div className="chips" role="group" aria-label="Tipo de movimiento">
          {TIPOS.map((opcion) => (
            <button
              key={opcion.valor || 'todos'}
              type="button"
              className={`chip ${tipo === opcion.valor ? 'chip--activo' : ''}`}
              aria-pressed={tipo === opcion.valor}
              onClick={() => setParam('tipo', opcion.valor)}
            >
              {opcion.etiqueta}
            </button>
          ))}
        </div>

        <div className="barra-busqueda">
          <IconoBuscar width="18" height="18" />
          <input
            className="input"
            type="search"
            value={texto}
            onChange={(evento) => setTexto(evento.target.value)}
            placeholder="Producto o código"
            aria-label="Filtrar por producto"
          />
        </div>

        <div className="fila-filtros">
          <label className="campo campo--compacto">
            <span className="campo__label">Desde</span>
            <input
              className="input"
              type="date"
              value={desde}
              max={hasta || undefined}
              onChange={(evento) => setParam('desde', evento.target.value)}
            />
          </label>
          <label className="campo campo--compacto">
            <span className="campo__label">Hasta</span>
            <input
              className="input"
              type="date"
              value={hasta}
              min={desde || undefined}
              onChange={(evento) => setParam('hasta', evento.target.value)}
            />
          </label>
        </div>

        {hayFiltros ? (
          <button type="button" className="boton boton--fantasma" onClick={limpiar}>
            Limpiar filtros
          </button>
        ) : null}
      </section>

      <section className="seccion" aria-live="polite">
        {cargando ? <EsqueletoLista filas={6} /> : null}
        {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

        {!cargando && !error && datos ? (
          datos.results.length === 0 ? (
            <Vacio
              titulo="No hay movimientos"
              detalle="Probá con otro tipo, producto o rango de fechas."
              accion={
                hayFiltros ? (
                  <button type="button" className="boton boton--fantasma" onClick={limpiar}>
                    Limpiar filtros
                  </button>
                ) : null
              }
            />
          ) : (
            <>
              <ul className="lista">
                {datos.results.map((movimiento) => {
                  const detalleTipo = TIPO_MOVIMIENTO[movimiento.tipo] || {
                    texto: movimiento.tipo,
                    tono: 'neutro',
                  }
                  return (
                    <li key={movimiento.id} className="item">
                      <span className={`punto punto--${detalleTipo.tono}`} />
                      <div className="item__cuerpo">
                        <p className="item__titulo">{movimiento.producto_nombre}</p>
                        <p className="texto-suave texto-chico">
                          {detalleTipo.texto}
                          {movimiento.motivo ? ` · ${movimiento.motivo}` : ''}
                          {movimiento.usuario ? ` · ${movimiento.usuario}` : ''}
                        </p>
                      </div>
                      <div className="item__derecha">
                        <span className={`mov-cantidad mov-cantidad--${detalleTipo.tono}`}>
                          {cantidadConSigno(movimiento.tipo, movimiento.cantidad)}
                        </span>
                        <span className="texto-suave texto-chico">
                          {fechaCorta(movimiento.fecha)}
                        </span>
                      </div>
                    </li>
                  )
                })}
              </ul>

              {totalPaginas > 1 ? (
                <div className="paginacion">
                  <button
                    type="button"
                    className="boton boton--fantasma"
                    disabled={pagina <= 1}
                    onClick={() => irAPagina(pagina - 1)}
                  >
                    Anterior
                  </button>
                  <span className="texto-suave texto-chico">
                    Página {pagina} de {totalPaginas}
                  </span>
                  <button
                    type="button"
                    className="boton boton--fantasma"
                    disabled={pagina >= totalPaginas}
                    onClick={() => irAPagina(pagina + 1)}
                  >
                    Siguiente
                  </button>
                </div>
              ) : null}
            </>
          )
        ) : null}
      </section>
    </div>
  )
}
