import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'

import { apiBlob } from '../api/client.js'
import { useAuth } from '../auth/AuthContext.jsx'
import Badge from '../components/Badge.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { Esqueleto, EstadoError, Vacio } from '../components/Estados.jsx'
import { useApi } from '../hooks/useApi.js'
import {
  cantidadConSigno,
  dinero,
  ESTADO_PRODUCTO,
  fechaCorta,
  TIPO_MOVIMIENTO,
} from '../utils/format.js'

export default function ProductoDetalle() {
  const { id } = useParams()
  const { esAdmin, token } = useAuth()
  const { datos: producto, cargando, error, recargar } = useApi(
    `/api/mobile/productos/${id}/`,
  )
  const [indice, setIndice] = useState(0)
  const [archivos, setArchivos] = useState({})

  useEffect(() => {
    setIndice(0)
  }, [id])

  useEffect(() => {
    if (!esAdmin || !producto?.id) return undefined
    let activo = true

    const cargar = async (formato) => {
      try {
        const blob = await apiBlob(
          `/api/mobile/productos/${producto.id}/publicacion/?formato=${formato}`,
          { token },
        )
        if (!activo) return
        setArchivos((previos) => ({
          ...previos,
          [formato]: new File([blob], `publicacion-${formato}.jpg`, {
            type: 'image/jpeg',
          }),
        }))
      } catch {
        if (activo) {
          setArchivos((previos) => ({ ...previos, [formato]: null }))
        }
      }
    }

    cargar('story')
    cargar('feed')
    return () => {
      activo = false
    }
  }, [esAdmin, producto?.id, token])

  if (cargando) {
    return (
      <div className="pagina">
        <Encabezado titulo="Producto" volver />
        <Esqueleto alto={220} />
        <div style={{ height: 16 }} />
        <Esqueleto alto={140} />
      </div>
    )
  }

  if (error) {
    return (
      <div className="pagina">
        <Encabezado titulo="Producto" volver />
        <EstadoError error={error} onReintentar={recargar} />
      </div>
    )
  }

  if (!producto) return null

  const estado = ESTADO_PRODUCTO[producto.estado] || { texto: '—', tono: 'neutro' }
  const imagenes = producto.imagenes || []
  const principal = imagenes[indice]?.src || producto.imagen || null
  const atributos = Object.entries(producto.atributos || {})

  function descargarArchivo(archivo) {
    const url = URL.createObjectURL(archivo)
    const enlace = document.createElement('a')
    enlace.href = url
    enlace.download = archivo.name
    document.body.appendChild(enlace)
    enlace.click()
    enlace.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  async function compartirPublicacion(formato) {
    const archivo = archivos[formato]
    if (!archivo) return

    if (navigator.canShare && navigator.canShare({ files: [archivo] })) {
      try {
        await navigator.share({
          files: [archivo],
          title: producto.nombre,
          text: `${producto.nombre}\n${dinero(producto.precio_venta)}`,
        })
      } catch (error) {
        if (error.name !== 'AbortError') descargarArchivo(archivo)
      }
    } else {
      descargarArchivo(archivo)
    }
  }

  return (
    <div className="pagina">
      <Encabezado titulo="Producto" subtitulo={producto.categoria || ' '} volver />

      <div className="detalle__portada">
        {principal ? (
          <img className="detalle__foto" src={principal} alt={producto.nombre} />
        ) : (
          <div className="detalle__foto detalle__foto--vacia">
            <span>Sin imagen</span>
          </div>
        )}
      </div>

      {imagenes.length > 1 ? (
        <div className="detalle__galeria" aria-label="Galería del producto">
          {imagenes.map((imagen, posicion) => (
            <button
              key={imagen.id}
              type="button"
              className={`detalle__miniatura ${
                posicion === indice ? 'detalle__miniatura--activa' : ''
              }`}
              onClick={() => setIndice(posicion)}
              aria-label={`Ver imagen ${posicion + 1}`}
              aria-pressed={posicion === indice}
            >
              <img src={imagen.src} alt="" loading="lazy" />
            </button>
          ))}
        </div>
      ) : null}

      <section className="tarjeta seccion">
        <div className="detalle__cabecera">
          <h2 className="detalle__nombre">{producto.nombre}</h2>
          <Badge tono={estado.tono}>{estado.texto}</Badge>
        </div>

        {producto.codigo_barras ? (
          <p className="texto-suave texto-chico">Código: {producto.codigo_barras}</p>
        ) : null}

        <p className="detalle__precio dinero">{dinero(producto.precio_venta)}</p>

        <div className="mini-grid">
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Stock actual</span>
            <span className="mini-dato__valor">{producto.stock_actual}</span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Stock mínimo</span>
            <span className="mini-dato__valor">{producto.stock_minimo}</span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Costo</span>
            <span className="mini-dato__valor dinero">{dinero(producto.precio_costo)}</span>
          </div>
          <div className="mini-dato">
            <span className="mini-dato__etiqueta">Categoría</span>
            <span className="mini-dato__valor">{producto.categoria || 'Sin categoría'}</span>
          </div>
        </div>

        {producto.descripcion ? (
          <p className="detalle__descripcion">{producto.descripcion}</p>
        ) : null}
      </section>

      {esAdmin ? (
        <section className="seccion">
          <h2 className="seccion__titulo">Publicación para redes</h2>
          <div className="tarjeta publicacion-redes">
            <p className="texto-suave texto-chico">
              Se genera con la foto y los datos de este producto. Story es 9:16;
              feed, 1:1.
            </p>
            <div className="publicacion-redes__acciones">
              <button
                type="button"
                className="boton boton--primario"
                onClick={() => compartirPublicacion('story')}
                disabled={!archivos.story}
              >
                {archivos.story
                  ? 'Compartir story'
                  : archivos.story === null
                    ? 'Story no disponible'
                    : 'Preparando story…'}
              </button>
              <button
                type="button"
                className="boton boton--fantasma"
                onClick={() => compartirPublicacion('feed')}
                disabled={!archivos.feed}
              >
                {archivos.feed
                  ? 'Compartir feed'
                  : archivos.feed === null
                    ? 'Feed no disponible'
                    : 'Preparando feed…'}
              </button>
            </div>
          </div>
        </section>
      ) : null}

      {atributos.length > 0 ? (
        <section className="seccion">
          <h2 className="seccion__titulo">Atributos</h2>
          <div className="tarjeta atributos">
            {atributos.map(([nombre, valores]) => (
              <div key={nombre} className="atributo">
                <span className="atributo__nombre">{nombre}</span>
                <div className="chips">
                  {valores.map((valor) => (
                    <span key={valor} className="etiqueta-estatica">
                      {valor}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="seccion">
        <h2 className="seccion__titulo">Últimos movimientos</h2>

        {producto.movimientos.length === 0 ? (
          <Vacio titulo="Sin movimientos" detalle="Este producto todavía no tuvo entradas ni salidas." />
        ) : (
          <ul className="lista">
            {producto.movimientos.map((movimiento) => {
              const tipo = TIPO_MOVIMIENTO[movimiento.tipo] || {
                texto: movimiento.tipo,
                tono: 'neutro',
              }
              return (
                <li key={movimiento.id} className="item">
                  <span className={`punto punto--${tipo.tono}`} />
                  <div className="item__cuerpo">
                    <p className="item__titulo">{tipo.texto}</p>
                    <p className="texto-suave texto-chico">
                      {movimiento.motivo || 'Sin motivo'} · {fechaCorta(movimiento.fecha)}
                    </p>
                  </div>
                  <span className={`mov-cantidad mov-cantidad--${tipo.tono}`}>
                    {cantidadConSigno(movimiento.tipo, movimiento.cantidad)}
                  </span>
                </li>
              )
            })}
          </ul>
        )}
      </section>

      {esAdmin ? (
        <p className="aviso aviso--info seccion">
          La operación de stock desde la app (botones −1 / +1) se habilita en la próxima
          etapa.
        </p>
      ) : null}
    </div>
  )
}
