import { useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import Badge from '../components/Badge.jsx'
import Encabezado from '../components/Encabezado.jsx'
import {
  IconoLuna,
  IconoMonitor,
  IconoSalir,
  IconoSol,
} from '../components/Iconos.jsx'
import { useTema } from '../theme/TemaContext.jsx'
import { iniciales, rolLegible } from '../utils/format.js'

const TEMAS = [
  { valor: 'light', etiqueta: 'Claro', Icono: IconoSol },
  { valor: 'dark', etiqueta: 'Oscuro', Icono: IconoLuna },
  { valor: 'system', etiqueta: 'Sistema', Icono: IconoMonitor },
]

export default function Perfil() {
  const { usuario, esAdmin, cerrarSesion } = useAuth()
  const { tema, setTema } = useTema()
  const navegar = useNavigate()

  function salir() {
    cerrarSesion()
    navegar('/login', { replace: true })
  }

  return (
    <div className="pagina">
      <Encabezado titulo="Perfil" />

      <section className="tarjeta perfil">
        <div className="perfil__fila">
          <div className="avatar" aria-hidden="true">
            {iniciales(usuario?.nombre)}
          </div>
          <div className="perfil__datos">
            <h2 className="perfil__nombre">{usuario?.nombre || 'Usuario'}</h2>
            <p className="texto-suave texto-chico">{usuario?.empresa || '—'}</p>
          </div>
          <Badge tono={usuario?.es_invitado ? 'ambar' : esAdmin ? 'verde' : 'neutro'}>
            {rolLegible(usuario)}
          </Badge>
        </div>

        <dl className="perfil__lista">
          <div className="perfil__item">
            <dt>Empresa</dt>
            <dd>{usuario?.empresa || '—'}</dd>
          </div>
          <div className="perfil__item">
            <dt>Rol</dt>
            <dd>{rolLegible(usuario)}</dd>
          </div>
          <div className="perfil__item">
            <dt>Módulos</dt>
            <dd>
              {usuario?.modulos?.length
                ? usuario.modulos
                    .map((codigo) =>
                      codigo === 'turnos' ? 'Turnos' : 'Stock y tienda',
                    )
                    .join(' · ')
                : '—'}
            </dd>
          </div>
          <div className="perfil__item">
            <dt>Tipo de acceso</dt>
            <dd>{usuario?.es_invitado ? 'Invitado (8 h)' : 'Usuario de la empresa'}</dd>
          </div>
        </dl>
      </section>

      {usuario?.es_invitado ? (
        <p className="aviso aviso--info seccion">
          Estás en modo invitado: podés consultar el catálogo y el historial, pero no
          modificar stock.
        </p>
      ) : null}

      <section className="seccion">
        <h2 className="seccion__titulo">Apariencia</h2>
        <div className="selector-tema" role="group" aria-label="Tema de la aplicación">
          {TEMAS.map((opcion) => (
            <button
              key={opcion.valor}
              type="button"
              className={`chip chip--tema ${tema === opcion.valor ? 'chip--activo' : ''}`}
              aria-pressed={tema === opcion.valor}
              onClick={() => setTema(opcion.valor)}
            >
              <opcion.Icono width="18" height="18" />
              {opcion.etiqueta}
            </button>
          ))}
        </div>
      </section>

      <section className="seccion">
        <button type="button" className="boton boton--peligro boton--bloque" onClick={salir}>
          <IconoSalir width="18" height="18" />
          Cerrar sesión
        </button>
      </section>

      <p className="pie-app texto-suave texto-chico">
        StockSys WebApp · Etapa 3 (consulta)
        <br />
        {import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'}
      </p>
    </div>
  )
}
