# Mapas y diagramas en PlantUML

[Índice de documentación](../README.md)

## Diseño del sistema

| Fuente PlantUML | Qué muestra | Referencia |
| --- | --- | --- |
| [Casos de uso](casos-de-uso.puml) | Acciones del comerciante, la entidad y la ciudadanía. | [Requisitos](../producto/REQUISITOS.md) |
| [Actividad: recorrido del apoyo](recorrido-apoyo.puml) | Registro, revisión, entrega declarada, consulta y reporte. | [Requisitos](../producto/REQUISITOS.md) |
| [Clases del dominio](clases-dominio.puml) | Entidades, objetos de valor, operaciones y asociaciones de negocio. | [Modelo de datos](../datos/MODELO.md) |
| [Componentes del backend](arquitectura-backend.puml) | Adaptadores, dominio y puertos del diseño previo. | [Arquitectura previa](../arquitectura/README.md) |
| [Secuencia de ingestión y entrega](secuencia-ingesta.puml) | Idempotencia, transacciones y verificación previa de duplicidad en el diseño previo. | [Arquitectura previa](../arquitectura/README.md) |
| [Estados del apoyo](estados-apoyo.puml) | Transiciones propuestas y confirmación de entrega. | [Modelo de datos](../datos/MODELO.md) |
| [Entidad–relación](entidad-relacion.puml) | Claves y cardinalidades del registro operativo. | [Modelo de datos](../datos/MODELO.md) |
| [Flujos de datos](flujos-de-datos.puml) | Consolidación y publicación en el diseño previo. | [Fuentes](../datos/FUENTES.md) |
| [Despliegue local](despliegue-local.puml) | Una máquina con navegador, API, CLI y bases en disco en el diseño previo. | [Arquitectura previa](../arquitectura/README.md) |

## Mapas de ideación

| Fuente PlantUML | Qué muestra |
| --- | --- |
| [Mapa conceptual](ideacion/mapa-conceptual.puml) | Problema, población, preguntas de trabajo y restricciones. |
| [Contraste con el reto](ideacion/mapa-comparado.puml) | Rúbrica, evidencias y fuentes de datos para la demo. |
| [Mapa de trabajo GovTech](ideacion/tablero-govtech.puml) | Prioridades, hitos y decisiones pendientes del equipo. |

El [plan vigente](../entrega/MVP.md) empieza con Docker Compose y el piloto relacional de Pereira. WhatsApp queda para la última fase.

## Validación y vista local

Desde la raíz del repositorio en PowerShell, ajusta las rutas de Java y del JAR de PlantUML según tu instalación:

```powershell
$javaExe = 'C:/Program Files/Java/jdk-25/bin/java.exe'
$plantUmlJar = Join-Path $env:USERPROFILE 'Downloads/plantuml-1.2026.2.jar'
$diagramFiles = @(Get-ChildItem -LiteralPath docs/mapas -Filter '*.puml' -File -Recurse |
    Select-Object -ExpandProperty FullName)
$renderDir = Join-Path $env:TEMP 'transparentes-plantuml'
New-Item -ItemType Directory -Path $renderDir -Force | Out-Null
& $javaExe -jar $plantUmlJar -charset UTF-8 -checkonly $diagramFiles
& $javaExe -jar $plantUmlJar -charset UTF-8 -failfast2 -tpng -o $renderDir $diagramFiles
```

La primera instrucción de Java valida la sintaxis. La segunda genera vistas previas temporales con PlantUML fuera del repositorio. También puedes previsualizar desde un editor configurado para usar el JAR local. Las fuentes `.puml` son los archivos de trabajo del proyecto. [CLI de PlantUML](https://plantuml.com/command-line)
