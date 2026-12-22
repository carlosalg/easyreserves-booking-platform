# DESIGN

## Dirección visual

EasyReserves se construye como una **cartelera editorial con mesa de operación**. La experiencia pública toma recursos de la gráfica de conciertos y programación cultural: carteles de color pleno, tipografía de gran escala, reglas finas, fechas como bloques y composiciones asimétricas. La experiencia empresarial hereda esos materiales, pero los ordena como un libro de operaciones: cifras alineadas, tablas densas, jerarquía tipográfica clara y muy pocos contenedores.

La identidad no depende de degradados, vidrio, tarjetas flotantes ni iconos decorativos. Se reconoce por el contraste entre papel cálido y tinta, por el acento azul cobalto y por la energía de sus carteles.

## Paleta

| Token | Valor | Uso |
|---|---|---|
| `--paper` | `#F3EFE4` | Fondo principal, papel de cartelera |
| `--paper-raised` | `#FAF7EE` | Superficies de formularios, tablas y paneles |
| `--paper-deep` | `#E7E0CF` | Bloques secundarios, metadatos y estados |
| `--ink` | `#15160F` | Texto principal, fondos de énfasis, cabecera empresarial |
| `--ink-2` | `#292B21` | Texto secundario de alta jerarquía |
| `--muted` | `#5F6156` | Texto auxiliar sobre papel; mantiene contraste AA |
| `--line` | `#CEC7B5` | Reglas y bordes suaves |
| `--line-strong` | `#A8A18E` | Bordes de campos y controles |
| `--cobalt` | `#1D3FD4` | Acción primaria, enlaces y selección |
| `--signal` | `#D9421C` | Acento de energía, alertas de atención, carteles |
| `--lime` | `#D8EE67` | Bloque de próximo evento, foco operativo |
| `--forest` | `#12362B` | Carteles de naturaleza y profundidad |
| `--success` | `#1C6B45` | Confirmaciones y asistencia |
| `--danger` | `#A92F23` | Errores y cancelaciones |

El cobalto y el bermellón se usan en campos de color completos, no como adornos dispersos. El papel cálido es el fondo dominante; la tinta es la estructura.

## Tipografía

- **Display:** Bricolage Grotesque Variable. Títulos de cartelera, cabeceras y cifras. Tracking cerrado, pesos 600–800, interlineado de 0.92–1.05.
- **Texto e interfaz:** Archivo Variable. Párrafos, formularios, tablas y navegación. El cuerpo se mantiene entre 65 y 75 caracteres por línea.
- **Datos y códigos:** IBM Plex Mono. Códigos de tiquete, fechas de tablas, importes y numeración. Se usa para datos verificables, no como decoración técnica.

La jerarquía se apoya en escala y peso, no en etiquetas pequeñas encima de cada título. Las mayúsculas y el tracking amplio se reservan para metadatos cortos y encabezados de tabla.

## Composición

- Ancho máximo de 1320 px para la experiencia pública y 1180 px para la mesa de operación.
- Retícula de 12 columnas en escritorio, 6 en tableta y 4 en móvil.
- Espaciado base de 4 px con escalones de 8, 12, 16, 24, 32, 48, 64 y 96 px.
- Más espacio arriba de un título que debajo. Las secciones se separan con reglas, no con cajas.
- La portada usa una asimetría deliberada: texto a la izquierda, cartel destacado a la derecha, listas de fechas a ancho completo.
- Las fichas de evento no son tarjetas: la imagen y el texto comparten la misma retícula, sin fondo de tarjeta.
- La mesa de operación usa una barra lateral oscura de 260 px, una cabecera de página con regla inferior y bloques de datos sin tarjetas repetidas.

## Componentes

### Navegación

- Cabecera pública de papel con borde inferior. Marca a la izquierda, navegación central y cuenta a la derecha. En móvil se convierte en un menú desplegable a pantalla completa.
- Mesa de operación con barra lateral de tinta, ítem activo en lima y borde de acento bermellón.
- Enlaces activos con subrayado de cobalto o cambio de superficie, nunca con negrita sola.

### Botones

- Primario: fondo cobalto, texto papel, borde cobalto.
- Secundario: transparente con borde de tinta; al pasar a tinta con texto papel.
- Terciario: texto subrayado, sin caja.
- Peligro: fondo bermellón oscuro.
- Alturas de 32, 40 y 48 px. Esquinas de 2 px. Estados de carga con spinner y `aria-busy`.

### Formularios

