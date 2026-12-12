import { Link } from 'react-router-dom'

import Encabezado from '../../components/Encabezado.jsx'
import { IconoChevron } from '../../components/Iconos.jsx'

const SECCIONES = [
  {
    ruta: '/turnos/rubros',
    titulo: 'Rubros',
    detalle: 'Agrupá tus servicios por tipo de atención.',
  },
  {
    ruta: '/turnos/servicios',
    titulo: 'Servicios',
    detalle: 'Duración, precio y rubro de cada servicio.',
  },
  {
    ruta: '/turnos/profesionales',
    titulo: 'Profesionales',
    detalle: 'Quiénes atienden y qué servicios pueden realizar.',
  },
  {
    ruta: '/turnos/clientes',
    titulo: 'Clientes',
    detalle: 'Datos de contacto y ficha de cada cliente.',
  },
]

export default function ConfiguracionTurnos() {
  return (
    <div className="pagina">
      <Encabezado titulo="Configuración" subtitulo="Turnos" volver />

      <p className="texto-suave texto-chico">
        Estos datos se usan al cargar turnos. Solo el administrador de la
        empresa puede modificarlos.
      </p>

      <ul className="lista seccion">
        {SECCIONES.map((seccion) => (
          <li key={seccion.ruta}>
            <Link className="item item--enlace" to={seccion.ruta}>
              <div className="item__cuerpo">
                <p className="item__titulo">{seccion.titulo}</p>
                <p className="texto-suave texto-chico">{seccion.detalle}</p>
              </div>
              <IconoChevron className="texto-suave" />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
