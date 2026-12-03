import { NavLink } from 'react-router-dom'

const DESTINOS = [
  { a: '/movimientos', etiqueta: 'Movimientos' },
  { a: '/compras', etiqueta: 'Compras' },
]

export default function TabsHistorial() {
  return (
    <div className="tabs tabs--iguales seccion" role="tablist" aria-label="Historial">
      {DESTINOS.map(({ a, etiqueta }) => (
        <NavLink
          key={a}
          to={a}
          className={({ isActive }) => `tab ${isActive ? 'tab--activo' : ''}`}
        >
          {etiqueta}
        </NavLink>
      ))}
    </div>
  )
}
