from django.urls import path
from . import api as api_views
from . import api_mobile
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('invitado/', views.invitado, name='invitado'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('dashboard/inventario/', views.dashboard_inventario, name='dashboard_inventario'),
    path('reportes/', views.reporte, name='reporte'),
    path('movimientos/', views.movimientos_lista, name='movimientos_lista'),
    path('compras/', views.compras_lista, name='compras_lista'),
    path('compras/<uuid:pk>/', views.compra_detalle, name='compra_detalle'),
    path('compras/<uuid:pk>/estado/', views.compra_estado, name='compra_estado'),
    path('compras/<uuid:pk>/cancelar/', views.compra_cancelar, name='compra_cancelar'),
    path('compras/<uuid:pk>/reponer/', views.compra_reponer, name='compra_reponer'),
    path('clientes/', views.clientes_lista, name='clientes_lista'),
    path('clientes/<int:pk>/', views.cliente_detalle, name='cliente_detalle'),
    path('acceso/invitado/', views.clave_invitado, name='clave_invitado'),
    path('dashboard/generar-clave-invitado/', views.generar_clave_invitado, name='generar_clave_invitado'),
    path('nosotros/', views.nosotros, name='nosotros'),
    path('productos/', views.producto_lista, name='producto_lista'),
    path('productos/agregar/', views.producto_agregar, name='producto_agregar'),
    path('productos/<int:pk>/', views.producto_detalle, name='producto_detalle'),
    path('productos/<int:pk>/editar/', views.producto_editar, name='producto_editar'),
    path('productos/<int:pk>/stock/', views.stock_movimiento, name='stock_movimiento'),
    path('productos/<int:pk>/stock-rapido/', views.stock_rapido, name='stock_rapido'),
    path('productos/<int:pk>/imagenes/agregar/', views.producto_imagen_agregar, name='producto_imagen_agregar'),
    path('productos/<int:pk>/imagenes/subir/', views.producto_imagen_subir, name='producto_imagen_subir'),
    path('productos/<int:pk>/imagenes/<int:imagen_id>/eliminar/', views.producto_imagen_eliminar, name='producto_imagen_eliminar'),
    path('categorias/', views.categoria_lista, name='categoria_lista'),
    path('categorias/agregar/', views.categoria_agregar, name='categoria_agregar'),
    path('categorias/<int:pk>/editar/', views.categoria_editar, name='categoria_editar'),
    path('categorias/<int:pk>/eliminar/', views.categoria_eliminar, name='categoria_eliminar'),
    path('atributos/', views.atributo_lista, name='atributo_lista'),
    path('atributos/agregar/', views.atributo_agregar, name='atributo_agregar'),
    path('atributos/<int:pk>/editar/', views.atributo_editar, name='atributo_editar'),
    path('atributos/<int:pk>/eliminar/', views.atributo_eliminar, name='atributo_eliminar'),
    path('api/empresas/<int:empresa_pk>/productos/', api_views.api_productos, name='api_productos'),
    path('api/empresas/<int:empresa_pk>/productos/<int:pk>/', api_views.api_producto_detalle, name='api_producto_detalle'),
    path('api/empresas/<int:empresa_pk>/categorias/', api_views.api_categorias, name='api_categorias'),
    path('api/empresas/<int:empresa_pk>/ordenes/', api_views.api_crear_orden, name='api_crear_orden'),
    path('api/ordenes/<uuid:pk>/', api_views.api_orden_detalle, name='api_orden_detalle'),

    # App móvil (Etapa 1: autenticación por token). La API pública de arriba
    # no se modifica; todo lo nuevo vive bajo /api/mobile/.
    path('api/mobile/auth/token/', api_mobile.MobileAuthTokenView.as_view(), name='mobile_auth_token'),
    path('api/mobile/auth/invitado/', api_mobile.MobileInvitadoTokenView.as_view(), name='mobile_auth_invitado'),
    path('api/mobile/me/', api_mobile.MeView.as_view(), name='mobile_me'),

    # Etapa 2: lectura (dashboard, catálogo, historial y organización).
    path('api/mobile/dashboard/', api_mobile.DashboardView.as_view(), name='mobile_dashboard'),
    path('api/mobile/productos/', api_mobile.ProductosView.as_view(), name='mobile_productos'),
    path('api/mobile/productos/<int:pk>/', api_mobile.ProductoDetalleView.as_view(), name='mobile_producto_detalle'),
    path('api/mobile/movimientos/', api_mobile.MovimientosView.as_view(), name='mobile_movimientos'),
    path('api/mobile/categorias/', api_mobile.CategoriasView.as_view(), name='mobile_categorias'),
    path('api/mobile/atributos/', api_mobile.AtributosView.as_view(), name='mobile_atributos'),

    # Compras de la tienda: lectura para todos, estado y stock solo ADMIN.
    path('api/mobile/compras/', api_mobile.ComprasView.as_view(), name='mobile_compras'),
    path('api/mobile/compras/<uuid:pk>/', api_mobile.CompraDetalleView.as_view(), name='mobile_compra_detalle'),
    path('api/mobile/compras/<uuid:pk>/estado/', api_mobile.CompraEstadoView.as_view(), name='mobile_compra_estado'),
    path('api/mobile/compras/<uuid:pk>/cancelar/', api_mobile.CompraCancelarView.as_view(), name='mobile_compra_cancelar'),
    path('api/mobile/compras/<uuid:pk>/reponer/', api_mobile.CompraReponerView.as_view(), name='mobile_compra_reponer'),
]
