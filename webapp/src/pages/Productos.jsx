import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'

import Encabezado from '../components/Encabezado.jsx'
import {
  EsqueletoLista,
  EstadoError,
  Vacio,
} from '../components/Estados.jsx'
import ProductoCard from '../components/ProductoCard.jsx'
import { IconoBuscar } from '../components/Iconos.jsx'
import { useApi } from '../hooks/useApi.js'

const ESTADOS = [
  { valor: '', etiqueta: 'Todos' },
  { valor: 'en', etiqueta: 'En stock' },
  { valor: 'bajo', etiqueta: 'Stock bajo' },
  { valor: 'sin', etiqueta: 'Sin stock' },
]

const ORDENES = [
  { valor: '', etiqueta: 'Más recientes' },
  { valor: 'nombre', etiqueta: 'Nombre (A-Z)' },
  { valor: 'precio', etiqueta: 'Mayor precio' },
  { valor: 'stock', etiqueta: 'Mayor stock' },
]

export default function Productos() {
  const [searchParams, setSearchParams] = useSearchParams()

  const qParam = searchParams.get('q') || ''
  const categoriaId = searchParams.get('categoria') || ''
  const estado = searchParams.get('estado') || ''
  const orden = searchParams.get('orden') || ''
  const opciones = searchParams.getAll('opcion')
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
  if (qParam) params.set('q', qParam)
  if (categoriaId) params.set('categoria', categoriaId)
  if (estado) params.set('estado', estado)
  if (orden) params.set('orden', orden)
  opciones.forEach((opcion) => params.append('opcion', opcion))
  params.set('page', String(pagina))

  const { datos, cargando, error, recargar } = useApi(
    `/api/mobile/productos/?${params.toString()}`,
  )
  const { datos: categorias } = useApi('/api/mobile/categorias/')
  const { datos: atributos } = useApi('/api/mobile/atributos/')

  const hayFiltros = Boolean(qParam || categoriaId || estado || orden || opciones.length)
  const filtrosAvanzados = (categoriaId ? 1 : 0) + opciones.length
  const totalPaginas = Math.max(1, Math.ceil((datos?.count || 0) / 20))

  function limpiar() {
    setSearchParams({}, { replace: true })
  }

  function alternarOpcion(id) {
    const valor = String(id)
    const actuales = searchParams.getAll('opcion')
    const nuevas = actuales.includes(valor)
      ? actuales.filter((opcion) => opcion !== valor)
      : [...actuales, valor]

    setSearchParams(
      (previos) => {
        const nuevos = new URLSearchParams(previos)
        nuevos.delete('opcion')
        nuevas.forEach((opcion) => nuevos.append('opcion', opcion))
        nuevos.delete('page')
        return nuevos
      },
      { replace: true },
    )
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
        titulo="Productos"
        subtitulo={datos ? `${datos.count} en tu empresa` : 'Catálogo'}
      />

      <div className="barra-busqueda">
        <IconoBuscar width="18" height="18" />
        <input
          className="input"
          type="search"
          value={texto}
          onChange={(evento) => setTexto(evento.target.value)}
          placeholder="Buscar por nombre o código"
          aria-label="Buscar productos"
        />
      </div>

      <div className="filtros seccion">
        <div className="chips" role="group" aria-label="Estado del stock">
          {ESTADOS.map((opcion) => (
            <button
              key={opcion.valor || 'todos'}
              type="button"
              className={`chip ${estado === opcion.valor ? 'chip--activo' : ''}`}
              aria-pressed={estado === opcion.valor}
              onClick={() => setParam('estado', opcion.valor)}
            >
              {opcion.etiqueta}
            </button>
          ))}
        </div>

        {categorias?.length || atributos?.length ? (
          <details className="filtros-mas">
            <summary className="filtros-mas__resumen">
              <span>Categorías y atributos</span>
              <span className="filtros-mas__meta">
                {filtrosAvanzados > 0
                  ? `${filtrosAvanzados} activo${filtrosAvanzados === 1 ? '' : 's'}`
                  : 'Ver'}
                <span className="filtros-mas__flecha" aria-hidden="true">▾</span>
              </span>
            </summary>

            <div className="filtros-mas__contenido">
              {categorias?.length ? (
                <div className="filtro-grupo">
                  <p className="filtro-grupo__titulo">Categoría</p>
                  <div className="chips" role="group" aria-label="Categoría">
                    <button
                      type="button"
                      className={`chip ${!categoriaId ? 'chip--activo' : ''}`}
                      aria-pressed={!categoriaId}
                      onClick={() => setParam('categoria', '')}
                    >
                      Todas
                    </button>
                    {categorias.map((categoria) => (
                      <button
                        key={categoria.id}
                        type="button"
                        className={`chip ${
                          String(categoria.id) === categoriaId ? 'chip--activo' : ''
                        }`}
                        aria-pressed={String(categoria.id) === categoriaId}
                        onClick={() => setParam('categoria', categoria.id)}
                      >
                        {categoria.nombre}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}

              {atributos?.map((atributo) => (
                <div key={atributo.id} className="filtro-grupo">
                  <p className="filtro-grupo__titulo">{atributo.nombre}</p>
                  <div className="chips" role="group" aria-label={atributo.nombre}>
                    {atributo.opciones.map((opcion) => {
                      const activa = opciones.includes(String(opcion.id))
                      return (
                        <button
                          key={opcion.id}
                          type="button"
                          className={`chip ${activa ? 'chip--activo' : ''}`}
                          aria-pressed={activa}
                          onClick={() => alternarOpcion(opcion.id)}
                        >
                          {opcion.valor}
                        </button>
                      )
                    })}
                  </div>
                </div>
              ))}
            </div>
          </details>
        ) : null}

        <div className="fila-filtros">
          <label className="campo campo--compacto">
            <span className="campo__label">Ordenar por</span>
            <select
              className="input"
              value={orden}
              onChange={(evento) => setParam('orden', evento.target.value)}
            >
              {ORDENES.map((opcion) => (
                <option key={opcion.valor || 'recientes'} value={opcion.valor}>
                  {opcion.etiqueta}
                </option>
              ))}
            </select>
          </label>

          {hayFiltros ? (
            <button type="button" className="boton boton--fantasma" onClick={limpiar}>
              Limpiar filtros
            </button>
          ) : null}
        </div>
      </div>

      <section className="seccion" aria-live="polite">
        {cargando ? <EsqueletoLista filas={5} /> : null}

        {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

        {!cargando && !error && datos ? (
          datos.results.length === 0 ? (
            <Vacio
              titulo="No encontramos productos"
              detalle="Probá con otra búsqueda o quitá los filtros."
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
              <div className="lista-productos">
                {datos.results.map((producto) => (
                  <ProductoCard key={producto.id} producto={producto} />
                ))}
              </div>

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
