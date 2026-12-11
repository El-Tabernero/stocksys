import { useState } from 'react'

import { useInstalacion } from '../pwa/useInstalacion.js'
import Badge from './Badge.jsx'
import { IconoDescargar } from './Iconos.jsx'

const PASOS_IOS = [
  'Abrí esta página en Safari.',
  'Tocá el botón Compartir (el cuadrado con la flecha).',
  'Elegí “Agregar a pantalla de inicio”.',
  'Confirmá tocando “Agregar”.',
]

const PASOS_GENERALES = [
  'Abrí el menú del navegador (⋮ o ⋯).',
  'Elegí “Instalar aplicación” o “Agregar a pantalla de inicio”.',
  'Confirmá la instalación.',
]

function AyudaInstalacion({ esIOS, onCerrar }) {
  const pasos = esIOS ? PASOS_IOS : PASOS_GENERALES

  return (
    <div className="modal" role="presentation" onClick={onCerrar}>
      <div
        className="modal__caja"
        role="dialog"
        aria-modal="true"
        aria-labelledby="titulo-instalar"
        onClick={(evento) => evento.stopPropagation()}
      >
        <h2 className="modal__titulo" id="titulo-instalar">
          Instalar StockSys
        </h2>
        <p className="texto-suave texto-chico">
          {esIOS
            ? 'En iPhone o iPad la app se agrega desde Safari.'
            : 'La app se instala desde el mismo navegador, sin pasar por una tienda.'}
        </p>
        <ol className="modal__lista">
          {pasos.map((paso) => (
            <li key={paso}>{paso}</li>
          ))}
        </ol>
        <button
          type="button"
          className="boton boton--primario boton--bloque"
          onClick={onCerrar}
          autoFocus
        >
          Entendido
        </button>
      </div>
    </div>
  )
}

export default function BotonInstalar({
  bloque = false,
  variante = 'primario',
  mostrarAyudaSinPrompt = false,
  mensajeInstalada = true,
}) {
  const { puedeInstalar, instalada, esIOS, instalar } = useInstalacion()
  const [ayudaAbierta, setAyudaAbierta] = useState(false)
  const [mensaje, setMensaje] = useState(null)

  if (instalada) {
    if (!mensajeInstalada) return null
    return <Badge tono="verde">App instalada</Badge>
  }

  if (!puedeInstalar && !esIOS && !mostrarAyudaSinPrompt) return null

  const clases = [
    'boton',
    variante === 'secundario' ? 'boton--fantasma' : 'boton--primario',
  ]
  if (bloque) clases.push('boton--bloque')

  async function alTocar() {
    setMensaje(null)
    if (!puedeInstalar) {
      setAyudaAbierta(true)
      return
    }

    try {
      const resultado = await instalar()
      if (resultado === 'dismissed') {
        setMensaje(
          'La instalación quedó pendiente. Podés retomarla desde el menú del navegador.',
        )
      }
    } catch {
      setMensaje('No pudimos abrir la instalación. Probá desde el menú del navegador.')
    }
  }

  return (
    <>
      <button type="button" className={clases.join(' ')} onClick={alTocar}>
        <IconoDescargar width="18" height="18" />
        {puedeInstalar ? 'Descargar la app' : 'Cómo instalar la app'}
      </button>

      {mensaje ? (
        <p className="texto-suave texto-chico instalacion__mensaje">{mensaje}</p>
      ) : null}

      {ayudaAbierta ? (
        <AyudaInstalacion
          esIOS={esIOS}
          onCerrar={() => setAyudaAbierta(false)}
        />
      ) : null}
    </>
  )
}
