# StockSys WebApp — plan para la app móvil conectada por API

> **Documento vivo** · 30/11/2026 · Estado: propuesta, sin implementar.
> Sirve para dos cosas: (1) presentar/vender el producto, y (2) ejecutarlo por etapas.
> Cada etapa tiene un **prompt listo para copiar** si se la querés delegar a una IA, o una
> lista de pasos si la querés escribir vos. No hace falta seguirlas todas: la Etapa 3 ya
> entrega una webapp vendible.

---

## 1. Resumen ejecutivo (el pitch)

**StockSys WebApp** es la misma operación de StockSys, pero en el bolsillo. El gerente
abre la app desde el celular (sin descargar nada de una tienda), ve el estado del negocio
en 3 segundos y registra entradas, salidas y ajustes de stock donde está parado: en el
depósito, en la tienda o de camino.

Frases que podés usar:

- *"Tu stock, en el bolsillo"*.
- *"Lo que hoy hacés sentado frente a la computadora, ahora lo hacés al lado del estante"*.
- *"Sin planillas, sin apps nativas, sin instalación: se abre desde el navegador y se actualiza sola"*.
- *"Un solo backend para la tienda web, el panel y la app del equipo"*.

**Demo de 3 minutos para mostrarla:** abrir desde el celular → ícono en pantalla →
login → pantalla de bienvenida con KPIs y alertas → buscar un producto → tocar `+1` →
ver el movimiento en el historial. Eso solo ya vende la Etapa 4 completa.

### Diferenciales

| Diferencial | Por qué importa |
|---|---|
| Misma empresa, mismos datos | No hay segunda base ni sincronización de por medio |
| Roles reales | El empleado consulta; el administrador modifica. Bloqueado en servidor |
| Multi-empresa | Cada cliente ve solo lo suyo, derivado del usuario, no de la URL |
| PWA, no app nativa | Sin App Store, sin aprobación, actualizaciones centralizadas |
| Backend ya existente | No se reescribe el core; se agrega una capa API sobre lo que ya funciona |

---

## 2. Inventario: qué existe hoy

| Capa | Estado | Archivo / dato |
|---|---|---|
| Panel Django | Listo, responsive, con sidebar, gráficos y permisos | `inventory/templates/inventory/`, `inventory/views.py` |
| Lógica de gráficos SVG | Lista y reutilizable desde la API | `inventory/charts.py`: `serie_movimientos()`, `donut_estados()`, `barras_categoria()` |
| Roles | `ADMIN` / `EMPLEADO` (default `EMPLEADO`); invitado = EMPLEADO + flag de sesión | `inventory/models.py`, `inventory/decorators.py` |
| API pública | 5 endpoints, `AllowAny`, sin login | `inventory/api.py`, `inventory/urls.py` |
| CORS | Ya permite `https://tienditaweb.vercel.app` | `core/settings.py`, variable `DJANGO_CORS_ALLOWED_ORIGINS` |
| Frontend React | Existe en Vercel, consume la API pública de la tienda | Proyecto separado |
| Tests | 145 pasando | `inventory/tests.py`, `inventory/tests_mobile.py`, `inventory/tests_mobile_lectura.py` |
| Deploy | PythonAnywhere, rama `feature/pythonanywhere-deploy` | venv `~/.virtualenvs/stocksys-env` |

### La API pública actual (NO tocar)

| Método | Ruta | Uso |
|---|---|---|
| GET | `/api/empresas/<empresa_pk>/productos/` | Catálogo de la tienda |
| GET | `/api/empresas/<empresa_pk>/productos/<pk>/` | Detalle público |
| GET | `/api/empresas/<empresa_pk>/categorias/` | Categorías públicas |
| POST | `/api/empresas/<empresa_pk>/ordenes/` | Checkout |
| GET | `/api/ordenes/<uuid:pk>/` | Estado de orden |

`ProductoPublicoSerializer` devuelve `id, nombre, descripcion, categoria, precio_venta,
atributos, imagenes, disponible`. **No devuelve stock numérico**, ni movimientos, ni
KPIs, ni categorías/atributos completos. Y es `AllowAny`: no sirve para operación interna.

> Regla de oro: **la API pública queda intacta**. Todo lo nuevo va en `/api/mobile/`
> en un archivo nuevo (`inventory/api_mobile.py`). Así el ecommerce de Vercel no se rompe.

---

## 3. Brechas a cubrir

1. **Autenticación**: hoy no hay. Hay que poder identificar usuario, empresa y rol.
2. **Datos operativos**: falta stock numérico, movimientos, dashboard y reportes.
3. **Permisos en API**: las mutaciones hoy viven en vistas HTML con CSRF; la API no las conoce.
4. **Aislamiento por empresa**: la API pública recibe `empresa_pk` en la URL. En la API
   móvil la empresa **se deriva del usuario logueado**, nunca del parámetro.
5. **CORS**: si la app se publica en otro dominio Vercel, agregarlo a la variable de entorno.
6. **CLI de deploy**: agregar `rest_framework.authtoken` implica una migration nueva.

---

## 4. Decisión de arquitectura

```
Celular (PWA React en Vercel)
        │  HTTPS + header Authorization: Token <token>
        ▼
Django 6 / DRF en PythonAnywhere  ── /api/mobile/*  (NUEVO, autenticado)
        │
        ├── modelos existentes (sin cambios)
        ├── inventory/charts.py (reutilizado para los gráficos del dashboard)
        └── /api/*  (API pública actual, intacta, para la tienda React)
```

### Decisiones tomadas

