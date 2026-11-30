# StockSys WebApp (SPA móvil)

Carpeta reservada para la **PWA React + Vite** de la Etapa 3 del plan
(`StocksysWebApp.md`). No se crea todavía: la Etapa 1 es solo backend.

## Decisión de Etapa 0

- La SPA vive en este `webapp/`, dentro del mismo repo Django, y no en un repo aparte.
- Consume la API móvil en `/api/mobile/` con `Authorization: Token <token>`.
- El backend no sirve esta carpeta; se publica por separado (Vercel) y se apunta con
  la variable de entorno `VITE_API_URL` a la URL HTTPS de PythonAnywhere.

## Contrato ya disponible (Etapa 1)

| Método | Ruta | Auth |
|---|---|---|
| POST | `/api/mobile/auth/token/` | público — `{username, password}` → `{token, usuario}` |
| POST | `/api/mobile/auth/invitado/` | público — `{clave}` → `{token, usuario, expira_en}` |
| GET | `/api/mobile/me/` | token — `{nombre, rol, empresa, empresa_id, es_invitado}` |

CORS ya permite `http://localhost:5173` por defecto; al publicar, agregar el dominio
nuevo a `DJANGO_CORS_ALLOWED_ORIGINS`.

## Comandos previstos (Etapa 3)

```bash
npm install
npm run dev     # http://localhost:5173
npm run build
```
