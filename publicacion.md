# Publicación de productos en Instagram desde StockSystem

## Objetivo

Incorporar a **StockSystem**, desarrollado con Django, una funcionalidad
que permita al gerente o vendedor generar publicaciones gráficas de
productos utilizando la información que ya existe en el inventario y, en
una segunda etapa, publicarlas directamente en Instagram.

La idea es evitar que el usuario tenga que diseñar cada publicación
manualmente en Canva, copiar los datos del producto o preparar la imagen
desde otra herramienta.

El sistema debe permitir seleccionar un producto, generar una pieza
gráfica a partir de una plantilla prediseñada, revisar el resultado y
descargarla o publicarla.

## Alcance funcional

La solución se divide en dos funcionalidades independientes:

1.  **Generador de imágenes:** toma la fotografía y los datos del
    producto y los ubica automáticamente en una plantilla visual.
2.  **Publicación en Instagram:** permite publicar la imagen generada en
    una cuenta profesional mediante la API oficial de Meta.

Se recomienda implementar primero el generador de imágenes. La
integración con Instagram debe quedar desacoplada para poder
desarrollarla y probarla posteriormente.

------------------------------------------------------------------------

## 1. Flujo de uso esperado

Desde el listado o detalle de un producto, el usuario tendrá una acción
similar a:

**Generar publicación para Instagram**

Al seleccionarla, el sistema deberá:

1.  Identificar el producto seleccionado.
2.  Obtener sus datos desde la base de datos de StockSystem.
3.  Recuperar la fotografía del producto.
4.  Permitir seleccionar una plantilla, si hay más de una.
5.  Generar la imagen automáticamente.
6.  Mostrar una vista previa.
7.  Permitir descargar la imagen.
8.  En una etapa posterior, permitir publicarla directamente en
    Instagram.

El usuario debe poder revisar el resultado antes de publicarlo. La
generación de la imagen no debe modificar el producto ni sus datos de
inventario.

## 2. Datos del producto

La imagen debe construirse a partir de los datos reales disponibles en
el modelo de producto.

Posibles campos a utilizar:

-   Fotografía del producto.
-   Nombre.
-   Precio de venta.
-   Descripción breve.
-   Categoría o marca, si corresponde.
-   Precio anterior o descuento, si existe esa información.

No asumir nombres de modelos ni campos sin revisar primero el código del
repositorio. El agente debe inspeccionar los modelos y las relaciones
existentes y adaptar la implementación a la estructura real de
StockSystem.

No todos los campos tienen que aparecer obligatoriamente en la imagen.
La plantilla debe tener una composición clara y evitar sobrecargar el
diseño.

## 3. Generación de imágenes: Pillow

Para la primera versión se recomienda **Pillow**, la biblioteca de
procesamiento de imágenes para Python.

Documentación: https://pillow.readthedocs.io/

Pillow permite:

-   Abrir y redimensionar fotografías.
-   Recortar imágenes para adaptarlas a un espacio.
-   Componer la fotografía sobre un fondo o diseño.
-   Insertar textos con fuentes tipográficas.
-   Dibujar formas, etiquetas, líneas y fondos.
-   Incorporar el logo del negocio.
-   Exportar el resultado en PNG o JPG.

La generación debe implementarse en un servicio independiente, por
ejemplo:

`marketing/services/image_generator.py`

Interfaz conceptual:

``` python
generar_publicacion(producto, plantilla="template_1")
```

La función debe recibir el producto y la plantilla elegida, construir la
imagen y devolver un resultado que pueda utilizar Django para mostrar
una vista previa o permitir su descarga.

El ejemplo es orientativo: adaptar nombres, tipos de retorno y manejo de
archivos al proyecto existente.

### Tratamiento de fotografías

-   Contemplar productos sin fotografía.
-   Mantener proporciones y evitar deformar las imágenes.
-   Aplicar un recorte controlado cuando la plantilla lo requiera.
-   Manejar correctamente imágenes almacenadas mediante Django Storage.
-   No asumir que todas las imágenes están guardadas en una carpeta
    local.
-   Evitar modificar o sobrescribir la fotografía original del producto.

## 4. Plantillas visuales