- **Token de DRF** (`rest_framework.authtoken`, ya viene con DRF: cero dependencias nuevas).
  Alternativa si se prefiere JWT: `djangorestframework-simplejwt` (agrega dependencia).
- **Sin app nativa**. PWA instalable con `manifest.webmanifest` + service worker.
- **Sin sincronización offline de escrituras** en la v1. Se descarta para no complicar.
- **Sin escáner de barras en la v1** (se evalúa como extra en la Etapa 5).
- **Un solo repositorio Django** para backend; la SPA puede vivir en repo aparte o en
  `webapp/` dentro del mismo proyecto (decidir en la Etapa 0).

---

## 5. Contrato de API objetivo (`/api/mobile/`)

### Autenticación y permisos

- `DEFAULT_PERMISSION_CLASSES` global sigue `AllowAny` para no romper la API pública.
- Cada vista nueva declara explícitamente:
  - `IsAuthenticated` → lectura.
  - `IsAuthenticated + EsAdmin` → escritura y reportes.
- `EsAdmin` verifica `request.user.perfil.rol == 'ADMIN'` **y** que no sea invitado
  (reutilizar `inventory.decorators.es_admin`).
- Toda consulta filtra por `request.user.perfil.empresa`. Ningún endpoint móvil acepta
  `empresa_pk` del cliente.

### Endpoints

| Método | Ruta | Rol | Propósito |
|---|---|---|---|
| POST | `/api/mobile/auth/token/` | público | Usuario + contraseña → token |
| POST | `/api/mobile/auth/invitado/` | público | Clave de invitado → token (opcional) |
| GET | `/api/mobile/me/` | cualquiera | `{nombre, rol, empresa, modulos, es_invitado}` |
| GET | `/api/mobile/dashboard/` | cualquiera | KPIs + 4 series + donut + barras |
| GET | `/api/mobile/productos/` | cualquiera | Lista paginada y filtrable |
| GET | `/api/mobile/productos/<pk>/` | cualquiera | Ficha + últimos 5 movimientos |
| GET | `/api/mobile/movimientos/` | cualquiera | Historial paginado y filtrable |
| GET | `/api/mobile/categorias/` | cualquiera | Categorías con cantidad de productos |
| GET | `/api/mobile/atributos/` | cualquiera | Atributos con opciones |
| GET | `/api/mobile/compras/` | cualquiera | Compras de la tienda, paginadas y filtrables |
| GET | `/api/mobile/compras/<uuid>/` | cualquiera | Detalle con ítems y acciones disponibles |
| POST | `/api/mobile/compras/<uuid>/estado/` | ADMIN | Marcar pagada o enviada |
| POST | `/api/mobile/compras/<uuid>/cancelar/` | ADMIN | Cancelar reponiendo stock ahora o después |
| POST | `/api/mobile/compras/<uuid>/reponer/` | ADMIN | Reponer el stock de una compra cancelada |
| GET | `/api/mobile/reportes/` | ADMIN | KPIs del período elegido |
| POST | `/api/mobile/productos/` | ADMIN | Alta de producto |
| PATCH | `/api/mobile/productos/<pk>/` | ADMIN | Edición de producto |
| POST | `/api/mobile/movimientos/` | ADMIN | Registrar entrada/salida/ajuste |
| POST | `/api/mobile/stock-rapido/` | ADMIN | `{producto, accion: "vender"|"reponer"}` |
| POST/PATCH/DELETE | `/api/mobile/categorias/...`, `/api/mobile/atributos/...` | ADMIN | Organización (Etapa 4) |
| GET | `/api/mobile/turnos/dashboard/` | staff | KPIs, agenda de hoy y próximos turnos |
| GET/POST | `/api/mobile/turnos/` | staff | Listado / alta de turno (con cliente nuevo opcional) |
| GET | `/api/mobile/turnos/<pk>/` | staff | Detalle con pagos y acciones de estado |
| POST | `/api/mobile/turnos/<pk>/estado/` | staff | Cambiar estado respetando transiciones |
| POST | `/api/mobile/turnos/<pk>/pagos/` | staff | Registrar pago confirmado |
| GET | `/api/mobile/turnos/clientes/` | staff | Buscar/listar clientes; alta solo ADMIN |
| PATCH | `/api/mobile/turnos/clientes/<pk>/` | ADMIN | Editar cliente |
| GET | `/api/mobile/turnos/profesionales/` | staff | Listar activos (`?todos=1` incluye inactivos); alta solo ADMIN |
| PATCH | `/api/mobile/turnos/profesionales/<pk>/` | ADMIN | Editar profesional y servicios asignados |
| GET | `/api/mobile/turnos/servicios/` | staff | Listar activos (`?todos=1` incluye inactivos); alta solo ADMIN |
| PATCH | `/api/mobile/turnos/servicios/<pk>/` | ADMIN | Editar servicio |
| GET | `/api/mobile/turnos/rubros/` | staff | Listar rubros; alta solo ADMIN |
| PATCH | `/api/mobile/turnos/rubros/<pk>/` | ADMIN | Editar rubro |

### Ejemplos

`GET /api/mobile/dashboard/`

```json
{
  "kpis": {"total_productos": 42, "en_stock": 30, "stock_bajo": 8, "sin_stock": 4},
  "series": {
    "semana": {"labels": ["24/11", "..."], "entradas": [...], "salidas": [...], "linea_entradas": "24,120 ...", "max": 30},
    "mes":     { "...": "..." },
    "trimestre": { "...": "..." },
    "semestre":  { "...": "..." }
  },
  "donut": {"total": 42, "segmentos": [{"etiqueta": "OK", "valor": 30, "color": "#10b981"}, "..."]},
  "barras": {"barras": [{"nombre": "Bebidas", "total": 120, "x": 12, "y": 40, "h": 70}], "max": 120},
  "alerta": {"sin_stock": 4, "stock_bajo": 8},
  "actividad_reciente": [{"producto": "Cafetera", "tipo": "IN", "cantidad": 7, "fecha": "2026-11-30T10:15:00Z"}]
}
```

