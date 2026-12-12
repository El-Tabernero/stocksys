import { useTema } from '../theme/TemaContext.jsx'

const LOGOS = {
  completo: {
    light: '/logos/stocksys-claro.jpg',
    dark: '/logos/stocksys-oscuro.jpg',
  },
  marca: {
    light: '/logos/marca-clara.png',
    dark: '/logos/marca-oscura.png',
  },
}

export default function Logo({
  variante = 'marca',
  className = '',
  alt = 'StockSys',
}) {
  const { resuelto } = useTema()
  const modo = resuelto === 'dark' ? 'dark' : 'light'

  return (
    <img
      className={className}
      src={LOGOS[variante][modo]}
      alt={alt}
      decoding="async"
    />
  )
}
