import { Link } from 'react-router-dom'

import { ESTADO_PRODUCTO, dinero } from '../utils/format.js'
import Badge from './Badge.jsx'

export default function ProductoCard({ producto }) {
  const estado = ESTADO_PRODUCTO[producto.estado] || { texto: '—', tono: 'neutro' }

  return (
    <Link to={`/productos/${producto.id}`} className="producto">
      <div className="producto__foto">
        {producto.imagen ? (
          <img src={producto.imagen} alt="" loading="lazy" />
        ) : (
          <span className="producto__inicial">
            {(producto.nombre || '?').slice(0, 1).toUpperCase()}
          </span>
        )}
      </div>

      <div className="producto__cuerpo">
        <div className="producto__fila">
          <h3 className="producto__nombre">{producto.nombre}</h3>
          <Badge tono={estado.tono}>{estado.texto}</Badge>
        </div>
        <p className="texto-suave texto-chico">
          {producto.categoria || 'Sin categoría'} · Stock {producto.stock_actual}{' '}
          (mín. {producto.stock_minimo})
        </p>
        <p className="producto__precio dinero">{dinero(producto.precio_venta)}</p>
      </div>
    </Link>
  )
}