> Las series se generan con `inventory/charts.py`. El frontend dibuja las mismas
> coordenadas en SVG: **no hace falta librería de gráficos**.

`GET /api/mobile/productos/?q=cafe&estado=bajo&categoria=3&opcion=5&page=1`

```json
{
  "count": 1, "next": null, "previous": null,
  "results": [{
    "id": 7, "nombre": "Cafetera", "codigo_barras": "7790001",
    "categoria": "Electrodomésticos", "atributos": {"Marca": ["Peabody"], "Color": ["Negro"]},
    "stock_actual": 2, "stock_minimo": 5, "estado": "bajo",
    "precio_venta": "25000.00", "imagen": "https://..."
  }]
}
```

`POST /api/mobile/movimientos/`

```json
{ "producto": 7, "tipo": "IN", "cantidad": 5, "motivo": "Reposición" }
```

Respuesta `201`:

```json
{"id": 91, "producto": 7, "producto_nombre": "Cafetera", "tipo": "IN",
 "cantidad": 5, "motivo": "Reposición", "fecha": "2026-11-30T10:15:00Z",
 "stock_actual": 7}
```

> ⚠️ **Regla crítica**: `MovimientoStock.save()` ya actualiza `Producto.stock_actual`
> automáticamente (`inventory/models.py`). El endpoint solo crea el movimiento y devuelve
> el stock resultante con `refresh_from_db()`. **Nunca volver a sumar/restar a mano**.

### Formato de error

```json
{"detail": "No tenés permiso para realizar esta acción."}
```

Errores de validación: `{"campo": ["mensaje"]}` con HTTP 400. Sin permiso: 403.
Sin token: 401. Recurso de otra empresa: 404 (no 403, para no filtrar existencia).

---

## 6. UX mobile (pantallas)

Navegación inferior fija (`bottom nav`) con 5 destinos: **Inicio · Productos ·
Movimientos · Organización · Perfil**. Botones de toque ≥ 44 px, `safe-area-inset`,
modo oscuro, esqueletos de carga y estados de error con reintento.

| # | Pantalla | Contenido clave |
|---|---|---|
| 1 | Login | Usuario/contraseña; link opcional a clave de invitado |
| 2 | Inicio | Saludo, KPIs, alerta de reposición, gráfico con tabs de rango, actividad reciente |
| 3 | Productos | Buscador, chips de categoría/estado/atributos, lista con estado de stock, paginación |
| 4 | Ficha de producto | Datos, atributos, imagen, últimos movimientos, botones `−1` / `+1` (solo ADMIN) |
| 5 | Movimientos | Filtros por tipo/fecha/producto, lista con signo y color |
| 6 | Nuevo movimiento | Tipo, cantidad, motivo; validación en cliente y servidor |
| 7 | Organización | Pestañas Categorías / Atributos, altas y edición (ADMIN) |
| 8 | Perfil | Empresa, rol, cerrar sesión |

**No objectives de la v1**: offline con escrituras diferidas, notificaciones push,
escáner nativo, login biométrico, multilingüe.

En el mobile, **Movimientos y Compras comparten dos tabs** dentro del historial. El
detalle de compra permite avanzar el estado y cancelar con reposición de stock
inmediata o diferida, siempre solo para el administrador.

---

## 7. Etapas

> Tip: ejecutá en orden. Cada etapa deja el proyecto funcionando, así que se puede
> mostrar al cliente después de cualquiera de ellas.

### Etapa 0 — Contrato y decisiones (30 min)

**Objetivo**: cerrar nombre de dominio, repo de la SPA y alcance de la primera entrega.

**Entregables**: este `.md` revisado; dominio elegido (ej. `stocksysapp.vercel.app`);
decisión: consulta sola o consulta + administración.

**Checklist**
- [x] Definir si la SPA va en repo propio o en `webapp/` del repo actual. → `webapp/` en el repo Django (30/11/2026).
- [ ] Definir si se cotiza Etapa 1-3 (consulta) o 1-4 (operación completa).
- [ ] Agregar el dominio a `DJANGO_CORS_ALLOWED_ORIGINS` en PA.

---

### Etapa 1 — Autenticación y permisos (~3-5 h)

**Objetivo**: poder loguearse desde la app y saber quién es el usuario.

**Entregables**
- `rest_framework.authtoken` en `INSTALLED_APPS` + `python manage.py migrate`.
- `inventory/permissions.py` con `EsAdmin`.
- `inventory/api_mobile.py` con `auth/token`, `me`, `auth/invitado` (opcional).
- Rutas en `inventory/urls.py` bajo `/api/mobile/` (sin tocar las 5 rutas públicas).
- Tests con `APIClient`: login correcto, password incorrecto, empleado vs admin, invitado.

**Criterios de aceptación**
- `POST /api/mobile/auth/token/` devuelve token para un usuario con perfil.
- `GET /api/mobile/me/` sin token → 401; con token → datos correctos.
- Un invitado nunca devuelve `rol: ADMIN`.
- `manage.py test inventory` sigue en verde.

**Prompt para delegar**

