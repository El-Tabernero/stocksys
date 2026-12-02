import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react'

const CLAVE = 'stocksys.tema'
const TemaContext = createContext(null)

function prefiereOscuro() {
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

export function TemaProvider({ children }) {
  const [tema, setTema] = useState(() => localStorage.getItem(CLAVE) || 'system')
  const [sistemaOscuro, setSistemaOscuro] = useState(prefiereOscuro)

  useEffect(() => {
    const consulta = window.matchMedia('(prefers-color-scheme: dark)')
    const alCambiar = (evento) => setSistemaOscuro(evento.matches)
    consulta.addEventListener('change', alCambiar)
    return () => consulta.removeEventListener('change', alCambiar)
  }, [])

  const resuelto = tema === 'system' ? (sistemaOscuro ? 'dark' : 'light') : tema

  useEffect(() => {
    document.documentElement.dataset.theme = resuelto
    localStorage.setItem(CLAVE, tema)

    const meta = document.querySelector('meta[name="theme-color"]')
    if (meta) {
      meta.setAttribute('content', resuelto === 'dark' ? '#0b1220' : '#f4f7fb')
    }
  }, [resuelto, tema])

  const valor = useMemo(
    () => ({ tema, resuelto, setTema }),
    [tema, resuelto],
  )

  return <TemaContext.Provider value={valor}>{children}</TemaContext.Provider>
}

export function useTema() {
  const contexto = useContext(TemaContext)
  if (!contexto) throw new Error('useTema debe usarse dentro de <TemaProvider>')
  return contexto
}
