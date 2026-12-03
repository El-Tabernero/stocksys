import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import Badge from '../components/Badge.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../components/Estados.jsx'
import { IconoBuscar } from '../components/Iconos.jsx'
import TabsHistorial from '../components/TabsHistorial.jsx'
import { useApi } from '../hooks/useApi.js'
import { dinero, ESTADO_COMPRA, fechaCorta } from '../utils/format.js'

const ESTADOS = [
  { valor: '', etiqueta: 'Todas' },
  { valor: 'PENDIENTE', etiqueta: 'Pendientes' },
  { valor: 'PAGADA', etiqueta: 'Pagadas' },
  { valor: 'ENVIADA', etiqueta: 'Enviadas' },
  { valor: 'CANCELADA', etiqueta: 'Canceladas' },
]

export default function Compras() {
  const [searchParams, setSearchParams] = useSearchParams()

  const estado = searchParams.get('estado') || ''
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
  if (estado) params.set('estado', estado)
  if (desde) params.set('desde', desde)
  if (hasta) params.set('hasta', hasta)
  if (qParam) params.set('q', qParam)
  params.set('page', String(pagina))

  const { datos, cargando, error, recargar } = useApi(
    `/api/mobile/compras/?${params.toString()}`,
  )

  const totalPaginas = Math.max(1, Math.ceil((datos?.count || 0) / 20))
  const hayFiltros = Boolean(estado || desde || hasta || qParam)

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
        titulo="Compras"
        subtitulo={
          datos
            ? `${datos.count} ${datos.count === 1 ? 'compra' : 'compras'} de la tienda`
            : 'Pedidos de la tienda'
        }
      />

      <TabsHistorial />

      <section className="tarjeta filtros" aria-label="Filtros de compras">
        <div className="chips" role="group" aria-label="Estado de la compra">
          {ESTADOS.map((opcion) => (
            <button
              key={opcion.valor || 'todas'}
              type="button"
              className={`chip ${estado === opcion.valor ? 'chip--activo' : ''}`}
              aria-pressed={estado === opcion.valor}
              onClick={() => setParam('estado', opcion.valor)}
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
            placeholder="Código, cliente o email"
            aria-label="Filtrar por código o cliente"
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
              titulo="No hay compras"
              detalle="Cuando alguien compre en la tienda, el pedido aparece acá."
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
                {datos.results.map((compra) => {
                  const estadoCompra = ESTADO_COMPRA[compra.estado] || {
                    texto: compra.estado,
                    tono: 'neutro',
                  }
                  return (
                    <li key={compra.id}>
                      <Link to={`/compras/${compra.id}`} className="item item--enlace">
                        <div className="item__cuerpo">
                          <p className="item__titulo">#{compra.codigo}</p>
                          <p className="texto-suave texto-chico">
                            {compra.cliente.nombre} · {fechaCorta(compra.created_at)}
                          </p>
                          <div className="chips item__chips">
                            <Badge tono={estadoCompra.tono}>{compra.estado_display}</Badge>
                            {compra.stock_pendiente ? (
                              <Badge tono="rojo">Stock sin reponer</Badge>
                            ) : null}
                          </div>
                        </div>
                        <div className="item__derecha">
                          <span className="dinero">{dinero(compra.total)}</span>
                          <span className="texto-suave texto-chico">
                            {compra.items_count}{' '}
                            {compra.items_count === 1 ? 'ítem' : 'ítems'}
                          </span>
                        </div>
                      </Link>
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