> En `C:\Proyectos\StockSys` (Django 6 + DRF), agregá una capa de autenticación para una
> futura app móvil **sin modificar** `inventory/api.py`, `inventory/serializers.py` ni las
> rutas públicas existentes. Creá `inventory/api_mobile.py` con:
> `POST /api/mobile/auth/token/` (DRF `ObtainAuthToken`, built-in `authtoken`) y
> `GET /api/mobile/me/` que devuelva `{nombre, rol, empresa, es_invitado}` derivado de
> `request.user.perfil`. Creá `inventory/permissions.py` con `EsAdmin` que verifique
> `perfil.rol == 'ADMIN'` y que no sea invitado (`inventory.decorators.es_admin`).
> Registrá las rutas en `urls.py` bajo `/api/mobile/`. Agregá `rest_framework.authtoken`
> a `INSTALLED_APPS` y tests con `APIClient` para: token válido, credenciales inválidas,
> 401 sin token, ADMIN vs EMPLEADO vs invitado. No agregues dependencias nuevas. No
> cambies modelos de negocio. Corré `manage.py check` y `manage.py test inventory`.

**Verificación**: `python manage.py check && python manage.py test inventory`.

---

### Etapa 2 — Endpoints de lectura (~4-6 h)

**Objetivo**: que la app pueda mostrar todo lo que muestra el panel.

**Entregables**
- `dashboard`, `productos`, `productos/<pk>`, `movimientos`, `categorias`, `atributos`.
- Serializers nuevos en `inventory/serializers_mobile.py` (no tocar los existentes).
- Filtros equivalentes a `producto_lista` (OR dentro de un atributo, AND entre atributos).
- Paginación de 20 ítems. Series desde `inventory/charts.py`.
- Tests: filtros, paginación, aislamiento por empresa, invitado puede leer.

**Criterios de aceptación**
- El dashboard devuelve las 4 series + donut + barras con la misma forma que `charts.py`.
- `?opcion=<dos opciones del mismo atributo>` devuelve ambos productos.
- Un usuario de la empresa A nunca ve datos de la B (filtrar por `perfil.empresa`).
- Empleado e invitado pueden leer; ninguno ve datos de otra empresa.

**Prompt para delegar**

> Siguiendo el contrato de `StocksysWebApp.md`, implementá en `inventory/api_mobile.py` los
> endpoints de **solo lectura**: `GET /api/mobile/dashboard/`, `/productos/`,
> `/productos/<pk>/`, `/movimientos/`, `/categorias/`, `/atributos/`. Todos con
> `IsAuthenticated`. La empresa se toma **siempre** de `request.user.perfil.empresa`.
> Reutilizá `inventory/charts.py` (`serie_movimientos`, `donut_estados`,
> `barras_categoria`) para el dashboard. Creá `inventory/serializers_mobile.py` para no
> tocar los serializers públicos. En productos incluí `stock_actual`, `stock_minimo`,
> `estado` calculado (`en`/`bajo`/`sin`), atributos agrupados y atributos de filtro con
> OR dentro del mismo atributo y AND entre atributos distintos. Paginá de a 20. Agregá
> tests con `APIClient` para filtros, paginación y aislamiento multi-empresa. No modifiques
> la API pública ni los modelos. Corré los tests.

**Verificación**: `python manage.py test inventory` + `curl` con token contra todos los endpoints.

---

### Etapa 3 — SPA móvil + PWA (~1,5-2 días) → **entregable vendible**

**Objetivo**: app instalable en el celular, conectada a la API, modo consulta.

**Entregables**
- Proyecto React + Vite (o el stack que ya uses en la tienda) en `webapp/` o repo aparte.
- Cliente API con interceptor que agrega `Authorization: Token`.
- Pantallas 1-5 y 8 del listado de UX (sin escrituras).
- `manifest.webmanifest`, service worker (App Shell + cache de lectura), iconos 192/512.
- Variables de entorno: `VITE_API_URL`.
- README con `npm install`, `npm run dev`, `npm run build`.

**Criterios de aceptación**
- `npm run build` sin errores.
- Se instala desde Chrome/Android con "Agregar a pantalla de inicio".
- Login → Inicio → Productos → Ficha → Movimientos funciona en celular real.
- Sin token, cualquier ruta privada redirige al login.
- Modo oscuro y `safe-area` correctos.

**Prompt para delegar**

> Creá una PWA móvil React + Vite que consuma la API de `StocksysWebApp.md` (Etapas 1-2).
> Base URL configurable con `VITE_API_URL`. Cliente `fetch`/Axios con interceptor que
> envíe `Authorization: Token <token>` guardado en `localStorage`. Pantallas: Login,
> Inicio (KPIs + alerta + gráfico SVG con tabs 7d/30d/12sem/6mes, reutilizando las
> coordenadas `linea_entradas`/`linea_salidas` que devuelve la API), Productos con
> buscador y filtros, Ficha de producto, Movimientos con filtros y paginación, y Perfil.
> Navegación inferior fija, touch targets de 44px, `safe-area-inset`, modo oscuro,
> estados de carga/error/reintento. Agregá `manifest.webmanifest`, service worker con
> App Shell y cache de respuestas GET, e iconos 192/512 generados en SVG→PNG. Solo lectura:
> **no incluyas botones de escritura todavía**. Incluí README con comandos y variables.

**Verificación**: build + prueba real en celular + Lighthouse PWA ≥ 90.

---

### Etapa 3.5 — Compras de la tienda (~1,5-2 días)

**Objetivo**: que el administrador vea y controle los pedidos que la tienda genera
con su código, sin depender de `/admin/`.

