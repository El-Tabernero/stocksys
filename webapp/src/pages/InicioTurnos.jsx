import { Link } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { EstadoError, Esqueleto, Vacio } from '../components/Estados.jsx'
import { IconoCalendario } from '../components/Iconos.jsx'
import TurnoItem from '../components/TurnoItem.jsx'
import { useApi } from '../hooks/useApi.js'
import { dinero, fechaHoraLarga, fechaISOlocal } from '../utils/format.js'

const KPIS = [
  { clave: 'total', etiqueta: 'Turnos hoy' },
  { clave: 'pendientes', etiqueta: 'Pendientes', tono: 'ambar' },
  { clave: 'confirmados', etiqueta: 'Confirmados', tono: 'verde' },
  { clave: 'completados', etiqueta: 'Completados', tono: 'neutro' },
]

export default function InicioTurnos() {
  const { usuario } = useAuth()
  const { datos, cargando, error, recargar } = useApi(
    '/api/mobile/turnos/dashboard/',
  )
  const proximosFuturos = (datos?.proximos || []).filter(
    (turno) => fechaISOlocal(new Date(turno.fecha_hora_inicio)) !== datos.hoy,
  )

  return (
    <div className="pagina">
      <Encabezado
        titulo={`Hola, ${usuario?.nombre || 'equipo'}`}
        subtitulo={usuario?.empresa || 'Turnos'}
      />

      {cargando ? (
        <div aria-hidden="true">
          <div className="grid-kpis">
            {Array.from({ length: 4 }).map((_, indice) => (
              <Esqueleto key={indice} alto={84} />
            ))}
          </div>
          <div style={{ height: 16 }} />
          <Esqueleto alto={150} />
        </div>
      ) : null}

      {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

      {datos ? (
        <>
          <div className="grid-kpis">
            {KPIS.map((kpi) => (
              <div key={kpi.clave} className="kpi">
                <p
                  className={`kpi__valor ${kpi.tono ? `kpi__valor--${kpi.tono}` : ''}`}
                >
                  {datos.resumen[kpi.clave] ?? 0}
                </p>
                <p className="kpi__etiqueta">{kpi.etiqueta}</p>
              </div>
            ))}
          </div>

          <section className="tarjeta seccion" aria-labelledby="titulo-ingresos">
            <div className="tarjeta__cabecera">
              <h2 className="seccion__titulo" id="titulo-ingresos">
                Ingresos de hoy
              </h2>
              <span className="dinero kpi__valor kpi__valor--verde turno-ingresos">
                {dinero(datos.ingresos_hoy)}
              </span>
            </div>
            <p className="texto-suave texto-chico">
              {datos.clientes_count}{' '}
              {datos.clientes_count === 1 ? 'cliente' : 'clientes'} ·{' '}
              {datos.profesionales_count}{' '}
              {datos.profesionales_count === 1
                ? 'profesional activo'
                : 'profesionales activos'}
            </p>
            <p className="texto-suave texto-chico">{fechaHoraLarga(datos.hoy)}</p>
          </section>

          <section className="seccion" aria-labelledby="titulo-proximos">
            <div className="tarjeta__cabecera">
              <h2 className="seccion__titulo" id="titulo-proximos">
                Próximos días
              </h2>
              <Link className="chip" to="/turnos">
                <IconoCalendario width="16" height="16" />
                Agenda
              </Link>
            </div>

            {proximosFuturos.length === 0 ? (
              <Vacio
                titulo="No hay turnos para los próximos días"
                detalle="Los turnos reservados para mañana en adelante van a aparecer acá."
              />
            ) : (
              <ul className="lista">
                {proximosFuturos.map((turno) => (
                  <li key={turno.id}>
                    <TurnoItem turno={turno} />
                  </li>
                ))}
              </ul>
            )}
          </section>

          {datos.turnos_hoy.length > 0 ? (
            <section className="seccion" aria-labelledby="titulo-hoy">
              <h2 className="seccion__titulo" id="titulo-hoy">
                Agenda de hoy
              </h2>
              <ul className="lista">
                {datos.turnos_hoy.map((turno) => (
                  <li key={turno.id}>
                    <TurnoItem turno={turno} />
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </>
      ) : null}
    </div>
  )
}