- Etiquetas en mayúsculas pequeñas, campo con fondo papel elevado y borde de 1 px.
- Foco con borde cobalto; error con borde y mensaje bermellón.
- Los campos se agrupan por secciones con reglas horizontales, no dentro de tarjetas.
- Los formularios largos usan dos columnas en escritorio y una en móvil.

### Carteles de evento

- Imagen o cartel tipográfico generado con el color de la categoría.
- Fecha en bloque de papel en la esquina inferior izquierda.
- La ficha muestra categoría, precio, título, lugar, hora, cupos y calificación.
- La cartelera usa una retícula uniforme de tres columnas para comparar fechas y precios; la jerarquía la lleva el cartel destacado de la portada, no una ficha más grande.

### Tiquete

- Composición de dos partes: cuerpo editorial y talón oscuro.
- Código en mono, cantidad en gran escala y barras derivadas del código como recurso gráfico, no como un QR falso.
- Estados con sello tipográfico: confirmada, asistida, cancelada.
- Diseño de impresión propio.

### Tablas

- Encabezados en mayúsculas pequeñas con borde inferior de tinta.
- Filas separadas por reglas, sin cebras fuertes.
- Importes en mono y alineados a la derecha.
- Acciones al final de la fila, con enlace subrayado o botón pequeño.
- En móvil, la tabla se desplaza horizontalmente antes que comprimirse hasta ser ilegible.

### Estados

- **Carga:** esqueletos de papel profundo con pulsación suave; nunca un spinner de pantalla completa si ya hay estructura.
- **Vacío:** borde punteado, título claro, explicación y una acción concreta.
- **Error:** bloque bermellón con el problema y la recuperación; botón de reintento cuando aplica.
- **Notificación:** aviso oscuro en la esquina inferior, con tono semántico y cierre manual.
- **Confirmación:** diálogo con resumen de la operación y consecuencia explícita.

## Movimiento

- Una entrada orquestada por vista, no una animación idéntica en cada sección.
- Transiciones de 160–240 ms con ease-out exponencial.
- Hover de imágenes con escala máxima de 1.035; hover de enlaces con subrayado.
- El diálogo aparece con una elevación corta y el fondo se oscurece.
- Se respeta `prefers-reduced-motion`.

## Responsive

- 1440 px: composición editorial completa, panel de reserva a la derecha.
- 1024 px: la mesa de operación conserva la barra lateral; la ficha de evento reduce el panel lateral.
- 980 px: la barra lateral se convierte en cajón; la cabecera pública usa menú.
- 720 px: una columna, panel de reserva estático, tablas con desplazamiento, filtros apilados.
- 390 px: tipografía de portada reducida, acciones a ancho completo, fechas y metadatos en una sola línea cuando sea posible.

## Accesibilidad

- Contraste mínimo AA en texto de cuerpo y controles.
- Foco visible de 2 px de cobalto con separación de papel.
- Navegación por teclado en menús, diálogos y formularios.
- Diálogos con foco atrapado, cierre con Escape y retorno al elemento de origen.
- Etiquetas asociadas, mensajes de error con `role="alert"`, regiones de estado con `aria-live`.
- Enlaces y botones describen su acción; los iconos decorativos son `aria-hidden`.
- Se evita depender solo del color para estado: siempre hay texto.

## Voz y contenido

- Español directo, cercano y específico.
- Las acciones se nombran por lo que hacen: «Confirmar y generar tiquete», «Marcar asistencia», «Registrar gasto».
- Los errores nombran el problema y la recuperación.
- Los textos no prometen pagos, reembolsos ni autorización que el sistema no tiene.
- La interfaz distingue con claridad «venta registrada» de «dinero cobrado».

## Reglas visuales

- No se usan degradados decorativos, glassmorphism ni sombras blandas como recurso por defecto.
- No se anidan tarjetas. Las tarjetas no son la unidad base de las páginas.
- No se usa una etiqueta pequeña encima de cada título para explicarlo.
- No se usan emojis como iconos. Los iconos provienen de una sola familia de trazo.
- No se usan barras laterales de color dentro de cajas redondeadas.
- No se usan animaciones en cada sección ni efectos que oculten contenido.
- No se muestran métricas, testimonios, logos o cifras que no provengan de la API.

## Implementación

Los tokens viven en `frontend/src/styles/tokens.css`. Los estilos se separan en base, layout, controles, contenido, componentes de empresa y páginas. Los componentes reutilizables están en `frontend/src/components/` y las páginas en `frontend/src/pages/`.