**Entregables**
- Panel `/compras/`: listado con código corto, cliente, ítems, total y estado;
  filtros por estado, fecha y búsqueda por código/cliente/email.
- Detalle `/compras/<uuid>/`: ítems, total, cliente, envío, movimientos de stock
  asociados y auditoría.
- Estados `PENDIENTE → PAGADA → ENVIADA`; cancelación desde cualquier estado no
  cancelado con dos opciones: reponer stock ahora o dejar la reposición pendiente
  para cuando vuelva el pedido.
- Campos de auditoría en `Orden` (quién/cuándo cambió el estado y quién/cuándo
  repuso el stock) con migración `0007`.
- API móvil: `GET /compras/`, `GET /compras/<uuid>/`, `POST .../estado/`,
  `POST .../cancelar/`, `POST .../reponer/`.
- Mobile: tabs **Movimientos / Compras**, tarjetas con estado y detalle con las
  mismas acciones, visibles solo para ADMIN.
- Reportes y gráficos excluyen las salidas de compras canceladas y las entradas
  de reposición, para no contar ventas ni compras inexistentes.

**Criterios de aceptación**
- Cancelar con reposición devuelve el stock exactamente una vez; repetir la acción
  no lo duplica.
- Cancelar sin reponer deja el stock igual y permite reponerlo después.
- EMPLEADO e invitado leen las compras; reciben 403 en todas las acciones.
- Una compra de otra empresa responde 404.
- Los reportes del período no incluyen ventas canceladas.

**Verificación**: `manage.py test inventory` (184 tests) + E2E de panel y mobile con
cancelación en los dos modos.

---

### Etapa 3.6 — Clientes de la tienda (~0,5 día)

**Objetivo**: que el administrador vea quién compra, sin abrir compra por compra.

**Entregables**
- Panel `/clientes/`: listado de compradores con contacto, cantidad de compras,
  total comprado, última compra y aviso de stock por reponer. Búsqueda por
  nombre, email o teléfono y paginación de 20.
- Detalle `/clientes/<id>/`: total gastado, compras, ticket promedio, primera y
  última compra, más el historial completo con acceso a cada compra.
- Los totales y conteos excluyen compras canceladas; el historial las muestra
  con su estado.
- Acceso al cliente desde la lista y el detalle de compras.

**Vocabulario**
- `Empresa` = la empresa que contrata StockSys (inquilino del SaaS).
- `Cliente` = el comprador de la tienda de esa empresa. Son entidades distintas.

**Criterios de aceptación**
- Solo se ven clientes de la empresa del usuario; el de otra empresa responde 404.
- EMPLEADO e invitado leen; no hay acciones de escritura.
- Totales y conteos no incluyen compras canceladas.

**Verificación**: `manage.py test inventory` (197 tests).

---

### Etapa 3.7 — Publicaciones para redes (~1 día)

**Objetivo**: que el administrador genere desde la ficha del producto una pieza
lista para Instagram o WhatsApp, sin Canva y sin salir del panel.

**Entregables**
- App `marketing` independiente, con **Pillow** (ya estaba en `requirements.txt`).
- `GET /marketing/productos/<pk>/`: vista previa con **Story 9:16** y **Feed 1:1**.
- `GET /marketing/productos/<pk>/imagen/?formato=story|feed`: JPEG generado al
  vuelo, sin guardarse en disco.
- Plantilla con nombre, precio en formato ARS, categoría y empresa; usa la
  primera foto del producto (archivo local o URL) con recorte centrado, y un
  placeholder si no hay foto.
- El generador prioriza **archivos subidos** sobre links externos y prueba
  todas las imágenes de la galería. En PythonAnywhere free el proxy bloquea los
  links externos, así que para marketing conviene subir la foto.
- `/media/` se sirve en producción con una ruta de Django, además del mapeo
  estático opcional de PA; así las fotos subidas se ven en panel, PWA y tiendita.
- Botones **Compartir** (Web Share API con archivo; descarga como fallback),
  **Descargar** y **Copiar texto**.
- Acción **"Compartir en redes"** en el detalle del producto, solo para ADMIN.
- En la PWA, sección **"Publicación para redes"** en la ficha del producto (solo
  ADMIN) con botones **Compartir story** y **Compartir feed**; usa
  `GET /api/mobile/productos/<pk>/publicacion/?formato=story|feed` con token.
- 21 tests: permisos web y móviles, aislamiento por empresa, tamaños de salida,
  producto sin foto, imagen corrupta, nombre largo y que generar no modifique
  el producto.

**Criterios de aceptación**
- El empleado no ve la acción y, si entra por URL, vuelve al dashboard.
- Un producto de otra empresa responde 404.
- Generar no modifica stock, precios ni imágenes.
- Story 1080×1920 y feed 1080×1080, JPEG válido.
- Compartir abre el menú del sistema en el celular; si el navegador no soporta
  archivos, descarga la imagen.

**Fuera de alcance (fases siguientes)**
- Publicación automática con la API de Meta: requiere cuenta Business, app de
  Meta, tokens por empresa, imagen pública y revisión. No es un botón.
- Logo, teléfono e Instagram de la empresa (hoy `Empresa` no los tiene).
- Etiqueta de oferta (no existe precio anterior) y edición del texto.
- Botón de compartir para clientes en la tiendita (otro proyecto).

**Verificación**: `manage.py test inventory marketing` (220 tests) + E2E de panel
y PWA con generación, compartir y permisos.

---

### Etapa 3.8 — Módulo Turnos (MVP)

**Objetivo**: sumar un módulo de turnos reutilizable, separado del e-commerce y
aislado por empresa, para clientes de estética, kinesiología, masajes, etc.

