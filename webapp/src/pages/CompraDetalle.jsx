import { useState } from 'react'
import { useParams } from 'react-router-dom'

import {
  cancelarCompra,
  cambiarEstadoCompra,
  reponerStockCompra,
} from '../api/compras.js'
import { useAuth } from '../auth/AuthContext.jsx'
import Badge from '../components/Badge.jsx'
import Encabezado from '../components/Encabezado.jsx'
import { Esqueleto, EstadoError } from '../components/Estados.jsx'
import { useApi } from '../hooks/useApi.js'
import { dinero, ESTADO_COMPRA, fechaCorta } from '../utils/format.js'

export default function CompraDetalle() {
  const { id } = useParams()
  const { token, esAdmin } = useAuth()
  const { datos: compra, cargando, error, recargar } = useApi(
    `/api/mobile/compras/${id}/`,
  )

  const [accion, setAccion] = useState(null)
  const [aviso, setAviso] = useState(null)
  const [errorAccion, setErrorAccion] = useState(null)

  async function ejecutar(nombre, mensaje, tarea) {
    setAccion(nombre)
    setAviso(null)
    setErrorAccion(null)
    try {
      await tarea()
      setAviso(mensaje)
      recargar()
    } catch (fallo) {
      setErrorAccion(fallo)
    } finally {
      setAccion(null)
    }
  }

  function cancelar(reponerAhora) {
    const texto = reponerAhora
      ? '¿Cancelar la compra y devolver el stock ahora? Usalo si el pedido no salió del local.'
      : '¿Cancelar la compra sin devolver el stock? Usalo si el pedido ya salió y esperás la devolución.'
    if (!window.confirm(texto)) return

    ejecutar(
      'cancelar',
      reponerAhora
        ? 'Compra cancelada y stock repuesto.'
        : 'Compra cancelada. El stock quedó pendiente de reposición.',
      () => cancelarCompra(token, id, reponerAhora),
    )
  }

  if (cargando) {
    return (
      <div className="pagina">
        <Encabezado titulo="Compra" volver />
        <Esqueleto alto={120} />
        <div style={{ height: 16 }} />
        <Esqueleto alto={220} />
      </div>
    )
  }

  if (error) {
    return (
      <div className="pagina">
        <Encabezado titulo="Compra" volver />
        <EstadoError error={error} onReintentar={recargar} />
      </div>
    )
  }

  if (!compra) return null

  const estadoCompra = ESTADO_COMPRA[compra.estado] || {
    texto: compra.estado,
    tono: 'neutro',
  }
  const acciones = compra.acciones || {}
  const ocupado = accion !== null

  return (
    <div className="pagina">
      <Encabezado
        titulo={`Compra #${compra.codigo}`}
        subtitulo={fechaCorta(compra.created_at)}
        volver
      />

      <section className="tarjeta">
        <div className="detalle__cabecera">
          <div className="chips">
            <Badge tono={estadoCompra.tono}>{compra.estado_display}</Badge>
            {compra.stock_pendiente ? <Badge tono="rojo">Stock sin reponer</Badge> : null}
          </div>
          <p className="detalle__precio dinero">{dinero(compra.total)}</p>
        </div>
        <p className="texto-suave texto-chico">
          {compra.cliente.nombre} · {compra.items_count}{' '}
          {compra.items_count === 1 ? 'ítem' : 'ítems'} · {compra.unidades} u.
        </p>
      </section>

      {aviso ? (
        <p className="aviso aviso--exito" role="status">
          {aviso}
        </p>
      ) : null}

      {errorAccion ? (
        <p className="aviso aviso--error" role="alert">
          {errorAccion.message || 'No pudimos completar la acción.'}
        </p>
      ) : null}

      {compra.estado === 'CANCELADA' ? (
        <section className="tarjeta seccion">
          <h2 className="seccion__titulo">Stock</h2>
          {compra.stock_repuesto ? (
            <p className="aviso aviso--exito">
              Stock repuesto el {fechaCorta(compra.stock_repuesto_en)}
              {compra.stock_repuesto_por ? ` por ${compra.stock_repuesto_por}` : ''}.
            </p>
          ) : (
            <>
              <p className="aviso aviso--error">
                La compra está cancelada pero el stock sigue descontado.
              </p>
              {esAdmin ? (
                <button
                  type="button"
                  className="boton boton--peligro boton--bloque"
                  disabled={ocupado}
                  onClick={() =>
                    ejecutar('reponer', 'Stock repuesto.', () =>
                      reponerStockCompra(token, id),
                    )
                  }
                >
                  {accion === 'reponer' ? 'Reponiendo…' : 'Reponer stock ahora'}
                </button>
              ) : (
                <p className="texto-suave texto-chico">
                  Solo el administrador puede reponer el stock.
                </p>
              )}
            </>
          )}
        </section>
      ) : null}

      <section className="seccion">
        <h2 className="seccion__titulo">Ítems</h2>
        <ul className="lista">
          {compra.items.map((item) => (
            <li key={item.producto} className="item">
              <div className="item__cuerpo">
                <p className="item__titulo">{item.producto_nombre}</p>
                <p className="texto-suave texto-chico">
                  {item.cantidad} × {dinero(item.precio_unitario)}
                </p>
              </div>
              <span className="dinero">{dinero(item.subtotal)}</span>
            </li>
          ))}
        </ul>
      </section>

      {esAdmin && (acciones.puede_pagar || acciones.puede_enviar || acciones.puede_cancelar) ? (
        <section className="tarjeta seccion">
          <h2 className="seccion__titulo">Acciones</h2>

          <div className="acciones-compra">
            {acciones.puede_pagar ? (
              <button
                type="button"
                className="boton boton--primario boton--bloque"
                disabled={ocupado}
                onClick={() =>
                  ejecutar('pagar', 'Compra marcada como pagada.', () =>
                    cambiarEstadoCompra(token, id, 'PAGADA'),
                  )
                }
              >
                {accion === 'pagar' ? 'Guardando…' : 'Marcar como pagada'}
              </button>
            ) : null}

            {acciones.puede_enviar ? (
              <button
                type="button"
                className="boton boton--primario boton--bloque"
                disabled={ocupado}
                onClick={() =>
                  ejecutar('enviar', 'Compra marcada como enviada.', () =>
                    cambiarEstadoCompra(token, id, 'ENVIADA'),
                  )
                }
              >
                {accion === 'enviar' ? 'Guardando…' : 'Marcar como enviada'}
              </button>
            ) : null}
          </div>

          {acciones.puede_cancelar ? (
            <div className="acciones-compra acciones-compra--cancelar">
              <h3 className="seccion__titulo">Cancelar compra</h3>
              <p className="texto-suave texto-chico">
                El stock se descuenta al crear la compra. Elegí cuándo devolverlo.
              </p>

              <button
                type="button"
                className="boton boton--peligro boton--bloque"
                disabled={ocupado}
                onClick={() => cancelar(true)}
              >
                Cancelar y reponer stock ahora
              </button>
              <p className="texto-suave texto-chico">
                La compra no fue entregada ni salió del local.
              </p>

              <button
                type="button"
                className="boton boton--fantasma boton--bloque"
                disabled={ocupado}
                onClick={() => cancelar(false)}
              >
                Cancelar y reponer más tarde
              </button>
              <p className="texto-suave texto-chico">
                La compra ya salió y esperás que vuelva el producto.
              </p>
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="seccion">
        <h2 className="seccion__titulo">Cliente y envío</h2>
        <div className="tarjeta">
          <div className="mini-grid">
            <div className="mini-dato">
              <span className="mini-dato__etiqueta">Cliente</span>
              <span className="mini-dato__valor">{compra.cliente.nombre}</span>
            </div>
            <div className="mini-dato mini-dato--ancho">
              <span className="mini-dato__etiqueta">Email</span>
              <span className="mini-dato__valor">{compra.cliente.email}</span>
            </div>
            {compra.cliente.telefono ? (
              <div className="mini-dato">
                <span className="mini-dato__etiqueta">Teléfono</span>
                <span className="mini-dato__valor">{compra.cliente.telefono}</span>
              </div>
            ) : null}
            <div className="mini-dato mini-dato--ancho">
              <span className="mini-dato__etiqueta">Envío</span>
              <span className="mini-dato__valor">
                {compra.direccion_envio || 'Retira en el local'}
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="seccion">
        <h2 className="seccion__titulo">Auditoría</h2>
        <div className="tarjeta">
          <div className="mini-grid">
            <div className="mini-dato">
              <span className="mini-dato__etiqueta">Creada</span>
              <span className="mini-dato__valor">{fechaCorta(compra.created_at)}</span>
            </div>
            {compra.estado_actualizado_en ? (
              <div className="mini-dato">
                <span className="mini-dato__etiqueta">Último cambio</span>
                <span className="mini-dato__valor">
                  {fechaCorta(compra.estado_actualizado_en)}
                  {compra.estado_actualizado_por
                    ? ` · ${compra.estado_actualizado_por}`
                    : ''}
                </span>
              </div>
            ) : null}
          </div>
        </div>
      </section>
    </div>
  )
}
