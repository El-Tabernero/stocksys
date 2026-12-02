import { IconoReintentar } from './Iconos.jsx'

export function EstadoError({ error, onReintentar }) {
  return (
    <div className="estado-error" role="alert">
      <p className="estado-error__titulo">No pudimos cargar los datos</p>
      <p className="texto-suave texto-chico">
        {error?.message || 'Intentá de nuevo en unos segundos.'}
      </p>
      {onReintentar ? (
        <button type="button" className="boton boton--primario" onClick={onReintentar}>
          <IconoReintentar width="18" height="18" />
          Reintentar
        </button>
      ) : null}
    </div>
  )
}

export function Vacio({ titulo, detalle, accion }) {
  return (
    <div className="vacio">
      <p className="vacio__titulo">{titulo}</p>
      {detalle ? <p className="texto-suave texto-chico">{detalle}</p> : null}
      {accion}
    </div>
  )
}

export function Esqueleto({ alto = 18, ancho = '100%', className = '' }) {
  return (
    <div
      className={`esqueleto ${className}`}
      style={{ height: alto, width: ancho }}
      aria-hidden="true"
    />
  )
}

export function EsqueletoLista({ filas = 4 }) {
  return (
    <div className="lista" aria-hidden="true">
      {Array.from({ length: filas }).map((_, indice) => (
        <div key={indice} className="item">
          <Esqueleto alto={44} ancho={44} className="esqueleto--redondo" />
          <div className="item__cuerpo">
            <Esqueleto alto={14} ancho="70%" />
            <div style={{ height: 8 }} />
            <Esqueleto alto={11} ancho="45%" />
          </div>
        </div>
      ))}
    </div>
  )
}

export function EsqueletoInicio() {
  return (
    <div aria-hidden="true">
      <div className="grid-kpis">
        {Array.from({ length: 4 }).map((_, indice) => (
          <Esqueleto key={indice} alto={84} />
        ))}
      </div>
      <div style={{ height: 16 }} />
      <Esqueleto alto={190} />
      <div style={{ height: 16 }} />
      <EsqueletoLista filas={3} />
    </div>
  )
}