**Entregables**
- App Django `turnos` independiente de `inventory`; solo depende de `Empresa`.
- Modelos: `Cliente`, `Profesional`, `Rubro`, `Servicio`,
  `ProfesionalServicio`, `Turno` y `Pago`.
- `turnos.Cliente` con **número por empresa** (`01`, `02`, …), único por
  empresa; el `id` interno queda para las relaciones.
- Admin de Django con aislamiento multi-empresa: cada usuario ve y edita solo
  su empresa; los superusuarios ven todo.
- Reglas: sin superposición por profesional, profesional habilitado para el
  servicio, precio y fin como snapshot, estados y auditoría.
- Pagos: seña, saldo, pago total y reembolso; saldo calculado, no guardado.
- Comando `seed_turnos --empresa <id> --demo` para cargar datos de prueba.
- 31 tests: numeración, validaciones, pagos, transiciones y admin.

**Criterios de aceptación**
- Dos empresas pueden tener el cliente `01` sin mezclarse.
- No se aceptan turnos superpuestos para el mismo profesional; los cancelados
  y ausentes liberan el horario.
- Un turno de otra empresa responde error de validación.
- Cambiar el precio del servicio no altera turnos anteriores.
- Un usuario de una empresa no ve clientes ni turnos de otra en el admin.

**Fuera de alcance (siguiente fase)**
- Panel propio de turnos: agenda, formularios y detalle.
- Horarios, ausencias, atenciones, obras sociales y sucursales.
- Reserva pública del cliente, recordatorios y PWA de turnos.

**Verificación**: `manage.py test inventory marketing turnos` (251 tests) +
revisión del admin con datos de `seed_turnos`.

**Modularidad (siguiente diseño)**: para ofrecer “e-commerce”, “turnos” o ambos
según el cliente, `Empresa` debería tener módulos habilitados (por ejemplo
`usa_inventario` y `usa_turnos`, o un M2M de módulos). El sidebar y las rutas
del panel se muestran/ocultan según esos flags, y el alta del cliente se hace
desde el admin de Django: crear `Empresa`, asignar módulos, crear su usuario
ADMIN y correr el seed correspondiente. La base sigue siendo compartida; una
base física por cliente solo si se exige aislamiento legal, desplegando otra
instancia con el mismo código.

---

### Etapa 3.9 — Módulos por empresa y panel de Turnos

**Objetivo**: que una empresa de turnos vea un panel distinto al de stock y no
pueda entrar al módulo que no contrató.

**Entregables**
- `Empresa.usa_inventario` (default `True`) y `Empresa.usa_turnos` (default
  `False`), editables desde el admin (migración `inventory.0008`).
- Registro `core/modulos.py` con nombre, descripción, dashboard y prefijos de
  URL de cada módulo.
- Middleware que responde 404 si la empresa entra por URL a un módulo apagado.
- Context processor y sidebar condicional: Stock y Turnos no se mezclan.
- `/dashboard/` deriva al dashboard del módulo:
  - solo Stock → dashboard de stock;
  - solo Turnos → `/turnos/`;
  - ambos → pantalla para elegir módulo.
- Panel de Turnos: dashboard con KPIs y agenda del día, agenda por fecha y
  profesional, listado con filtros, alta de turno, detalle con estados y pagos.
- CRUD de clientes, profesionales (con servicios habilitados), servicios y
  rubros desde el panel, solo para ADMIN. El admin de Django queda para el
  dueño del SaaS (empresas y onboarding), no para el cliente.
- Alta rápida de cliente desde el formulario de turno: si la persona llega sin
  estar cargada, se completan nombre, apellido, DNI y teléfono y el cliente se
  crea junto con el turno, en un solo paso.
- Comprobante de turno **A5 en PDF**, descargable desde el detalle: empresa,
  número, estado, creado/emitido, cliente, profesional, servicio, horario de
  atención, precio, pagado, saldo y observaciones. No es comprobante fiscal.
- Precios con separador de miles (`1.250.000,50`) en turno, servicio y pago;
  el servidor los interpreta con el mismo parser que usa stock.
- 62 tests de turnos (282 en total) y E2E de panel con una empresa solo-turnos.

**Criterios de aceptación**
- Una empresa solo-turnos no ve Productos, Compras ni Clientes de la tienda.
- `/productos/` responde 404 para esa empresa, aunque se entre por URL.
- El dashboard muestra turnos de hoy, ingresos, próximos turnos y ausentes.
- Se puede crear un turno, confirmarlo y registrar una seña desde el panel.
- Un ADMIN puede crear clientes, profesionales, servicios y rubros sin entrar
  al admin de Django; un EMPLEADO no ve esas opciones.
- Un cliente que llega sin estar cargado se crea en el mismo formulario del
  turno, sin salir de la pantalla.
- El detalle del turno permite descargar un comprobante PDF A5 con los datos
  del turno y los importes.
- Los precios aceptan `40000`, `40.000` o `40.000,50` y se muestran con puntos.
- Una empresa solo-stock sigue viendo el dashboard de siempre.

**Pendiente**
- Horarios, ausencias, atenciones y reserva pública.
- PWA de Turnos para profesionales (agenda propia del profesional).

---

### Etapa 4 — Escritura / administración (~2-3 días) → **producto completo**

**Objetivo**: el gerente opera desde el celular.

**Entregables**
- `POST /api/mobile/movimientos/`, `POST /api/mobile/stock-rapido/`,
- `POST /api/mobile/productos/`, `PATCH /api/mobile/productos/<pk>/`,
- CRUD de categorías y atributos, `GET /api/mobile/reportes/`.
- Botones `−1` / `+1` y formulario de movimiento en la SPA, ocultos si `rol != ADMIN`.
- Tests de permisos: EMPLEADO e invitado reciben 403.

