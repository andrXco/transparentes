# Propuesta D5 para emitir la credencial de un comerciante importado

**Estado:** pendiente de aprobación de @andrXco.

**Referencias:** #8, #6 y PR #23.

## Texto propuesto para API.md

Tras verificar la titularidad, `POST /v1/merchants` emite la primera
credencial de una identidad nueva o de una identidad importada que todavía
no tenga acceso. El alta de acceso de un comerciante importado conserva su
`merchant_id` y sus apoyos. Ambos casos devuelven `201` con la misma
estructura `{merchant_id, access_token}`.

La emisión y el almacenamiento del digest del token ocurren en una sola
transacción. Si dos solicitudes válidas compiten, solo una recibe el token.
Un titular verificado que ya tenga acceso recibe `409 already_registered`.
El token se muestra una sola vez y queda fuera de las bitácoras. La
recuperación por pérdida de la respuesta requiere una decisión separada.

## Cambios propuestos para OpenAPI

En `POST /v1/merchants`, cambiar las descripciones de las respuestas
`201` y `409` como sigue. Los esquemas de esas respuestas se conservan.

~~~yaml
'201':
  description: Primera credencial emitida al titular verificado de una identidad nueva o importada. El token se entrega una sola vez.
'409':
  description: El titular verificado ya tiene acceso. Código de error already_registered.
~~~

El mecanismo de verificación y la forma de representarlo en la petición
se acuerdan antes de actualizar OpenAPI. Conocer el número de documento
no acredita titularidad. Las solicitudes sin prueba válida deben recibir
la misma respuesta pública para identidades ausentes, importadas y con
acceso; el control de titularidad se aplica antes de revelar el estado.

## Validación propuesta

- El alta nueva y la de una identidad importada sin acceso producen el
  mismo código y esquema. La segunda conserva el identificador y los
  apoyos importados.
- El reintento con titularidad verificada devuelve `already_registered`
  y omite el token. Las solicitudes concurrentes emiten una sola
  credencial y la base almacena solo su digest.
- Una prueba ausente o inválida produce una respuesta uniforme para los
  tres estados de identidad. Solo el titular verificado puede obtener la
  primera credencial.
