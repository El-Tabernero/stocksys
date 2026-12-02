import { useLocation, useNavigate } from 'react-router-dom'

import { IconoVolver } from './Iconos.jsx'

export default function Encabezado({ titulo, subtitulo, volver = false, accion = null }) {
  const navegar = useNavigate()
  const ubicacion = useLocation()

  function irAtras() {
    if (ubicacion.key === 'default') navegar('/productos', { replace: true })
    else navegar(-1)
  }

  return (
    <header className="encabezado">
      <div className="encabezado__fila">
        {volver ? (
          <button
            type="button"
            className="boton-volver"
            onClick={irAtras}
            aria-label="Volver"
          >
            <IconoVolver />
          </button>
        ) : null}

        <div className="encabezado__texto">
          <h1 className="encabezado__titulo">{titulo}</h1>
          {subtitulo ? <p className="encabezado__subtitulo">{subtitulo}</p> : null}
        </div>

        {accion}
      </div>
    </header>
  )
}
