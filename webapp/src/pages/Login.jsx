import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext.jsx'
import { consumirSalida } from '../auth/sesion.js'
import BotonInstalar from '../components/BotonInstalar.jsx'
import Logo from '../components/Logo.jsx'

export default function Login() {
  const { token, login, loginInvitado } = useAuth()
  const navegar = useNavigate()
  const ubicacion = useLocation()
  const [salidaExplicita] = useState(consumirSalida)
  const destino = salidaExplicita ? '/' : ubicacion.state?.desde || '/'

  const [modo, setModo] = useState('cuenta')
  const [usuario, setUsuario] = useState('')
  const [clave, setClave] = useState('')
  const [claveInvitado, setClaveInvitado] = useState('')
  const [error, setError] = useState(null)
  const [enviando, setEnviando] = useState(false)

  if (token) return <Navigate to={destino} replace />

  async function enviar(evento) {
    evento.preventDefault()
    if (enviando) return

    setError(null)
    setEnviando(true)
    try {
      if (modo === 'cuenta') {
        await login(usuario.trim(), clave)
      } else {
        await loginInvitado(claveInvitado.trim())
      }
      navegar(destino, { replace: true })
    } catch (err) {
      setError(err.message || 'No pudimos iniciar sesión.')
    } finally {
      setEnviando(false)
    }
  }

  function cambiarModo() {
    setError(null)
    setModo((actual) => (actual === 'cuenta' ? 'invitado' : 'cuenta'))
  }

  return (
    <div className="login-pantalla">
      <div className="login">
        <div className="login__marca">
          <Logo variante="completo" className="login__logo-full" />
          <h1 className="solo-lectores">StockSys</h1>
          <p className="login__bajada">Tu negocio, en el bolsillo.</p>
          <p className="login__aclaracion" lang="es">
            StockSys es una base de datos multiuso: hoy se usa para control de
            stock y como gestor de turnos para negocios.
          </p>
          <p className="login__aclaracion login__aclaracion--en" lang="en">
            StockSys is a multi-purpose database: today it is used for inventory
            control and as an appointment manager for businesses.
          </p>
        </div>

        <form className="tarjeta login__tarjeta" onSubmit={enviar}>
          {modo === 'cuenta' ? (
            <>
              <label className="campo">
                <span className="campo__label">Usuario</span>
                <input
                  className="input"
                  value={usuario}
                  onChange={(evento) => setUsuario(evento.target.value)}
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck="false"
                  required
                />
              </label>

              <label className="campo">
                <span className="campo__label">Contraseña</span>
                <input
                  className="input"
                  type="password"
                  value={clave}
                  onChange={(evento) => setClave(evento.target.value)}
                  autoComplete="current-password"
                  required
                />
              </label>
            </>
          ) : (
            <>
              <label className="campo">
                <span className="campo__label">Clave de invitado</span>
                <input
                  className="input"
                  value={claveInvitado}
                  onChange={(evento) => setClaveInvitado(evento.target.value)}
                  autoCapitalize="none"
                  spellCheck="false"
                  required
                />
              </label>
              <p className="texto-suave texto-chico">
                Pedile la clave al administrador. Da acceso de solo lectura durante 8 horas.
              </p>
            </>
          )}

          {error ? (
            <p className="aviso aviso--error" role="alert">
              {error}
            </p>
          ) : null}

          <button
            className="boton boton--primario boton--bloque"
            type="submit"
            disabled={enviando}
          >
            {enviando
              ? 'Ingresando…'
              : modo === 'cuenta'
                ? 'Ingresar'
                : 'Entrar como invitado'}
          </button>

          <button type="button" className="boton-texto" onClick={cambiarModo}>
            {modo === 'cuenta'
              ? 'Tengo una clave de invitado'
              : 'Volver al ingreso con usuario'}
          </button>
        </form>

        <div className="login__instalar">
          <BotonInstalar
            bloque
            variante="secundario"
            mensajeInstalada={false}
          />
        </div>

        <p className="login__pie">
          Se abre desde el navegador y se puede instalar en la pantalla de inicio.
        </p>
      </div>
    </div>
  )
}
