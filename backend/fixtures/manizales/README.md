# Fixtures sintéticos de Manizales (17001)

Todos los registros, identidades, programas y entregas son ficticios. Los CSV siguen el [formato de Pereira](../pereira/README.md).

| Lote | Filas | Primera carga | Repetición | Rechazadas |
| --- | ---: | --- | --- | ---: |
| `municipal.csv` | 6 | 6 creadas | 6 sin cambios | 0 |
| `privada.csv` | 2 | 2 creadas | 2 sin cambios | 0 |

`programas.csv` define los programas y sus organizaciones. `resultados-esperados.csv` identifica el resultado por archivo y fila. `entregas.csv` contiene 7 entregas esperadas, con el motivo de resolución cuando corresponde.

Los lotes de ambas ciudades se importan antes de evaluar D1. Los dos bonos de `DEMO-INTERMUNICIPAL-01`, separados por cuatro días, requieren revisión. El bono municipal de Manizales queda pendiente de revisión y sin entrega. Su capacitación en Cali es compatible con ambos bonos por ser otro tipo de apoyo. Véanse los [fixtures de la otra ciudad](../cali/).

| Celda de noviembre de 2026 | Entregas | Comerciantes | COP | D6 |
| --- | ---: | ---: | ---: | --- |
| Bono | 5 | 5 | 750 000 | Publicada |
| Capacitación | 2 | 2 | 160 000 | Suprimida por cantidad de entregas |

`celdas-esperadas.csv` contiene los valores para reconciliación. La integración de estos lotes en `demo seed` se sigue en [#11](https://github.com/andrXco/transparentes/issues/11).