**Criterios de aceptación**
- Registrar una entrada incrementa el stock **una sola vez** (ver regla de `save()`).
- Registrar una salida sin stock suficiente devuelve 400 y no crea movimiento.
- EMPLEADO e invitado: 403 en todo endpoint de escritura.
- Los reportes del celular coinciden con `/reportes/` del panel para el mismo período.
- Cada movimiento queda con `usuario` = usuario autenticado.

**Prompt para delegar**

> Implementá la Etapa 4 de `StocksysWebApp.md`: endpoints de escritura bajo `/api/mobile/`
> con permiso `IsAuthenticated + EsAdmin` (`POST /movimientos/`, `POST /stock-rapido/`,
> `POST /productos/`, `PATCH /productos/<pk>/`, CRUD de categorías/atributos) y
> `GET /reportes/`. **Recordatorio crítico**: `MovimientoStock.save()` ya actualiza
> `Producto.stock_actual`; el endpoint solo crea el movimiento y devuelve el stock
> resultante con `refresh_from_db()`. Validá `cantidad > 0` y stock suficiente para
> salidas dentro de `transaction.atomic()`. Asigná `usuario=request.user`. La empresa
> siempre desde `request.user.perfil.empresa`. En la SPA agregá los botones `−1`/`+1`,
> el formulario de movimiento y las pantallas de organización, ocultos para no-ADMIN.
> Agregá tests de 403 para EMPLEADO e invitado y de que el stock se actualiza una sola vez.
> Corré `manage.py test inventory` y el build de la SPA.

**Verificación**: tests + demo en celular (registrar movimiento y verlo en el panel web).

---

### Etapa 5 — Extras opcionales (1-2 días, cotizar aparte)

- **Escáner de códigos de barras** con `BarcodeDetector` (Chrome/Android) o librería JS.
- **Offline de lectura** ampliado (últimos N productos cacheados, indicador "sin conexión").
- **Login con clave de invitado** en la app (`/api/mobile/auth/invitado/`).
- **Notificaciones push** de stock bajo (requiere servicio push; más complejo, cotizar separado).
- **Biometría** (WebAuthn) para no escribir la contraseña en el celular.

---

## 8. Pruebas

| Nivel | Qué probar |
|---|---|
| Backend | `python manage.py test inventory` (los 145 actuales + nuevos) |
| API | `APIClient`: 401/403/404, multi-empresa, regla de stock, filtros de atributos |
| Frontend | `npm run build` sin errores; rutas privadas redirigen al login |
| PWA | Instalación real en Android, Lighthouse ≥ 90, offline muestra App Shell |
| Manual | Mismo movimiento desde app y desde panel → stock coherente en ambos |

---

## 9. Deploy

**Backend (PythonAnywhere, una sola vez por cambios de settings/Apps):**
```bash
cd ~/stocksys
workon stocksys-env
git pull origin feature/pythonanywhere-deploy
pip install -r requirements.txt
python manage.py migrate          # authtoken (Etapa 1) + compras (Etapa 3.5)
python manage.py check
python manage.py collectstatic --noinput
```
Luego: pestaña **Web** → **Reload**. Agregar el dominio de la app a
`DJANGO_CORS_ALLOWED_ORIGINS` (variable de entorno en PA).

**Frontend:** build y deploy en Vercel; configurar `VITE_API_URL` con la URL HTTPS de PA.

---

## 10. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Romper la tienda React | API nueva en `/api/mobile/`; archivos nuevos; tests de regresión |
| Doble actualización de stock | No sumar a mano; confiar en `MovimientoStock.save()` |
| Fuga entre empresas | Empresa derivada del token, nunca de la URL; tests dedicados |
| CORS en otro dominio | Variable de entorno ya existente; agregar el dominio nuevo |
| Migración de authtoken en PA | Ejecutar `migrate` y `collectstatic` antes del Reload |
| Complejidad offline | Descartada de la v1; solo cache de lectura |
| Service worker "stale" | Estrategia network-first para API, cache-first para assets |

---

## 11. Estimación y cotización

| Entrega | Etapas | Esfuerzo | Qué podés mostrar |
|---|---|---|---|
| **Consulta** | 0-3 | 2-3 días | App instalable, KPIs, productos, movimientos, fichas |
| **Operación completa** | 0-4 | 5-7 días | Lo anterior + registrar movimientos y administrar catálogo |
| **Extras** | 5 | 1-2 días c/u | Escáner, offline ampliado, invitado, push |

La primera cotización recomendada es **Etapas 0-4**: es el punto en el que el cliente
puede reemplazar el uso del panel desde el celular y se ve el retorno claro.

---

## 12. Reglas para cualquier IA que trabaje en este plan

1. Leer este archivo antes de tocar código.
2. No modificar `inventory/api.py`, `inventory/serializers.py`, modelos ni la API pública.
3. Todo lo nuevo en `inventory/api_mobile.py` y `inventory/serializers_mobile.py`.
4. Empresa siempre desde `request.user.perfil.empresa`.
5. Escritura siempre con `EsAdmin`; lectura con `IsAuthenticated`.
6. `MovimientoStock.save()` ya mueve el stock: no duplicar la operación.
7. Sin dependencias nuevas salvo que se elija JWT explícitamente.
8. Correr `manage.py check` y `manage.py test inventory` al final de cada etapa.
9. Commits pequeños por etapa, con mensaje `feat(mobile): ...`.

