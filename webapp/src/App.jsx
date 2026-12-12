import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { useAuth } from './auth/AuthContext.jsx'
import { haySalidaPendiente } from './auth/sesion.js'
import AppShell from './components/AppShell.jsx'
import CompraDetalle from './pages/CompraDetalle.jsx'
import Compras from './pages/Compras.jsx'
import Inicio from './pages/Inicio.jsx'
import InicioTurnos from './pages/InicioTurnos.jsx'
import Login from './pages/Login.jsx'
import Movimientos from './pages/Movimientos.jsx'
import Organizacion from './pages/Organizacion.jsx'
import Perfil from './pages/Perfil.jsx'
import ProductoDetalle from './pages/ProductoDetalle.jsx'
import Productos from './pages/Productos.jsx'
import TurnoDetalle from './pages/TurnoDetalle.jsx'
import Turnos from './pages/Turnos.jsx'
import ClientesTurnos from './pages/turnos/Clientes.jsx'
import ConfiguracionTurnos from './pages/turnos/Configuracion.jsx'
import Profesionales from './pages/turnos/Profesionales.jsx'
import Rubros from './pages/turnos/Rubros.jsx'
import Servicios from './pages/turnos/Servicios.jsx'
import TurnoNuevo from './pages/turnos/TurnoNuevo.jsx'

function RutaPrivada({ children }) {
  const { token } = useAuth()
  const ubicacion = useLocation()

  if (!token) {
    const desde = haySalidaPendiente()
      ? '/'
      : `${ubicacion.pathname}${ubicacion.search}`
    return (
      <Navigate
        to="/login"
        replace
        state={{ desde }}
      />
    )
  }
  return children
}

function RutaModulo({ modulo, children }) {
  const { tieneModulo } = useAuth()

  if (!tieneModulo(modulo)) {
    return <Navigate to="/" replace />
  }
  return children
}

function RutaAdmin({ children }) {
  const { esAdmin } = useAuth()

  if (!esAdmin) {
    return <Navigate to="/turnos" replace />
  }
  return children
}

function RutaTurnosAdmin({ children }) {
  return (
    <RutaModulo modulo="turnos">
      <RutaAdmin>{children}</RutaAdmin>
    </RutaModulo>
  )
}

function Pantalla({ titulo, detalle }) {
  return (
    <div className="pagina pantalla-centro">
      <p className="vacio__titulo">{titulo}</p>
      <p className="texto-suave texto-chico">{detalle}</p>
    </div>
  )
}

export default function App() {
  const { token, modulos, tieneModulo } = useAuth()

  if (token && modulos === null) {
    return <Pantalla titulo="Cargando…" detalle="Estamos preparando tu cuenta." />
  }

  const inicio = tieneModulo('inventario') ? (
    <Inicio />
  ) : tieneModulo('turnos') ? (
    <InicioTurnos />
  ) : (
    <Pantalla
      titulo="Sin módulos habilitados"
      detalle="Pedile al administrador que active Stock o Turnos para tu empresa."
    />
  )

  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route
        element={
          <RutaPrivada>
            <AppShell />
          </RutaPrivada>
        }
      >
        <Route index element={inicio} />

        <Route
          path="/productos"
          element={
            <RutaModulo modulo="inventario">
              <Productos />
            </RutaModulo>
          }
        />
        <Route
          path="/productos/:id"
          element={
            <RutaModulo modulo="inventario">
              <ProductoDetalle />
            </RutaModulo>
          }
        />
        <Route
          path="/movimientos"
          element={
            <RutaModulo modulo="inventario">
              <Movimientos />
            </RutaModulo>
          }
        />
        <Route
          path="/compras"
          element={
            <RutaModulo modulo="inventario">
              <Compras />
            </RutaModulo>
          }
        />
        <Route
          path="/compras/:id"
          element={
            <RutaModulo modulo="inventario">
              <CompraDetalle />
            </RutaModulo>
          }
        />
        <Route
          path="/organizacion"
          element={
            <RutaModulo modulo="inventario">
              <Organizacion />
            </RutaModulo>
          }
        />

        <Route
          path="/turnos/nuevo"
          element={
            <RutaModulo modulo="turnos">
              <TurnoNuevo />
            </RutaModulo>
          }
        />
        <Route
          path="/turnos/config"
          element={
            <RutaTurnosAdmin>
              <ConfiguracionTurnos />
            </RutaTurnosAdmin>
          }
        />
        <Route
          path="/turnos/rubros"
          element={
            <RutaTurnosAdmin>
              <Rubros />
            </RutaTurnosAdmin>
          }
        />
        <Route
          path="/turnos/servicios"
          element={
            <RutaTurnosAdmin>
              <Servicios />
            </RutaTurnosAdmin>
          }
        />
        <Route
          path="/turnos/profesionales"
          element={
            <RutaTurnosAdmin>
              <Profesionales />
            </RutaTurnosAdmin>
          }
        />
        <Route
          path="/turnos/clientes"
          element={
            <RutaTurnosAdmin>
              <ClientesTurnos />
            </RutaTurnosAdmin>
          }
        />
        <Route
          path="/turnos"
          element={
            <RutaModulo modulo="turnos">
              <Turnos />
            </RutaModulo>
          }
        />
        <Route
          path="/turnos/:id"
          element={
            <RutaModulo modulo="turnos">
              <TurnoDetalle />
            </RutaModulo>
          }
        />

        <Route path="/perfil" element={<Perfil />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
