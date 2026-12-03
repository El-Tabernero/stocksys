import { Navigate, Route, Routes, useLocation } from 'react-router-dom'

import { useAuth } from './auth/AuthContext.jsx'
import AppShell from './components/AppShell.jsx'
import CompraDetalle from './pages/CompraDetalle.jsx'
import Compras from './pages/Compras.jsx'
import Inicio from './pages/Inicio.jsx'
import Login from './pages/Login.jsx'
import Movimientos from './pages/Movimientos.jsx'
import Organizacion from './pages/Organizacion.jsx'
import Perfil from './pages/Perfil.jsx'
import ProductoDetalle from './pages/ProductoDetalle.jsx'
import Productos from './pages/Productos.jsx'

function RutaPrivada({ children }) {
  const { token } = useAuth()
  const ubicacion = useLocation()

  if (!token) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ desde: `${ubicacion.pathname}${ubicacion.search}` }}
      />
    )
  }
  return children
}

export default function App() {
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
        <Route index element={<Inicio />} />
        <Route path="/productos" element={<Productos />} />
        <Route path="/productos/:id" element={<ProductoDetalle />} />
        <Route path="/movimientos" element={<Movimientos />} />
        <Route path="/compras" element={<Compras />} />
        <Route path="/compras/:id" element={<CompraDetalle />} />
        <Route path="/organizacion" element={<Organizacion />} />
        <Route path="/perfil" element={<Perfil />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