---

## 13. Checklist de avance

- [ ] Etapa 0 — dominio y alcance definidos
- [x] Etapa 1 — autenticación, `me`, permisos, tests
- [x] Etapa 2 — endpoints de lectura + charts
- [x] Etapa 3 — SPA + PWA instalable (demo vendible) → verificada en Chrome (build, SW, offline, instalable); falta prueba en celular real
- [x] Etapa 3.5 — Compras de la tienda en panel y mobile, con cancelación y reposición de stock
- [x] Etapa 3.6 — Clientes de la tienda: listado y ficha con historial, solo lectura
- [x] Etapa 3.7 — Publicaciones para redes: story y feed desde el producto, con compartir nativo
- [x] Etapa 3.8 — Módulo Turnos (MVP): modelos, reglas, admin multi-empresa y pagos
- [x] Etapa 3.9 — Módulos por empresa: dashboard de Turnos separado del stock
- [x] Etapa 3.10 — PWA de Turnos: dashboard, agenda, listado y detalle según los módulos de la empresa
- [x] Etapa 3.11 — Cerrar sesión en toda la PWA y preferencias de avisos de turnos guardadas en el dispositivo
- [x] Etapa 3.12 — Botón “Descargar la app” con prompt de instalación PWA y ayuda para iPhone/escritorio
- [x] Etapa 3.13 — PWA de Turnos operativa: alta de turnos, estados, pagos y configuración de rubros, servicios, profesionales y clientes
- [x] Etapa 3.14 — Identidad visual: logos claro/oscuro en inicio y header, favicon e iconos PWA y panel web generados desde `logos/`
- [ ] Etapa 4 — escritura, reportes, botones de stock
- [ ] Etapa 5 — extras cotizados aparte
- [ ] Deploy backend + CORS + Vercel
- [ ] Demo de 3 minutos grabada para mostrar a clientes

---

## 14. Decisiones registradas

| Fecha | Decisión |
|---|---|
| 30/11/2026 | API móvil nueva en `/api/mobile/`; API pública intacta |
| 30/11/2026 | Autenticación con token DRF built-in (sin dependencias nuevas) |
| 30/11/2026 | PWA instalable, sin app nativa |
| 30/11/2026 | Sin offline de escrituras ni escáner en la v1 |
| 30/11/2026 | Empresa derivada del usuario, nunca pasada por URL |
| 30/11/2026 | SPA en `webapp/` del repo Django (repo único) |
| 30/11/2026 | Etapa 1 implementada: token DRF, login de invitado, `/me/` y `EsAdmin` |
| 30/11/2026 | Etapa 2 implementada: lectura en `/api/mobile/` reutilizando `charts.py` |
| 01/12/2026 | Etapa 3 implementada: PWA React + Vite en `webapp/`, service worker y offline de lectura |
| 03/12/2026 | Etapa 3.5: compras visibles/operables en panel y mobile; auditoría en `Orden` (migración `0007`) |
| 03/12/2026 | Cancelar una compra ofrece reponer el stock ahora o dejarlo pendiente para la devolución |
| 03/12/2026 | Reportes y series excluyen ventas canceladas y sus reposiciones |
| 03/12/2026 | `Empresa` es el inquilino del SaaS; `Cliente` es el comprador de su tienda |
| 03/12/2026 | Etapa 3.6: sección Clientes con listado y ficha; sin cuentas ni login de compradores |
| 06/12/2026 | Etapa 3.7: app `marketing`, generación con Pillow de story 9:16 y feed 1:1 |
| 06/12/2026 | Compartir con Web Share API (menú del celular); publicar en Instagram por API queda para después |
| 06/12/2026 | La PWA también comparte story/feed desde la ficha del producto (endpoint con token + EsAdmin) |
| 08/12/2026 | Módulo Turnos MVP: app separada, cliente con número por empresa y admin multi-empresa |
| 08/12/2026 | Próximo paso de modularidad: módulos habilitados por `Empresa` para mostrar panel de stock y/o turnos |
| 08/12/2026 | Etapa 3.9: `usa_inventario`/`usa_turnos`, middleware por módulo y panel de Turnos separado |
| 09/12/2026 | El ADMIN del cliente gestiona clientes, profesionales, servicios y rubros desde el panel; el admin de Django queda para el dueño del SaaS |
| 09/12/2026 | Alta rápida de cliente desde el formulario de turno para el flujo de mostrador |
| 09/12/2026 | Panel con selector de tema y paletas (clásica, rosa/naranja, azul/violeta), guardadas en el navegador |
| 09/12/2026 | Comprobante de turno en PDF A5 y precios con separador de miles reutilizando el parser de stock |
| 10/12/2026 | La PWA recibe los módulos en login/`me`, muestra Turnos a las empresas solo-turnos y oculta stock; API móvil de turnos solo lectura |
| 11/12/2026 | Cerrar sesión desde el encabezado de cualquier pantalla; preferencias de alarma de turnos (5/10/20/50 min) simuladas en `localStorage`, sin tocar la base |
| 11/12/2026 | Botón “Descargar la app”: usa `beforeinstallprompt` cuando existe y muestra instrucciones en iPhone o navegadores sin prompt |
| 12/12/2026 | API móvil de turnos con escritura: alta de turnos, transiciones de estado, pagos y CRUD de configuración; el ADMIN configura, el EMPLEADO opera turnos |
| 12/12/2026 | Logo de marca en inicio y header según tema claro/oscuro (PWA y panel web); favicon, apple-touch e iconos generados desde las imágenes de `logos/` |
