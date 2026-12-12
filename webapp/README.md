# StockSys WebApp (Etapa 3)

PWA móvil de **solo consulta** para StockSys. React 19 + Vite, sin framework de UI:
CSS propio, gráficos SVG con las coordenadas que ya calcula el backend.

> Plan completo: `../StocksysWebApp.md`. La app consume `/api/mobile/` de la Etapa 1-2.
> La API pública de la tienda y los modelos no se tocan.

## Requisitos

- Node 20.19+ (probado con Node 24)
- Backend StockSys corriendo con un usuario que tenga perfil de empresa
- CORS del backend permitiendo el origen de la app (`localhost:5173` y `localhost:4173`
  ya vienen por defecto)

## Puesta en marcha

```bash
cd webapp
npm install
cp .env.example .env      # en Windows: copy .env.example .env
npm run dev               # http://localhost:5173
```

`.env`:

```env
VITE_API_URL=http://127.0.0.1:8000
```

En producción, `VITE_API_URL` debe apuntar a la URL HTTPS de PythonAnywhere (sin barra
final).

## Scripts

| Comando | Qué hace |
|---|---|
| `npm run dev` | Servidor de desarrollo en `:5173` (sin service worker) |
| `npm run build` | Build de producción en `dist/` |
| `npm run preview` | Sirve `dist/` en `:4173` (con service worker, para probar PWA) |
| `npm run lint` | Oxlint |
| `npm run iconos` | Regenera los PNG desde `scripts/generar_iconos.py` (requiere Pillow) |

## Pantallas

| Ruta | Pantalla |
|---|---|
| `/login` | Usuario/contraseña y clave de invitado |
| `/` | Inicio: KPIs, alerta de reposición, gráfico 7d/30d/12sem/6mes, actividad |
| `/productos` | Buscador, filtros (estado, categoría, atributos), orden y paginación |
| `/productos/:id` | Ficha, imágenes, atributos, últimos 5 movimientos |
| `/movimientos` | Historial con filtros por tipo, producto y fechas |
| `/organizacion` | Categorías y atributos (solo lectura) |
| `/perfil` | Empresa, rol, tema y cerrar sesión |

Navegación inferior fija con 5 destinos, botones de 44 px, `safe-area-inset`,
modo claro/oscuro/sistema, esqueletos y errores con reintento.

## API utilizada

Todas las peticiones llevan `Authorization: Token <token>` (token guardado en
`localStorage`). La empresa la deriva el backend del token.

- `POST /api/mobile/auth/token/`
- `POST /api/mobile/auth/invitado/`
- `GET /api/mobile/me/`
- `GET /api/mobile/dashboard/`
- `GET /api/mobile/productos/` (y `/<pk>/`)
- `GET /api/mobile/movimientos/`
- `GET /api/mobile/categorias/`
- `GET /api/mobile/atributos/`

Si una respuesta es 401, el cliente borra la sesión y redirige al login.

## PWA

- `public/manifest.webmanifest` con iconos 192/512 y uno maskable.
- `public/sw.js`:
  - navegación: network-first con App Shell de respaldo;
  - estáticos: cache-first con revalidación;
  - API GET: network-first con caché separada por token (hash del `Authorization`),
    para que dos cuentas en el mismo celular no compartan datos.
- Al cerrar sesión se borran las cachés `stocksys-api*`.
- El service worker se registra solo en producción (`npm run build` + `preview` o
  deploy). En `npm run dev` no se registra para no cachear módulos de Vite.

Probar instalación:

```bash
npm run build
npm run preview
# Chrome/Android: abrir http://localhost:4173 y elegir "Instalar app"
```

Para Lighthouse, servir por HTTPS (Vercel) o `localhost` (considerado seguro).

## Logos e iconos

Los originales están en `../logos/` (versiones clara y oscura). El script
genera las copias para la PWA (`public/`), el favicon y los iconos de
instalación, y también los assets estáticos del panel web
(`../inventory/static/inventory/`):

```bash
..\venv\Scripts\python.exe scripts\generar_iconos.py
```

## Deploy (Vercel)

1. Subir el repo y configurar el proyecto con **Root Directory** `webapp`.
2. Build: `npm run build` · Output: `dist`.
3. Variable de entorno `VITE_API_URL=https://TUUSUARIO.pythonanywhere.com`.
4. Agregar el dominio de Vercel a `DJANGO_CORS_ALLOWED_ORIGINS` en PythonAnywhere.
5. `vercel.json` ya incluye rewrite SPA y headers para `sw.js` y assets.

## Alcance de esta etapa

- Solo lectura: no hay botones `−1`/`+1`, altas ni ediciones.
- Sin sincronización offline de escrituras.
- Sin escáner de códigos de barras.
- Organización muestra categorías/atributos; la edición llega en la Etapa 4.

## Estructura

```
webapp/
├── public/            manifest, service worker, iconos
├── scripts/           generación de iconos PNG
├── src/
│   ├── api/           cliente fetch + manejo de 401
│   ├── auth/          contexto de sesión
│   ├── components/    shell, nav, tarjetas, gráfico, estados
│   ├── hooks/         useApi (carga/error/reintento)
│   ├── pages/         Login, Inicio, Productos, Ficha, Movimientos, Organización, Perfil
│   ├── theme/         tema claro/oscuro/sistema
│   └── utils/         formato de dinero, fechas y estados
└── vercel.json
```
