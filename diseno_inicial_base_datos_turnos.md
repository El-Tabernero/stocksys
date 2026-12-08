# Diseño inicial de base de datos --- Sistema de gestión de turnos

## 1. Objetivo

Diseñar una base de datos para una empresa que brinda servicios
estéticos y corporales, por ejemplo:

-   Kinesiología.
-   Masajes.
-   Tratamientos faciales.
-   Depilación definitiva.
-   Tratamientos corporales.

El sistema debe permitir administrar clientes, profesionales, servicios,
turnos, pagos y, en una etapa posterior, horarios, atenciones y
sucursales.

Este documento representa una **propuesta inicial** para analizar.
Algunas decisiones dependen de cómo trabaja realmente la empresa.

------------------------------------------------------------------------

## 2. Reglas principales del negocio

1.  Un cliente puede reservar muchos turnos.
2.  Cada turno corresponde a un cliente, un profesional y un servicio.
3.  Un profesional puede atender muchos turnos.
4.  Un profesional puede ofrecer varios servicios.
5.  Un servicio puede ser realizado por distintos profesionales.
6.  Un turno puede tener uno o varios pagos (por ejemplo, una seña y
    luego el saldo).
7.  Un turno puede cambiar de estado: pendiente, confirmado, completado,
    cancelado, etc.
8.  El precio acordado para un turno debe conservarse aunque luego
    cambie el precio general del servicio.
9.  No se deben permitir turnos superpuestos para un mismo profesional.
10. El profesional debe estar habilitado para realizar el servicio
    reservado.

------------------------------------------------------------------------

## 3. Modelo inicial: entidades y atributos

### 3.1. CLIENTE

Almacena los datos de las personas que solicitan turnos.

  -----------------------------------------------------------------------
  Campo                   Tipo sugerido           Restricciones /
                                                  descripción
  ----------------------- ----------------------- -----------------------
  id_cliente              BIGINT                  PK, autoincremental

  nombre                  VARCHAR(100)            NOT NULL

  apellido                VARCHAR(100)            NOT NULL

  dni                     VARCHAR(20)             UNIQUE; puede ser NULL
                                                  si se permite registrar
                                                  sin DNI

  telefono                VARCHAR(30)             Puede ser NULL

  email                   VARCHAR(254)            Puede ser NULL

  fecha_nacimiento        DATE                    Puede ser NULL

  observaciones           TEXT                    Puede ser NULL
  -----------------------------------------------------------------------

**Notas:** - Conviene utilizar `id_cliente` como clave primaria y no el
DNI. El DNI es un dato identificatorio, pero puede faltar, corregirse o
requerir tratamiento especial. - Guardar teléfono como texto, no como
número, porque puede incluir prefijos, `+`, espacios o ceros
iniciales. - Si se necesita conservar información de salud o
antecedentes, debe tratarse como información sensible y limitarse el
acceso.

### 3.2. PROFESIONAL

Almacena los datos de las personas que prestan los servicios.

  Campo            Tipo sugerido   Restricciones / descripción
  ---------------- --------------- ----------------------------------
  id_profesional   BIGINT          PK, autoincremental
  nombre           VARCHAR(100)    NOT NULL
  apellido         VARCHAR(100)    NOT NULL
  dni              VARCHAR(20)     UNIQUE
  telefono         VARCHAR(30)     Puede ser NULL
  email            VARCHAR(254)    Puede ser NULL
  activo           BOOLEAN         NOT NULL, valor por defecto TRUE

El campo `activo` permite deshabilitar un profesional sin eliminar su
historial de turnos.

### 3.3. RUBRO

Agrupa los servicios por categoría.

  Campo         Tipo sugerido   Restricciones / descripción
  ------------- --------------- ----------------------------------
  id_rubro      BIGINT          PK, autoincremental
  nombre        VARCHAR(100)    NOT NULL, UNIQUE
  descripcion   TEXT            Puede ser NULL
  activo        BOOLEAN         NOT NULL, valor por defecto TRUE

Ejemplos de rubros: Estética, Kinesiología, Masajes.

### 3.4. SERVICIO

Representa cada prestación que ofrece la empresa.

  Campo              Tipo sugerido   Restricciones / descripción
  ------------------ --------------- -----------------------------------
  id_servicio        BIGINT          PK, autoincremental
  id_rubro           BIGINT          FK → RUBRO.id_rubro
  nombre             VARCHAR(150)    NOT NULL
  descripcion        TEXT            Puede ser NULL
  duracion_minutos   INTEGER         NOT NULL; debe ser mayor que cero
  precio             DECIMAL(12,2)   NOT NULL
  activo             BOOLEAN         NOT NULL, valor por defecto TRUE

