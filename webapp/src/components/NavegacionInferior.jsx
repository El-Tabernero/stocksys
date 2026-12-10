import { NavLink } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import {
  IconoCaja,
  IconoCalendario,
  IconoEtiquetas,
  IconoInicio,
  IconoMovimientos,
  IconoUsuario,
} from './Iconos.jsx'

const INICIO = { a: '/', etiqueta: 'Inicio', Icono: IconoInicio, fin: true }
const PRODUCTOS = { a: '/productos', etiqueta: 'Productos', Icono: IconoCaja }
const MOVIMIENTOS = {
  a: '/movimientos',
  etiqueta: 'Movimientos',
  Icono: IconoMovimientos,
}
const ORGANIZACION = {
  a: '/organizacion',
  etiqueta: 'Organización',
  Icono: IconoEtiquetas,
}
const TURNOS = { a: '/turnos', etiqueta: 'Turnos', Icono: IconoCalendario }
const PERFIL = { a: '/perfil', etiqueta: 'Perfil', Icono: IconoUsuario }

export default function NavegacionInferior() {
  const { tieneModulo } = useAuth()
  const inventario = tieneModulo('inventario')
  const turnos = tieneModulo('turnos')

  let destinos = [PERFIL]
  if (inventario && turnos) {
    destinos = [INICIO, PRODUCTOS, TURNOS, MOVIMIENTOS, PERFIL]
  } else if (turnos) {
    destinos = [INICIO, TURNOS, PERFIL]
  } else if (inventario) {
    destinos = [INICIO, PRODUCTOS, MOVIMIENTOS, ORGANIZACION, PERFIL]
  } else {
    destinos = [INICIO, PERFIL]
  }

  return (
    <nav className="nav-inferior" aria-label="Navegación principal">
      <div
        className="nav-inferior__inner"
        style={{
          gridTemplateColumns: `repeat(${destinos.length}, minmax(0, 1fr))`,
        }}
      >
        {destinos.map(({ a, etiqueta, Icono, fin }) => (
          <NavLink
            key={a}
            to={a}
            end={fin}
            className={({ isActive }) =>
              `nav-item ${isActive ? 'nav-item--activo' : ''}`
            }
          >
            <Icono className="nav-item__icono" />
            <span>{etiqueta}</span>
          </NavLink>
        ))}
      </div>
    </nav>
  )
}
