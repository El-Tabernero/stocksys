import { NavLink } from 'react-router-dom'

import {
  IconoCaja,
  IconoEtiquetas,
  IconoInicio,
  IconoMovimientos,
  IconoUsuario,
} from './Iconos.jsx'

const DESTINOS = [
  { a: '/', etiqueta: 'Inicio', Icono: IconoInicio, fin: true },
  { a: '/productos', etiqueta: 'Productos', Icono: IconoCaja },
  { a: '/movimientos', etiqueta: 'Movimientos', Icono: IconoMovimientos },
  { a: '/organizacion', etiqueta: 'Organización', Icono: IconoEtiquetas },
  { a: '/perfil', etiqueta: 'Perfil', Icono: IconoUsuario },
]

export default function NavegacionInferior() {
  return (
    <nav className="nav-inferior" aria-label="Navegación principal">
      <div className="nav-inferior__inner">
        {DESTINOS.map(({ a, etiqueta, Icono, fin }) => (
          <NavLink
            key={a}
            to={a}
            end={fin}
            className={({ isActive }) =>
              `nav-item ${isActive ? 'nav-item--activo' : ''}`
            }
          >
            <Icono className="nav-item__icono" />
            <span className="nav-item__texto">{etiqueta}</span>
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
