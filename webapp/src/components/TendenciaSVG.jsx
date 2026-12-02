export default function TendenciaSVG({ serie }) {
  if (!serie || !serie.labels || serie.labels.length === 0) {
    return <p className="texto-suave texto-chico">Sin movimientos en el período.</p>
  }

  return (
    <svg
      className="grafico"
      viewBox="0 0 600 170"
      role="img"
      aria-label={`Entradas y salidas: ${serie.total_entradas} entradas y ${serie.total_salidas} salidas`}
    >
      {serie.area_entradas ? (
        <polygon className="grafico-area" points={serie.area_entradas} />
      ) : null}

      <polyline className="grafico-linea grafico-linea--salida" points={serie.linea_salidas} />
      <polyline className="grafico-linea grafico-linea--entrada" points={serie.linea_entradas} />

      {(serie.eje_x || []).map((marca) => (
        <text key={marca.label} className="grafico-eje" x={marca.x} y="164">
          {marca.label}
        </text>
      ))}
    </svg>
  )
}
