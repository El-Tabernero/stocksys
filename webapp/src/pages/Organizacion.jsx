import { useState } from 'react'

import { useAuth } from '../auth/AuthContext.jsx'
import Badge from '../components/Badge.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { EsqueletoLista, EstadoError, Vacio } from '../components/Estados.jsx'
import { useApi } from '../hooks/useApi.js'

const TABS = [
  { clave: 'categorias', etiqueta: 'Categorías' },
  { clave: 'atributos', etiqueta: 'Atributos' },
]

export default function Organizacion() {
  const { esAdmin } = useAuth()
  const [tab, setTab] = useState('categorias')

  const categorias = useApi('/api/mobile/categorias/')
  const atributos = useApi('/api/mobile/atributos/')
  const actual = tab === 'categorias' ? categorias : atributos

  return (
    <div className="pagina">
      <Encabezado titulo="Organización" subtitulo="Categorías y atributos" />

      <div className="tabs tabs--iguales" role="tablist" aria-label="Organización">
        {TABS.map((opcion) => (
          <button
            key={opcion.clave}
            type="button"
            role="tab"
            aria-selected={tab === opcion.clave}
            className={`tab ${tab === opcion.clave ? 'tab--activo' : ''}`}
            onClick={() => setTab(opcion.clave)}
          >
            {opcion.etiqueta}
          </button>
        ))}
      </div>

      <section className="seccion" aria-live="polite">
        {actual.cargando ? <EsqueletoLista filas={4} /> : null}
        {actual.error ? (
          <EstadoError error={actual.error} onReintentar={actual.recargar} />
        ) : null}

        {!actual.cargando && !actual.error && actual.datos ? (
          actual.datos.length === 0 ? (
            <Vacio
              titulo={tab === 'categorias' ? 'Sin categorías' : 'Sin atributos'}
              detalle={
                tab === 'categorias'
                  ? 'Cuando cargues categorías van a aparecer acá.'
                  : 'Cuando cargues atributos y opciones van a aparecer acá.'
              }
            />
          ) : tab === 'categorias' ? (
            <ul className="lista">
              {actual.datos.map((categoria) => (
                <li key={categoria.id} className="item">
                  <div className="item__cuerpo">
                    <p className="item__titulo">{categoria.nombre}</p>
                    {categoria.descripcion ? (
                      <p className="texto-suave texto-chico">{categoria.descripcion}</p>
                    ) : null}
                  </div>
                  <Badge tono="neutro">
                    {categoria.cantidad_productos}{' '}
                    {categoria.cantidad_productos === 1 ? 'producto' : 'productos'}
                  </Badge>
                </li>
              ))}
            </ul>
          ) : (
            <ul className="lista">
              {actual.datos.map((atributo) => (
                <li key={atributo.id} className="item item--columna">
                  <div className="item__cabecera">
                    <p className="item__titulo">{atributo.nombre}</p>
                    <Badge tono="neutro">
                      {atributo.cantidad_opciones}{' '}
                      {atributo.cantidad_opciones === 1 ? 'opción' : 'opciones'}
                    </Badge>
                  </div>
                  <div className="chips">
                    {atributo.opciones.map((opcion) => (
                      <span key={opcion.id} className="etiqueta-estatica">
                        {opcion.valor}
                      </span>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          )
        ) : null}
      </section>

      <p className="aviso aviso--info seccion">
        {esAdmin
          ? 'La edición de categorías y atributos desde la app se habilita en la próxima etapa.'
          : 'Modo consulta: podés ver la organización del catálogo, pero no editarla.'}
      </p>
    </div>
  )
}
