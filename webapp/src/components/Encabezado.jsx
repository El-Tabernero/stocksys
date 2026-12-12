import { useLocation, useNavigate } from 'react-router-dom'

import { useCerrarSesion } from '../auth/useCerrarSesion.js'
import { IconoSalir, IconoVolver } from './Iconos.jsx'
import Logo from './Logo.jsx'

export default function Encabezado({
  titulo,
  subtitulo,
  volver = false,
  accion = null,
  salir = true,
}) {
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const cerrarSesion = useCerrarSesion()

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
        ) : (
          <Logo className="encabezado__logo" />
        )}

        <div className="encabezado__texto">
          <h1 className="encabezado__titulo">{titulo}</h1>
          {subtitulo ? <p className="encabezado__subtitulo">{subtitulo}</p> : null}
        </div>

        {accion}

        {salir ? (
          <button
            type="button"
            className="boton-volver boton-salir"
            onClick={cerrarSesion}
            aria-label="Cerrar sesión"
            title="Cerrar sesión"
          >
            <IconoSalir />
          </button>
        ) : null}
      </div>
    </header>
  )
}