El diseño debe prepararse una sola vez y reutilizarse con distintos
productos.

Para la primera versión se propone comenzar con una o dos plantillas
cuadradas para publicaciones de Instagram.

Elementos posibles:

-   Logo del negocio en la parte superior.
-   Fotografía del producto como elemento principal.
-   Nombre del producto.
-   Precio destacado.
-   Etiqueta de oferta o descuento, cuando corresponda.
-   Datos de contacto o redes sociales en el pie.

Se pueden incorporar distintas variantes visuales:

-   **Plantilla elegante:** diseño limpio, fotografía protagonista y
    precio.
-   **Plantilla promocional:** precio destacado, descuento y etiqueta de
    oferta.

Los textos, colores, tipografías, márgenes y posiciones deben estar
definidos de forma centralizada para que sea sencillo ajustar el diseño
sin reescribir toda la lógica.

En una primera etapa no es necesario construir un editor visual de
plantillas. Es suficiente con diseños predefinidos que el usuario pueda
seleccionar.

## 5. Organización propuesta en Django

Se propone crear una aplicación independiente llamada `marketing`,
siempre que la estructura actual del repositorio lo permita.

Estructura conceptual:

``` text
stocksys/
├── core/
├── inventory/
├── webapp/
└── marketing/
    ├── models.py
    ├── views.py
    ├── urls.py
    ├── services/
    │   ├── image_generator.py
    │   └── instagram_publisher.py
    ├── templates/
    │   └── marketing/
    │       └── preview.html
    └── static/
        └── marketing/
            ├── templates/
            │   ├── template_1.png
            │   └── template_2.png
            └── fonts/
```

Esta estructura es una guía, no una instrucción para duplicar carpetas o
crear archivos innecesarios. Primero se debe revisar cómo está
organizado el proyecto y respetar sus convenciones.

### Responsabilidades

-   `views.py`: recibe las solicitudes del usuario, valida permisos y
    coordina el flujo.
-   `image_generator.py`: genera la imagen a partir del producto y la
    plantilla.
-   `instagram_publisher.py`: encapsula la comunicación con la API de
    Meta.
-   `preview.html`: muestra la imagen generada y las acciones
    disponibles.
-   `models.py`: incorporar modelos solamente si hace falta guardar
    plantillas, configuraciones o historial de publicaciones.

La lógica de generación no debe quedar escrita directamente dentro de
una vista Django.

## 6. Integración con Instagram: segunda etapa

Para publicar automáticamente se debe utilizar la **Instagram API
oficial de Meta**, también conocida como Instagram Graph API en los
flujos correspondientes.

Documentación oficial:
https://developers.facebook.com/docs/instagram-platform/content-publishing/

La integración deberá contemplar:

1.  Una cuenta de Instagram profesional compatible (Business o Creator).
2.  Configuración de una aplicación en Meta for Developers.
3.  Los permisos y el proceso de autorización correspondientes.
4.  Gestión segura de tokens de acceso y su renovación cuando
    corresponda.
5.  Una imagen alojada en una URL pública y accesible por Meta.
6.  Creación del contenedor de medios y posterior solicitud de
    publicación.
7.  Registro del resultado y de los errores de la operación.

No se deben guardar tokens, secretos ni credenciales directamente en el
repositorio. Utilizar variables de entorno o el mecanismo de
configuración segura que ya tenga el proyecto.

La API oficial tiene requisitos y permisos que deben verificarse al
momento de implementar. No asumir que cualquier cuenta personal puede
publicar mediante este mecanismo.

La comunicación HTTP puede realizarse con `requests`; no es obligatorio
incorporar una biblioteca adicional si no aporta una ventaja concreta.

### Desacoplamiento

La publicación debe estar separada de la generación:

-   El generador produce una imagen.
-   El publicador recibe una imagen accesible y realiza la operación con
    Meta.

Así se podrá utilizar el generador aunque la cuenta de Instagram todavía
no esté conectada o la integración no esté configurada.

## 7. Permisos y experiencia de usuario

La acción debe estar disponible solamente para los perfiles autorizados
por el sistema.

Antes de publicar:

