import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { EsqueletoInicio, EstadoError, Vacio } from '../components/Estados.jsx'
import TendenciaSVG from '../components/TendenciaSVG.jsx'
import { useApi } from '../hooks/useApi.js'
import {
  cantidadConSigno,
  fechaCorta,
  TIPO_MOVIMIENTO,
} from '../utils/format.js'

const RANGOS = [
  { clave: 'semana', etiqueta: '7 días' },
  { clave: 'mes', etiqueta: '30 días' },
  { clave: 'trimestre', etiqueta: '12 sem.' },
  { clave: 'semestre', etiqueta: '6 meses' },
]

const KPIS = [
  { clave: 'total_productos', etiqueta: 'Productos' },
  { clave: 'en_stock', etiqueta: 'En stock', tono: 'verde' },
  { clave: 'stock_bajo', etiqueta: 'Stock bajo', tono: 'ambar' },
  { clave: 'sin_stock', etiqueta: 'Sin stock', tono: 'rojo' },
]

export default function Inicio() {
  const { usuario } = useAuth()
  const { datos, cargando, error, recargar } = useApi('/api/mobile/dashboard/')
  const [rango, setRango] = useState('semana')

  const serie = datos?.series?.[rango]
  const alertas = datos ? datos.alerta.stock_bajo + datos.alerta.sin_stock : 0

  return (
    <div className="pagina">
      <Encabezado
        titulo={`Hola, ${usuario?.nombre || 'equipo'}`}
        subtitulo={usuario?.empresa || 'StockSys'}
      />

      {cargando ? <EsqueletoInicio /> : null}

      {error ? <EstadoError error={error} onReintentar={recargar} /> : null}

      {datos ? (
        <>
          <div className="grid-kpis">
            {KPIS.map((kpi) => (
              <div key={kpi.clave} className="kpi">
                <p className={`kpi__valor ${kpi.tono ? `kpi__valor--${kpi.tono}` : ''}`}>
                  {datos.kpis[kpi.clave]}
                </p>
                <p className="kpi__etiqueta">{kpi.etiqueta}</p>
              </div>
            ))}
          </div>

          {alertas > 0 ? (
            <div className="tarjeta tarjeta--alerta seccion">
              <p className="aviso-reposicion__titulo">Reposición pendiente</p>
              <div className="aviso-reposicion">
                <p className="texto-chico">
                  {datos.alerta.stock_bajo} con stock bajo · {datos.alerta.sin_stock}{' '}
                  sin stock
                </p>
                <div className="chips">
                  {datos.alerta.stock_bajo > 0 ? (
                    <Link className="chip chip--activo" to="/productos?estado=bajo">
                      Ver bajos
                    </Link>
                  ) : null}
                  {datos.alerta.sin_stock > 0 ? (
                    <Link className="chip" to="/productos?estado=sin">
                      Ver sin stock
                    </Link>
                  ) : null}
                </div>
              </div>
            </div>
          ) : null}

          <section className="tarjeta seccion" aria-labelledby="titulo-movimientos">
            <div className="tarjeta__cabecera">
              <h2 className="seccion__titulo" id="titulo-movimientos">
                Movimientos
              </h2>
              <div className="tabs" role="tablist" aria-label="Período del gráfico">
                {RANGOS.map((opcion) => (
                  <button
                    key={opcion.clave}
                    type="button"
                    role="tab"
                    aria-selected={rango === opcion.clave}
                    className={`tab ${rango === opcion.clave ? 'tab--activo' : ''}`}
                    onClick={() => setRango(opcion.clave)}
                  >
                    {opcion.etiqueta}
                  </button>
                ))}
              </div>
            </div>

            <TendenciaSVG serie={serie} />

            <div className="leyenda">
              <span>
                <i className="leyenda__punto leyenda__punto--entrada" />
                Entradas {serie?.total_entradas ?? 0}
              </span>
              <span>
                <i className="leyenda__punto leyenda__punto--salida" />
                Salidas {serie?.total_salidas ?? 0}
              </span>
            </div>
          </section>

          <section className="seccion" aria-labelledby="titulo-actividad">
            <h2 className="seccion__titulo" id="titulo-actividad">
              Actividad reciente
            </h2>

            {datos.actividad_reciente.length === 0 ? (
              <Vacio
                titulo="Todavía no hay movimientos"
                detalle="Cuando registres entradas o salidas van a aparecer acá."
              />
            ) : (
              <ul className="lista">
                {datos.actividad_reciente.map((movimiento) => {
                  const tipo = TIPO_MOVIMIENTO[movimiento.tipo] || {
                    texto: movimiento.tipo,
                    tono: 'neutro',
                  }
                  return (
                    <li key={movimiento.id} className="item">
                      <span className={`punto punto--${tipo.tono}`} />
                      <div className="item__cuerpo">
                        <p className="item__titulo">{movimiento.producto}</p>
                        <p className="texto-suave texto-chico">
                          {tipo.texto} · {fechaCorta(movimiento.fecha)}
                        </p>
                      </div>
                      <span className={`mov-cantidad mov-cantidad--${tipo.tono}`}>
                        {cantidadConSigno(movimiento.tipo, movimiento.cantidad)}
                      </span>
                    </li>
                  )
                })}
              </ul>
            )}
          </section>
        </>
      ) : null}
    </div>
  )
}
