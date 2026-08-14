# GTC 45 · Taller de identificación de peligros y valoración de riesgos

Actividad formativa interactiva para aplicar la **Guía Técnica Colombiana 45** (segunda
actualización, 2012) en Seguridad y Salud en el Trabajo. Incluye una aplicación web sin
dependencias, una librería Python con la misma lógica de cálculo y el material impreso
para llevar el taller a un aula o a una capacitación de brigada.

> Herramienta pedagógica. No reemplaza la valoración de un profesional con licencia en SST
> ni el cumplimiento del Decreto 1072 de 2015 y la Resolución 0312 de 2019.

---

## Qué hay aquí

| Ruta | Qué es |
|---|---|
| `index.html` | Aplicación web autocontenida: referencia, calculadora, siete casos con clave y matriz IPEVR exportable a CSV. Se abre con doble clic, sin servidor ni internet. |
| `src/gtc45.py` | Librería Python: tablas del Anexo A, `evaluar()`, `FilaMatriz` y exportación de la matriz a CSV. |
| `tests/test_gtc45.py` | 32 pruebas de la lógica de valoración (`pytest`). |
| `docs/guia_docente.md` | Guion de la sesión de 2 horas, clave de respuestas y rúbrica de evaluación. |
| `docs/taller_impreso.md` | Hoja de trabajo para estudiantes, sin claves. Imprimible. |
| `data/matriz_plantilla.csv` | Plantilla de matriz IPEVR con todas las columnas del Anexo B. |

## Cómo se usa

**Como actividad en clase** — abra `index.html` en cualquier navegador, o publíquelo con
GitHub Pages (*Settings → Pages → Deploy from a branch → main / root*). Queda disponible en
`https://<usuario>.github.io/<repositorio>/`.

**Como librería**

```bash
git clone https://github.com/<usuario>/gtc45-sst-taller.git
cd gtc45-sst-taller
python src/gtc45.py          # imprime un ejemplo resuelto
pip install pytest && pytest -q
```

```python
from gtc45 import evaluar, FilaMatriz, matriz_a_csv

r = evaluar("MA", "EE", "M")
print(r.nr, r.nivel_riesgo, r.aceptabilidad)
# 1000 I No Aceptable

fila = FilaMatriz(
    proceso="Mantenimiento", zona="Bloque A", actividad="Cambio de luminarias",
    tarea="Ascenso a escalera (2,6 m)", peligro="Trabajo en alturas sin protección",
    clasificacion="Condiciones de seguridad", efectos="Fractura, muerte",
    nd="MA", ne="EE", nc="M",
)
matriz_a_csv([fila], ruta="matriz.csv")
```

## El método en dos multiplicaciones

```
NP = ND × NE          NR = NP × NC
```

| Sigla | Qué mide | Valores |
|---|---|---|
| **ND** Nivel de deficiencia | Eficacia de los controles existentes | Muy alto 10 · Alto 6 · Medio 2 · Bajo sin valor |
| **NE** Nivel de exposición | Tiempo frente al peligro | Continua 4 · Frecuente 3 · Ocasional 2 · Esporádica 1 |
| **NC** Nivel de consecuencia | Peor daño razonablemente esperable | Mortal 100 · Muy grave 60 · Grave 25 · Leve 10 |

| Nivel de riesgo | NR | Aceptabilidad | Acción |
|---|---|---|---|
| **I** | 600 – 4000 | No aceptable | Situación crítica: suspender hasta controlar |
| **II** | 150 – 500 | No aceptable o aceptable con control específico | Corregir de inmediato; suspender si NR ≥ 360 |
| **III** | 40 – 120 | Mejorable | Mejorar si es posible; justificar la intervención |
| **IV** | ≤ 20 | Aceptable | Mantener controles y verificar periódicamente |

Cuando el ND es **Bajo**, la guía no asigna valor: el riesgo se declara *no significativo*,
lo que no significa que desaparezca. Los controles se mantienen y se verifican.

## Detalles de implementación

- Sin dependencias en tiempo de ejecución: HTML, CSS y JavaScript en un solo archivo; Python
  con librería estándar.
- Los motores de cálculo de `index.html` y `src/gtc45.py` producen resultados idénticos en
  las 64 combinaciones posibles de ND × NE × NC.
- El CSV se exporta con separador `;` y BOM UTF-8 para abrirse correctamente en Excel en
  configuración regional colombiana.
- Sin almacenamiento en el navegador: lo que se registra en la matriz vive en la sesión y se
  conserva descargando el CSV.

## Cómo subirlo a GitHub

Cree un repositorio vacío en GitHub (sin README, sin licencia) y desde la carpeta del proyecto:

```bash
git init
git add .
git commit -m "Taller GTC 45: app web, librería Python y material de la sesión"
git branch -M main
git remote add origin https://github.com/<usuario>/gtc45-sst-taller.git
git push -u origin main
```

Luego active **Settings → Pages → Deploy from a branch → main / (root)** para que la actividad
quede publicada y sus participantes entren desde el celular con un enlace. Al hacer *push*,
la acción de `.github/workflows/pruebas.yml` ejecuta las pruebas automáticamente.

## Contribuir

Los casos del taller viven en la constante `CASOS` de `index.html`. Para aportar uno nuevo,
incluya `clave`, la justificación de cada campo en `porque` y una `leccion` que nombre el
error conceptual que el caso busca corregir.

## Licencia

MIT. Los contenidos técnicos se basan en la GTC 45 del ICONTEC; la norma es propiedad de
ICONTEC y este repositorio no la reproduce.