Ejemplos: - Rubro Estética → Limpieza facial. - Rubro Estética →
Depilación definitiva. - Rubro Kinesiología → Sesión de kinesiología. -
Rubro Masajes → Masaje descontracturante.

La duración sirve para calcular la hora de finalización del turno y
detectar superposiciones.

### 3.5. PROFESIONAL_SERVICIO

Tabla intermedia que resuelve la relación muchos a muchos (N:M) entre
profesionales y servicios.

Un profesional puede realizar varios servicios y un mismo servicio puede
ser realizado por varios profesionales.

  ----------------------------------------------------------------------------
  Campo                   Tipo sugerido           Restricciones / descripción
  ----------------------- ----------------------- ----------------------------
  id_profesional          BIGINT                  PK compuesta y FK →
                                                  PROFESIONAL.id_profesional

  id_servicio             BIGINT                  PK compuesta y FK →
                                                  SERVICIO.id_servicio
  ----------------------------------------------------------------------------

La clave primaria puede estar formada por ambos campos:
`(id_profesional, id_servicio)`. Así se evita asignar dos veces el mismo
servicio al mismo profesional.

En una etapa posterior podrían agregarse atributos como precio
particular o duración específica para ese profesional, si el negocio lo
requiere.

### 3.6. TURNO

Es la entidad central del sistema. Registra cada reserva o atención
programada.

  Campo               Tipo sugerido   Restricciones / descripción
  ------------------- --------------- ---------------------------------
  id_turno            BIGINT          PK, autoincremental
  id_cliente          BIGINT          FK → CLIENTE.id_cliente
  id_profesional      BIGINT          FK → PROFESIONAL.id_profesional
  id_servicio         BIGINT          FK → SERVICIO.id_servicio
  fecha_hora_inicio   DATETIME        NOT NULL
  fecha_hora_fin      DATETIME        NOT NULL
  estado              VARCHAR(20)     NOT NULL
  precio_acordado     DECIMAL(12,2)   NOT NULL
  observaciones       TEXT            Puede ser NULL
  fecha_creacion      DATETIME        Fecha y hora de registro

**Estados posibles:** - `PENDIENTE`: reserva registrada, aún no
confirmada. - `CONFIRMADO`: turno confirmado. - `EN_CURSO`: atención
iniciada. - `COMPLETADO`: atención finalizada. - `CANCELADO`: turno
cancelado. - `AUSENTE`: el cliente no asistió.

**Consideraciones:** - `fecha_hora_fin` puede calcularse a partir de la
duración del servicio, aunque conviene guardar el valor concreto en el
turno para conservar la programación original. - `precio_acordado`
conserva el precio que se informó al reservar. Si el servicio aumenta de
precio posteriormente, los turnos anteriores no deben cambiar. - Debe
validarse que el profesional tenga asignado el servicio. - Debe
controlarse que no existan turnos superpuestos para el profesional. -
También puede ser conveniente evitar que un cliente tenga dos turnos
simultáneos.

### 3.7. PAGO

Registra los movimientos de dinero asociados a un turno.

  Campo         Tipo sugerido   Restricciones / descripción
  ------------- --------------- -----------------------------------
  id_pago       BIGINT          PK, autoincremental
  id_turno      BIGINT          FK → TURNO.id_turno
  fecha_pago    DATETIME        NOT NULL
  monto         DECIMAL(12,2)   NOT NULL; debe ser mayor que cero
  metodo_pago   VARCHAR(30)     NOT NULL
  concepto      VARCHAR(20)     NOT NULL
  estado        VARCHAR(20)     NOT NULL
  referencia    VARCHAR(150)    Puede ser NULL

**Conceptos posibles:** - `SEÑA` - `SALDO` - `PAGO_TOTAL` - `REEMBOLSO`
(si se decide registrar devoluciones de esta manera)

**Métodos de pago posibles:** - Efectivo. - Transferencia. - Tarjeta. -
Otro.

**Estados posibles:** - `PENDIENTE` - `CONFIRMADO` - `RECHAZADO` -
`REEMBOLSADO`

La relación es: **un turno puede tener muchos pagos**.

Ejemplo: un turno cuesta \$20.000. El cliente paga una seña de \$5.000
por transferencia y luego abona \$15.000 en efectivo.

  id_pago     id_turno   monto concepto   metodo_pago     estado
  --------- ---------- ------- ---------- --------------- ------------
  1                 15    5000 SEÑA       Transferencia   CONFIRMADO
  2                 15   15000 SALDO      Efectivo        CONFIRMADO

