# TransparentesColombiaBot

El piloto simula reportes. No tramita solicitudes, activa alertas, verifica identidades ni mueve dinero. Usa exclusivamente personajes y situaciones ficticias. El servicio arranca con la recepción deshabilitada si falta `TELEGRAM_SYNTHETIC_DEMO=true`. El modo de prueba requiere `TELEGRAM_STATE_PATH` explícito.

## Dos recorridos

`/start` y `/menu` muestran las mismas cinco opciones para todos, incluidos los administradores.

| Opción | Comando | Recorrido |
| --- | --- | --- |
| Persona u hogar | `/hogar` | Una persona, un hogar con varias personas o alguien sin vivienda estable. Pregunta por apoyos como traslado, acompañamiento o atención presencial. |
| Registrar negocio | `/negocio` | Actividad, trabajadores, funcionamiento y posible disponibilidad de soportes. Se puede continuar sin formalización ni soportes. |
| Reporte urgente | `/urgente` | Recorrido breve de práctica. Advierte que el chat no moviliza ayuda. |
| Mi estado | `/estado` | Retomar o cancelar el borrador y consultar las cinco últimas evaluaciones propias. |
| Ayuda | `/ayuda` | Instrucciones de uso y límites de la simulación. |

`/cancel` descarta el borrador. `/atras` permite corregir la respuesta anterior, `/editar` vuelve al inicio después del consentimiento y `/evaluacion` muestra la última evaluación propia. Los botones de cada paso caducan al avanzar. Un reintento del mismo update devuelve su respuesta guardada. Al cambiar de recorrido hay que retomar o cancelar el borrador activo. Los borradores de una versión anterior requieren iniciar de nuevo.

## Administración

`/admin` abre el panel en chat privado cuando el ID numérico de la persona coincide con el del chat, figura en `TELEGRAM_DEMO_ADMIN_IDS` y no ha sido revocado. Las mismas comprobaciones se aplican a comandos, botones y respuestas repetidas. `/logout` revoca el acceso al panel en la base local. Los menús visibles en Telegram no otorgan autorización. Para revocación entre instancias se debe retirar el ID de la configuración autorizada y eliminar el menú anterior con `--remove-chat ID`. El piloto no proporciona una sesión administrativa durable.

| Comando | Resultado |
| --- | --- |
| `/estadisticas` | Selección de municipio y tema. |
| `/impacto Pereira` y `/historico Pereira` | RUD consolidado y archivo histórico en consultas distintas. |
| `/pobreza Pereira` | IPM y 15 privaciones de DANE. Cada versión, periodo y grupo se conserva por separado. |
| `/economia Manizales` | Unidades económicas municipales CENU. También funciona `/negocios`. |
| `/danos Pereira` | Capas de Copernicus con categorías cuando se dispone del producto completo. |
| `/conectividad Pereira 6600110000000011510341` | Internet en una manzana con denominador conocido. |
| `/fuentes Cali` | Catálogo de fuentes y versiones. |
| `/evaluaciones` | Últimas cinco simulaciones del piloto, sin listados de usuarios ni expedientes reales. |

El bot permite seleccionar municipio por botón o escribir el nombre o código. Consulta el origen fijo `MAP_API_URL` mediante identidad de servicio de Cloud Run. No tiene credenciales de ClickHouse. En los informes largos solo aparecen grupos completos. La falta de observaciones se indica sin rellenar cifras.

## Datos y evaluación

`pilot.py` define el esquema `piloto/2`, sus opciones, saltos y límites. Se conservan la versión, el consentimiento y su fecha. La ubicación se limita a municipio y zona urbana o rural, ambos opcionales. Las personas que viven solas no responden las preguntas de tamaño del hogar ni de dependientes. Se aceptan de 2 a 99 integrantes para hogares de varias personas y de 0 a 999 trabajadores. Para los montos se elige un botón o se escriben entre 0 y 999999 miles de pesos. El resumen muestra el valor completo en COP antes de confirmar. Son límites de captura del ejercicio. Los campos opcionales se pueden omitir. Un cero declarado es distinto de un dato faltante.

`assessment.py` aplica `brecha-declarada/1`. Los costos urgentes y adicionales se suman una vez. El recorrido urgente usa solo el costo inmediato. La brecha es el mayor entre cero y los costos menos las ayudas para esos mismos gastos. Si falta algún componente la cifra queda sin calcular. La solicitud declarada se guarda por separado. Recomendación, aprobación, desembolso, elegibilidad y evidencia verificada permanecen sin determinar. La completitud solo mide respuestas aplicables. El contexto histórico no incide en la evaluación. Durante la captura no se envían respuestas al API geográfico.

En modo de prueba, SQLite conserva borradores, respuestas confirmadas, evaluaciones, razones, fechas, revocaciones y respuestas de webhook. Una transacción asocia la confirmación al update. El almacenamiento local de Cloud Run puede desaparecer al reiniciar y no se comparte entre instancias. Los mensajes repetidos y las revocaciones solo se reconocen en el mismo almacén. No hay integración de solicitudes reales. Consulta el [contrato operacional](../../docs/FRONTEND_INTEGRATION.md). `portal_contract.py` describe restricciones de entrada y confirmación del futuro portal y está excluido de la imagen del bot.

## Pruebas y actualización

Ejecutar desde la raíz. Las pruebas usan SQLite temporal, identidades ficticias y HTTP simulado.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python -m scripts.deployment.configure_telegram_commands
```

La segunda orden solo valida la lista de probadores del servicio y muestra cantidades. Actualizar primero el API privado y luego el bot. Se mantienen las identidades, permisos, secretos y variables existentes. El webhook actual debe aceptar `message` y `callback_query`.

```sh
gcloud run deploy transparentes-api --project=archivo-nacion --region=us-east1 --source=services/map_api
gcloud run deploy transparentes-telegram --project=archivo-nacion --region=us-east1 --source=services/telegram_bot
.venv/bin/python scripts/deployment/configure_telegram_commands.py --apply
```

`--apply` usa la sesión local de gcloud para leer desde Secret Manager el secreto existente `transparentes-telegram-token`, sin imprimirlo. Configura el menú ciudadano por defecto, añade comandos de equipo solo en los chats privados autorizados y actualiza la descripción y el botón de comandos. La lista se obtiene de la variable del servicio, sin introducir IDs en el código. Para borrar un alcance anterior usa `--apply --remove-chat ID` una vez retirado ese ID de la autorización. El menú del cliente puede conservar opciones antiguas hasta que se actualice. El servidor comprueba el acceso en cada consulta.

El despliegue ordinario dirige tráfico a la nueva revisión según la política del servicio. Para pruebas previas sin tráfico, sigue la guía de revisión privada. Verifica `/menu` en un chat de prueba, `/admin` con y sin autorización, y la cancelación de un borrador. Para volver a una revisión previa, usa `gcloud run services update-traffic "$SERVICE" --project=archivo-nacion --region=us-east1 --to-revisions="$PREVIOUS_REVISION=100"` con el nombre y revisión correspondientes.
