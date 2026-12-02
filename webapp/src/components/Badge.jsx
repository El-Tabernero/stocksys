export default function Badge({ tono = 'neutro', children }) {
  return <span className={`badge badge--${tono}`}>{children}</span>
}