El saldo se obtiene calculando los pagos confirmados asociados al turno
y comparándolos con `precio_acordado`.

No es necesario guardar un campo booleano `tiene_seña`: puede
determinarse consultando si existe un pago confirmado cuyo concepto sea
`SEÑA`.

**Importante:** si se registran devoluciones, hay que definir una regla
consistente para calcular lo efectivamente cobrado. No se deben sumar
reembolsos como si fueran ingresos.

------------------------------------------------------------------------

## 4. Relaciones y cardinalidades

  ----------------------------------------------------------------------------
  Entidad A         Relación          Entidad B         Explicación
  ----------------- ----------------- ----------------- ----------------------
  CLIENTE           1:N               TURNO             Un cliente puede tener
                                                        muchos turnos; cada
                                                        turno pertenece a un
                                                        cliente

  PROFESIONAL       1:N               TURNO             Un profesional puede
                                                        atender muchos turnos

  SERVICIO          1:N               TURNO             Un servicio puede
                                                        aparecer en muchos
                                                        turnos

  RUBRO             1:N               SERVICIO          Un rubro agrupa muchos
                                                        servicios

  PROFESIONAL       N:M               SERVICIO          Se resuelve mediante
                                                        PROFESIONAL_SERVICIO

  TURNO             1:N               PAGO              Un turno puede tener
                                                        varios pagos
  ----------------------------------------------------------------------------

### Esquema simplificado

``` text
CLIENTE
  1
  |
  N
TURNO
  N -------- 1 PROFESIONAL
  |
  1
  |
  N
PAGO

TURNO N -------- 1 SERVICIO
                    |
                    N
                    |
                    1
                  RUBRO

PROFESIONAL 1 --- N PROFESIONAL_SERVICIO N --- 1 SERVICIO
```

------------------------------------------------------------------------

## 5. Funcionalidades que conviene contemplar en una segunda etapa

Estas tablas no son imprescindibles para la primera versión, pero pueden
ser necesarias según el funcionamiento de la empresa.

### 5.1. HORARIO_PROFESIONAL

Define los días y horarios habituales de trabajo de cada profesional.

  Campo            Tipo sugerido   Restricciones / descripción
  ---------------- --------------- -------------------------------------------
  id_horario       BIGINT          PK
  id_profesional   BIGINT          FK → PROFESIONAL.id_profesional
  dia_semana       INTEGER         Día de la semana, con convención definida
  hora_inicio      TIME            NOT NULL
  hora_fin         TIME            NOT NULL

Ejemplo: - María: lunes de 09:00 a 13:00. - María: miércoles de 14:00 a
20:00. - María: viernes de 09:00 a 17:00.

### 5.2. AUSENCIA_PROFESIONAL

Registra vacaciones, licencias, feriados personales o bloqueos
excepcionales.

  Campo               Tipo sugerido   Restricciones / descripción
  ------------------- --------------- ---------------------------------
  id_ausencia         BIGINT          PK
  id_profesional      BIGINT          FK → PROFESIONAL.id_profesional
  fecha_hora_inicio   DATETIME        NOT NULL
  fecha_hora_fin      DATETIME        NOT NULL
  motivo              VARCHAR(150)    Puede ser NULL

### 5.3. ATENCION

Permite registrar información de una prestación una vez realizada.

  -----------------------------------------------------------------------
  Campo                   Tipo sugerido           Restricciones /
                                                  descripción
  ----------------------- ----------------------- -----------------------
  id_atencion             BIGINT                  PK

  id_turno                BIGINT                  FK → TURNO.id_turno;
                                                  UNIQUE si hay una sola
                                                  atención por turno

  fecha_atencion          DATETIME                NOT NULL

  observaciones           TEXT                    Puede ser NULL

  recomendaciones         TEXT                    Puede ser NULL
  -----------------------------------------------------------------------

Si se registran antecedentes, diagnósticos u otros datos clínicos, deben
definirse permisos de acceso, medidas de seguridad y criterios de
conservación adecuados.

### 5.4. OBRA_SOCIAL y CLIENTE_OBRA_SOCIAL

Solo incorporarlas si la empresa trabaja con obras sociales o necesita
registrar coberturas.

**OBRA_SOCIAL**

  Campo            Tipo sugerido   Restricciones / descripción
  ---------------- --------------- -----------------------------
  id_obra_social   BIGINT          PK
  nombre           VARCHAR(150)    NOT NULL
  activo           BOOLEAN         NOT NULL