-   Mostrar una vista previa.
-   Informar qué producto se está publicando.
-   Permitir revisar el precio y el texto.
-   Solicitar confirmación explícita del usuario.

Después de publicar:

-   Mostrar si la operación fue exitosa.
-   Informar errores de configuración, permisos o conexión de manera
    comprensible.
-   Evitar publicaciones duplicadas por reintentos accidentales.
-   Si se implementa un historial, guardar producto, usuario, fecha,
    plantilla utilizada y resultado de la publicación.

No permitir que la generación o publicación altere el stock, el precio
ni otros datos comerciales del producto.

## 8. Etapas de desarrollo

### Etapa 1 --- Generador de imágenes (prioridad)

-   Revisar los modelos y las imágenes existentes.
-   Instalar Pillow.
-   Diseñar una plantilla inicial.
-   Implementar el servicio generador.
-   Integrarlo con una acción desde el producto.
-   Mostrar una vista previa.
-   Permitir descargar la imagen.

**Resultado esperado:** un usuario autorizado puede elegir un producto y
obtener una imagen lista para publicar, sin salir de StockSystem.

### Etapa 2 --- Variantes y personalización básica

-   Incorporar una segunda o tercera plantilla.
-   Permitir seleccionar el diseño.
-   Mostrar etiquetas de oferta cuando corresponda.
-   Permitir editar el texto de la publicación antes de generar o
    publicar.
-   Ajustar la composición para distintos nombres y precios.

No construir todavía un editor gráfico complejo salvo que exista una
necesidad concreta.

### Etapa 3 --- Publicación automática

-   Configurar la aplicación de Meta.
-   Conectar una cuenta profesional.
-   Gestionar credenciales y tokens de forma segura.
-   Asegurar que la imagen esté disponible mediante una URL pública.
-   Implementar la publicación mediante la API oficial.
-   Mostrar el resultado y registrar el historial.

------------------------------------------------------------------------

## 9. Criterios de aceptación

La primera versión se considerará terminada cuando:

-   Un usuario autorizado pueda iniciar la generación desde un producto.
-   Los datos utilizados provengan del producto real de la base de
    datos.
-   La fotografía se procese sin alterar el archivo original.
-   La imagen respete la plantilla definida.
-   Los textos largos y los precios se adapten sin romper el diseño.
-   El sistema contemple productos sin fotografía y errores de
    generación.
-   Se pueda visualizar el resultado antes de descargarlo.
-   Se pueda descargar la imagen generada.
-   La funcionalidad no modifique el inventario ni interfiera con la
    operatoria existente.

## 10. Instrucciones para el agente de desarrollo

Repositorio: https://github.com/El-Tabernero/stocksys

Antes de modificar archivos:

1.  Inspeccionar el repositorio y comprender su arquitectura Django.
2.  Identificar el modelo real de productos, el campo de precio, la
    descripción, la fotografía y las relaciones relevantes.
3.  Revisar cómo se manejan actualmente los usuarios, roles y permisos.
4.  Identificar cómo se sirven y almacenan las imágenes.
5.  Revisar las convenciones de vistas, URLs, templates y archivos
    estáticos.
6.  Proponer los archivos y cambios mínimos necesarios.

Implementar primero **solamente la Etapa 1**. No desarrollar la
integración con Instagram todavía, no modificar modelos existentes sin
necesidad y no reemplazar funcionalidades actuales.

Antes de realizar cambios estructurales, explicar brevemente qué se va a
modificar y por qué. Mantener el código modular, legible y compatible
con la versión de Django y Python utilizada por el proyecto.

Al finalizar, indicar:

-   Archivos creados o modificados.
-   Dependencias nuevas.
-   Configuración necesaria.
-   Cómo probar la generación con un producto real.
-   Limitaciones o decisiones pendientes para las siguientes etapas.

## Resultado final buscado

Desde StockSystem, el gerente o vendedor selecciona un producto,
presiona un botón, obtiene una publicación visualmente atractiva con la
fotografía y los datos reales del producto, revisa el resultado y puede
descargarlo. Más adelante, podrá publicarlo directamente en Instagram
desde el mismo sistema.

La prioridad es construir una primera versión sencilla, mantenible y
funcional, que se integre naturalmente con el StockSystem existente.
