import { Outlet } from 'react-router-dom'

import NavegacionInferior from './NavegacionInferior.jsx'

export default function AppShell() {
  return (
    <div className="app">
      <main className="app-contenido" id="contenido">
        <Outlet />
      </main>
      <NavegacionInferior />
    </div>
  )
}
