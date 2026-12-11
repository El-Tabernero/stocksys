export default function Interruptor({
  activo,
  onChange,
  etiqueta,
  disabled = false,
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={activo}
      aria-label={etiqueta}
      disabled={disabled}
      className={`interruptor ${activo ? 'interruptor--activo' : ''}`}
      onClick={() => onChange(!activo)}
    >
      <span className="interruptor__bola" aria-hidden="true" />
    </button>
  )
}
