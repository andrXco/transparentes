# Manifiesto de la demo de tres ciudades

Usa una SQLite nueva, migrada con `alembic upgrade head`, y la configuración local de [ACEPTACION.md](ACEPTACION.md). Los lotes y las entregas son ficticios.

Desde `backend/`, ejecuta:

```powershell
foreach ($city in '66001', '76001', '17001') {
    uv run --locked --offline python -m app.cli demo seed --city $city
    if ($LASTEXITCODE -ne 0) { throw "Falló la carga de $city" }
}
```

Repite el bloque y ejecuta `uv run --locked --offline python -m app.cli analytics refresh`.

| Ciudad y fixtures | Primera carga municipal / privada | Repetición municipal / privada | Entregas |
| --- | --- | --- | ---: |
| [Pereira 66001](../../backend/fixtures/pereira/README.md) | 6 creadas / 9 creadas y 1 rechazada | 6 sin cambios / 9 sin cambios y 1 rechazada | 13 |
| [Cali 76001](../../backend/fixtures/cali/README.md) | 5 creadas / 2 creadas | 5 sin cambios / 2 sin cambios | 7 |
| [Manizales 17001](../../backend/fixtures/manizales/README.md) | 6 creadas / 2 creadas | 6 sin cambios / 2 sin cambios | 7 |

Cada carpeta contiene el catálogo, las dos fuentes, el plan de entregas y los CSV con el resultado por fila y por celda. La repetición conserva los eventos y las entregas.

## Casos para la demo

- Cali entrega `MUN-CAL-0001`. Al cargar Manizales, el bono `MUN-MAN-0001` de la misma identidad ficticia queda registrado sin entrega. Las solicitudes están separadas por cuatro días. La detección registra ambas alertas D1 en la misma transacción y cada entidad resuelve la suya. Tras la primera pasada hay seis alertas. Repetir la carga conserva esas alertas y los eventos de apoyo.
- La capacitación `FON-CAL-0001` pertenece a la misma identidad, se entrega y no genera una alerta D1.
- En Pereira, la corrección del bono se refleja en su monto efectivo y conserva una sola entrega.

## Reconciliación del observatorio

La proyección SQLite contiene siete celdas de noviembre de 2026. Consulta `GET /v1/public/summary?municipality=<DIVIPOLA>` sin autenticación para ver la celda publicada de cada municipio.

| Municipio | Tipo | Entregas | Comerciantes | COP | Resultado público |
| --- | --- | ---: | ---: | ---: | --- |
| 66001 | bono | 6 | 6 | 980 000 | Publicado |
| 66001 | capacitacion | 2 | 2 | 160 000 | Suprimido por entregas |
| 66001 | insumos | 5 | 3 | 300 000 | Suprimido por comerciantes |
| 76001 | bono | 5 | 5 | 750 000 | Publicado |
| 76001 | capacitacion | 2 | 2 | 160 000 | Suprimido por entregas |
| 17001 | bono | 5 | 5 | 750 000 | Publicado |
| 17001 | capacitacion | 2 | 2 | 160 000 | Suprimido por entregas |

La prueba `test_three_city_demo_reconciles_deliveries_and_public_cells` ejecuta la secuencia en una base temporal y compara la proyección y la API con los respectivos `celdas-esperadas.csv`.
