import { Link } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import { useCerrarSesion } from '../auth/useCerrarSesion.js'
import Badge from '../components/Badge.jsx'
import BotonInstalar from '../components/BotonInstalar.jsx'
import Encabezado from '../components/Encabezado.jsx'
import Interruptor from '../components/Interruptor.jsx'
import {
  IconoChevron,
  IconoLuna,
  IconoMonitor,
  IconoSalir,
  IconoSol,
} from '../components/Iconos.jsx'
import { MINUTOS_ALARMA } from '../preferencias/constantes.js'
import { usePreferencias } from '../preferencias/PreferenciasContext.jsx'
import { useTema } from '../theme/TemaContext.jsx'
import { iniciales, rolLegible } from '../utils/format.js'

const TEMAS = [
  { valor: 'light', etiqueta: 'Claro', Icono: IconoSol },
  { valor: 'dark', etiqueta: 'Oscuro', Icono: IconoLuna },
  { valor: 'system', etiqueta: 'Sistema', Icono: IconoMonitor },
]

export default function Perfil() {
  const { usuario, esAdmin, tieneModulo } = useAuth()
  const { tema, setTema } = useTema()
  const { preferencias, setPreferencia, restablecer } = usePreferencias()
  const salir = useCerrarSesion()
  const usaTurnos = tieneModulo('turnos')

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

      {usaTurnos ? (
        <section className="seccion" aria-labelledby="titulo-avisos-turnos">
          <h2 className="seccion__titulo" id="titulo-avisos-turnos">
            Avisos de turnos
          </h2>
          <div className="tarjeta preferencias">
            <div className="preferencia">
              <div className="preferencia__texto">
                <p className="preferencia__titulo">Alarma de turnos</p>
                <p className="texto-suave texto-chico">
                  Recordatorio general para toda la agenda, no por turno.
                </p>
              </div>
              <Interruptor
                activo={preferencias.alarmaTurnos}
                onChange={(valor) => setPreferencia('alarmaTurnos', valor)}
                etiqueta="Alarma de turnos"
              />
            </div>

            <label className="campo preferencia__campo">
              <span className="campo__label">Avisar antes</span>
              <select
                className="input"
                value={preferencias.minutosAlarma}
                disabled={!preferencias.alarmaTurnos}
                onChange={(evento) =>
                  setPreferencia('minutosAlarma', evento.target.value)
                }
              >
                {MINUTOS_ALARMA.map((minutos) => (
                  <option key={minutos} value={minutos}>
                    {minutos} minutos
                  </option>
                ))}
              </select>
            </label>

            <p className="texto-suave texto-chico preferencia__nota">
              Se guarda en este dispositivo. Las notificaciones push se van a
              activar más adelante.
            </p>
          </div>
        </section>
      ) : null}

      <section className="seccion" aria-labelledby="titulo-otros-avisos">
        <h2 className="seccion__titulo" id="titulo-otros-avisos">
          Otros avisos
        </h2>
        <div className="tarjeta preferencias">
          <div className="preferencia preferencia--deshabilitada">
            <div className="preferencia__texto">
              <p className="preferencia__titulo">
                {usaTurnos
                  ? 'Recordatorio al cliente'
                  : 'Alerta de stock bajo'}
              </p>
              <p className="texto-suave texto-chico">
                {usaTurnos
                  ? 'Enviar el recordatorio del turno por WhatsApp.'
                  : 'Avisar cuando un producto llegue al stock mínimo.'}
              </p>
            </div>
            <Badge tono="neutro">Próximamente</Badge>
          </div>

          <div className="preferencia preferencia--deshabilitada">
            <div className="preferencia__texto">
              <p className="preferencia__titulo">Resumen diario</p>
              <p className="texto-suave texto-chico">
                Un correo con la agenda o el movimiento del día.
              </p>
            </div>
            <Badge tono="neutro">Próximamente</Badge>
          </div>
        </div>

        <button type="button" className="boton-texto" onClick={restablecer}>
          Restablecer preferencias
        </button>
      </section>

      {usaTurnos && esAdmin ? (
        <section className="seccion" aria-labelledby="titulo-turnos-config">
          <h2 className="seccion__titulo" id="titulo-turnos-config">
            Turnos
          </h2>
          <Link className="item item--enlace" to="/turnos/config">
            <div className="item__cuerpo">
              <p className="item__titulo">Configurar agenda</p>
              <p className="texto-suave texto-chico">
                Profesionales, servicios, rubros y clientes.
              </p>
            </div>
            <IconoChevron className="texto-suave" />
          </Link>
        </section>
      ) : null}

      <section className="seccion" aria-labelledby="titulo-aplicacion">
        <h2 className="seccion__titulo" id="titulo-aplicacion">
          Aplicación
        </h2>
        <div className="tarjeta instalacion">
          <div className="instalacion__texto">
            <p className="preferencia__titulo">StockSys en tu celular</p>
            <p className="texto-suave texto-chico">
              Instalala como app para abrirla más rápido y usarla sin conexión.
            </p>
          </div>
          <BotonInstalar bloque mostrarAyudaSinPrompt />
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