**CLIENTE_OBRA_SOCIAL**

  Campo             Tipo sugerido   Restricciones / descripción
  ----------------- --------------- ---------------------------------
  id_cliente        BIGINT          PK compuesta y FK → CLIENTE
  id_obra_social    BIGINT          PK compuesta y FK → OBRA_SOCIAL
  numero_afiliado   VARCHAR(50)     Puede ser NULL
  vigente           BOOLEAN         NOT NULL

Esta estructura permite que un cliente tenga más de una cobertura si el
negocio lo necesita.

### 5.5. SUCURSAL y CONSULTORIO

Si la empresa tiene varias sedes o distintos espacios de atención, se
puede incorporar:

-   `SUCURSAL`: datos de cada sede.
-   `CONSULTORIO`: espacios disponibles dentro de una sede.
-   Relacionar el turno con el consultorio y/o la sucursal.

Esto permite controlar que dos profesionales no reserven simultáneamente
el mismo espacio.

------------------------------------------------------------------------

## 6. Reglas de integridad y validaciones importantes

Antes de confirmar un turno, el sistema debería comprobar:

1.  Que el cliente exista y esté habilitado para operar.
2.  Que el profesional exista y esté activo.
3.  Que el servicio exista y esté activo.
4.  Que el profesional esté asociado al servicio en
    `PROFESIONAL_SERVICIO`.
5.  Que el horario esté dentro de la disponibilidad del profesional.
6.  Que no haya otro turno activo que se superponga para ese
    profesional.
7.  Que no haya una ausencia que coincida con el horario.
8.  Que la hora de finalización sea posterior a la de inicio.
9.  Que el precio acordado sea válido.
10. Que los pagos no generen un saldo incoherente, según las reglas que
    defina la empresa.

La prevención de superposiciones debe implementarse con validaciones
transaccionales en la aplicación y, cuando sea posible, con
restricciones adecuadas en la base de datos. Una validación simple
previa no siempre alcanza si dos usuarios reservan al mismo tiempo.

------------------------------------------------------------------------

## 7. Alcance recomendado para la primera versión (MVP)

Para comenzar, implementaría estas siete tablas:

1.  `CLIENTE`
2.  `PROFESIONAL`
3.  `RUBRO`
4.  `SERVICIO`
5.  `PROFESIONAL_SERVICIO`
6.  `TURNO`
7.  `PAGO`

En una segunda etapa agregaría horarios, ausencias, atenciones, obras
sociales y sucursales, según las necesidades confirmadas.

------------------------------------------------------------------------

## 8. Decisiones pendientes con la empresa

Antes de cerrar el modelo entidad-relación y crear las tablas
definitivas, conviene responder:

1.  **Profesionales y servicios:** ¿cada profesional puede realizar
    varios servicios? ¿Hay servicios compartidos entre profesionales?
2.  **Reserva de turnos:** ¿los turnos los carga únicamente
    recepción/administración, los profesionales, o también los clientes
    desde una web?
3.  **Sedes y espacios:** ¿hay una sola sede? ¿Existen varios
    consultorios o salas que deban reservarse?
4.  **Duración:** ¿cada servicio tiene una duración fija o puede variar
    según el profesional o el cliente?
5.  **Precios:** ¿el precio es único por servicio o puede variar por
    profesional, cobertura o cliente?
6.  **Señas:** ¿todos los servicios requieren seña? ¿La seña es un
    importe fijo o un porcentaje?
7.  **Obras sociales:** ¿trabajan con obras sociales, atención
    particular o ambas?
8.  **Atenciones:** ¿necesitan guardar evolución, observaciones o
    historial de cada sesión?
9.  **Cancelaciones:** ¿existe una política de cancelación, devolución o
    pérdida de seña?

------------------------------------------------------------------------

## 9. Criterio para llevarlo a Django

Cuando el diseño esté aprobado, se puede traducir a modelos de Django:

-   Relaciones 1:N mediante `ForeignKey`.
-   Relaciones N:M mediante `ManyToManyField`, usando `through` para la
    tabla intermedia `PROFESIONAL_SERVICIO`.
-   Restricciones de unicidad mediante `UniqueConstraint`.
-   Validaciones de importes, fechas y estados.
-   Lógica de disponibilidad y reserva dentro de servicios de aplicación
    o transacciones.

La estructura es independiente del framework y puede implementarse
también en SQL Server u otro motor relacional.

**Estado del documento:** propuesta inicial para revisión. No es todavía
un modelo definitivo ni un script SQL de creación.
