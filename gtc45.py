"""
gtc45.py — Valoración de riesgos según la GTC 45 (segunda actualización, 2012).

Implementa el método de evaluación cuantitativa del Anexo A:

    NP = ND x NE          (Nivel de Probabilidad)
    NR = NP x NC          (Nivel de Riesgo)

y la interpretación de NR en niveles I, II, III y IV con su aceptabilidad.

Uso rápido:
    >>> from gtc45 import evaluar
    >>> r = evaluar("MA", "EE", "M")
    >>> r.nr, r.nivel_riesgo, r.aceptabilidad
    (1000, 'I', 'No Aceptable')

Autor: material de formación en SST. Licencia MIT.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, asdict, field
from typing import Iterable

# --------------------------------------------------------------------------
# Tablas del Anexo A de la GTC 45
# --------------------------------------------------------------------------

#: Nivel de Deficiencia. "B" (Bajo) no recibe valor numérico en la guía.
NIVEL_DEFICIENCIA: dict[str, dict] = {
    "MA": {"valor": 10, "nombre": "Muy Alto",
           "criterio": "Se han detectado peligros que determinan como posible la "
                       "generación de incidentes, o la eficacia del conjunto de "
                       "medidas preventivas existentes es nula o no existen."},
    "A": {"valor": 6, "nombre": "Alto",
          "criterio": "Se han detectado algunos peligros que pueden dar lugar a "
                      "incidentes significativos, o la eficacia del conjunto de "
                      "medidas preventivas existentes es baja."},
    "M": {"valor": 2, "nombre": "Medio",
          "criterio": "Se han detectado peligros que pueden dar lugar a incidentes "
                      "poco significativos o de menor importancia, o la eficacia "
                      "del conjunto de medidas preventivas existentes es moderada."},
    "B": {"valor": 0, "nombre": "Bajo",
          "criterio": "No se ha detectado peligro alguno o la eficacia del conjunto "
                      "de medidas preventivas existentes es alta, o ambos. El riesgo "
                      "está controlado. No se asigna valor."},
}

#: Nivel de Exposición.
NIVEL_EXPOSICION: dict[str, dict] = {
    "EC": {"valor": 4, "nombre": "Continua",
           "criterio": "La situación de exposición se presenta sin interrupción o "
                       "varias veces con tiempo prolongado durante la jornada."},
    "EF": {"valor": 3, "nombre": "Frecuente",
           "criterio": "La situación de exposición se presenta varias veces durante "
                       "la jornada laboral por tiempos cortos."},
    "EO": {"valor": 2, "nombre": "Ocasional",
           "criterio": "La situación de exposición se presenta alguna vez durante la "
                       "jornada laboral y por un periodo de tiempo corto."},
    "EE": {"valor": 1, "nombre": "Esporádica",
           "criterio": "La situación de exposición se presenta de manera eventual."},
}

#: Nivel de Consecuencia (daño más grave razonablemente esperable).
NIVEL_CONSECUENCIA: dict[str, dict] = {
    "M": {"valor": 100, "nombre": "Mortal o Catastrófico",
          "criterio": "Muerte(s)."},
    "MG": {"valor": 60, "nombre": "Muy Grave",
           "criterio": "Lesiones o enfermedades graves irreparables "
                       "(incapacidad permanente parcial o invalidez)."},
    "G": {"valor": 25, "nombre": "Grave",
          "criterio": "Lesiones o enfermedades con incapacidad laboral temporal."},
    "L": {"valor": 10, "nombre": "Leve",
          "criterio": "Lesiones o enfermedades que no requieren incapacidad."},
}

#: Interpretación del Nivel de Probabilidad (rangos inclusivos).
RANGOS_NP: list[tuple[int, int, str, str]] = [
    (24, 40, "MA", "Situación deficiente con exposición continua o muy deficiente "
                   "con exposición frecuente. Normalmente la materialización del "
                   "riesgo ocurre con frecuencia."),
    (10, 20, "A", "Situación deficiente con exposición frecuente u ocasional, o "
                  "situación muy deficiente con exposición ocasional o esporádica. "
                  "La materialización del riesgo es posible que suceda varias veces "
                  "en la vida laboral."),
    (6, 8, "M", "Situación deficiente con exposición esporádica, o situación "
                "mejorable con exposición continuada o frecuente. Es posible que "
                "suceda el daño alguna vez."),
    (2, 4, "B", "Situación mejorable con exposición ocasional o esporádica, o "
                "situación sin anomalía destacable con cualquier nivel de "
                "exposición. No es esperable que se materialice el riesgo, aunque "
                "puede ser concebible."),
]

#: Interpretación del Nivel de Riesgo (rangos inclusivos).
RANGOS_NR: list[tuple[int, int, str, str, str]] = [
    (600, 4000, "I", "No Aceptable",
     "Situación crítica. Suspender actividades hasta que el riesgo esté bajo "
     "control. Intervención urgente."),
    (150, 500, "II", "No Aceptable o Aceptable con control específico",
     "Corregir y adoptar medidas de control de inmediato. Sin embargo, suspenda "
     "actividades si el nivel de riesgo está por encima o igual a 360."),
    (40, 120, "III", "Mejorable",
     "Mejorar si es posible. Sería conveniente justificar la intervención y su "
     "rentabilidad."),
    (0, 20, "IV", "Aceptable",
     "Mantener las medidas de control existentes, pero se deberían considerar "
     "soluciones o mejoras y se deben hacer comprobaciones periódicas."),
]

#: Clasificación de peligros (Anexo A, tabla de peligros).
CLASIFICACION_PELIGROS: dict[str, list[str]] = {
    "Biológico": ["Virus", "Bacterias", "Hongos", "Ricketsias", "Parásitos",
                  "Picaduras", "Mordeduras", "Fluidos o excrementos"],
    "Físico": ["Ruido", "Iluminación", "Vibración", "Temperaturas extremas",
               "Presión atmosférica", "Radiaciones ionizantes",
               "Radiaciones no ionizantes"],
    "Químico": ["Polvos orgánicos e inorgánicos", "Fibras", "Líquidos (nieblas y rocíos)",
                "Gases y vapores", "Humos metálicos y no metálicos",
                "Material particulado"],
    "Psicosocial": ["Gestión organizacional", "Características de la organización del trabajo",
                    "Características del grupo social de trabajo",
                    "Condiciones de la tarea", "Interfase persona-tarea",
                    "Jornada de trabajo"],
    "Biomecánico": ["Postura (prolongada, mantenida, forzada, antigravitacional)",
                    "Esfuerzo", "Movimiento repetitivo",
                    "Manipulación manual de cargas"],
    "Condiciones de seguridad": ["Mecánico", "Eléctrico", "Locativo", "Tecnológico",
                                 "Accidentes de tránsito", "Públicos",
                                 "Trabajo en alturas", "Espacios confinados"],
    "Fenómenos naturales": ["Sismo", "Terremoto", "Vendaval", "Inundación",
                            "Derrumbe", "Precipitaciones"],
}

#: Jerarquía de controles (de mayor a menor eficacia).
JERARQUIA_CONTROLES: list[tuple[str, str]] = [
    ("Eliminación", "Modificar el diseño para eliminar el peligro."),
    ("Sustitución", "Reemplazar por un material o proceso menos peligroso."),
    ("Controles de ingeniería", "Aislamiento, encerramiento, guardas, ventilación."),
    ("Controles administrativos y señalización",
     "Procedimientos, permisos de trabajo, rotación, capacitación, demarcación."),
    ("Equipos de protección personal", "Última barrera. Nunca sustituye a las anteriores."),
]


class ErrorGTC45(ValueError):
    """Se levanta cuando una sigla no pertenece a las tablas de la guía."""


@dataclass(frozen=True)
class Valoracion:
    """Resultado completo de la valoración de un riesgo."""

    nd: int
    nd_sigla: str
    nd_nombre: str
    ne: int
    ne_sigla: str
    ne_nombre: str
    np: int
    nivel_probabilidad: str
    interpretacion_np: str
    nc: int
    nc_sigla: str
    nc_nombre: str
    nr: int
    nivel_riesgo: str
    aceptabilidad: str
    intervencion: str
    significativo: bool = True
    advertencias: list[str] = field(default_factory=list)

    def como_dict(self) -> dict:
        return asdict(self)

    def __str__(self) -> str:  # pragma: no cover - salida de consola
        return (f"ND {self.nd} x NE {self.ne} = NP {self.np} ({self.nivel_probabilidad})  |  "
                f"NP {self.np} x NC {self.nc} = NR {self.nr}  ->  "
                f"Nivel {self.nivel_riesgo} · {self.aceptabilidad}")


def _buscar(sigla: str, tabla: dict, etiqueta: str) -> dict:
    clave = (sigla or "").strip().upper()
    if clave not in tabla:
        validas = ", ".join(tabla)
        raise ErrorGTC45(f"{etiqueta} '{sigla}' no existe. Use una de: {validas}.")
    return tabla[clave] | {"sigla": clave}


def interpretar_np(np: int) -> tuple[str, str]:
    """Devuelve (nivel, interpretación) del Nivel de Probabilidad."""
    if np == 0:
        return "B", ("Nivel de deficiencia Bajo: el riesgo está controlado. "
                     "La guía no asigna valor y el riesgo se considera no significativo.")
    for minimo, maximo, nivel, texto in RANGOS_NP:
        if minimo <= np <= maximo:
            return nivel, texto
    raise ErrorGTC45(f"NP={np} está fuera de los rangos de la GTC 45.")


def interpretar_nr(nr: int) -> tuple[str, str, str]:
    """Devuelve (nivel romano, aceptabilidad, significado/intervención) del NR."""
    for minimo, maximo, nivel, aceptabilidad, intervencion in RANGOS_NR:
        if minimo <= nr <= maximo:
            return nivel, aceptabilidad, intervencion
    if 20 < nr < 40:
        # Zona sin cobertura formal en la tabla; se asimila al nivel más exigente.
        return "III", "Mejorable", RANGOS_NR[2][4]
    raise ErrorGTC45(f"NR={nr} está fuera de los rangos de la GTC 45.")


def evaluar(nd_sigla: str, ne_sigla: str, nc_sigla: str) -> Valoracion:
    """Valora un riesgo a partir de las siglas de ND, NE y NC.

    Args:
        nd_sigla: MA, A, M o B.
        ne_sigla: EC, EF, EO o EE.
        nc_sigla: M, MG, G o L.

    Returns:
        Una :class:`Valoracion` con NP, NR, nivel, aceptabilidad e intervención.
    """
    nd = _buscar(nd_sigla, NIVEL_DEFICIENCIA, "Nivel de Deficiencia")
    ne = _buscar(ne_sigla, NIVEL_EXPOSICION, "Nivel de Exposición")
    nc = _buscar(nc_sigla, NIVEL_CONSECUENCIA, "Nivel de Consecuencia")

    np_valor = nd["valor"] * ne["valor"]
    np_nivel, np_texto = interpretar_np(np_valor)
    nr_valor = np_valor * nc["valor"]
    nr_nivel, aceptabilidad, intervencion = interpretar_nr(nr_valor)

    advertencias: list[str] = []
    if nd["valor"] == 0:
        advertencias.append(
            "El ND Bajo no recibe valor numérico: el riesgo se considera no "
            "significativo, pero deben mantenerse y verificarse los controles."
        )
    if nr_valor >= 360:
        advertencias.append(
            "NR mayor o igual a 360: suspenda la actividad hasta implementar controles."
        )
    if nc["sigla"] == "M" and nr_nivel != "I":
        advertencias.append(
            "La peor consecuencia es la muerte: revise la aceptabilidad aunque el "
            "nivel de riesgo no sea I."
        )

    return Valoracion(
        nd=nd["valor"], nd_sigla=nd["sigla"], nd_nombre=nd["nombre"],
        ne=ne["valor"], ne_sigla=ne["sigla"], ne_nombre=ne["nombre"],
        np=np_valor, nivel_probabilidad=np_nivel, interpretacion_np=np_texto,
        nc=nc["valor"], nc_sigla=nc["sigla"], nc_nombre=nc["nombre"],
        nr=nr_valor, nivel_riesgo=nr_nivel, aceptabilidad=aceptabilidad,
        intervencion=intervencion, significativo=nd["valor"] != 0,
        advertencias=advertencias,
    )


# --------------------------------------------------------------------------
# Matriz de identificación de peligros y valoración de riesgos (Anexo B)
# --------------------------------------------------------------------------

COLUMNAS_MATRIZ = [
    "Proceso", "Zona / Lugar", "Actividad", "Tarea", "Rutinaria (Sí/No)",
    "Peligro - Descripción", "Peligro - Clasificación", "Efectos posibles",
    "Control existente - Fuente", "Control existente - Medio",
    "Control existente - Individuo",
    "ND", "NE", "NP", "Interpretación NP", "NC", "NR", "Interpretación NR",
    "Aceptabilidad del riesgo", "N.º expuestos", "Peor consecuencia",
    "Requisito legal específico (Sí/No)",
    "Medida - Eliminación", "Medida - Sustitución",
    "Medida - Controles de ingeniería",
    "Medida - Controles administrativos / señalización",
    "Medida - Equipos de protección personal",
]


@dataclass
class FilaMatriz:
    proceso: str
    zona: str
    actividad: str
    tarea: str
    peligro: str
    clasificacion: str
    efectos: str
    nd: str
    ne: str
    nc: str
    rutinaria: str = "Sí"
    control_fuente: str = "Ninguno"
    control_medio: str = "Ninguno"
    control_individuo: str = "Ninguno"
    expuestos: int = 1
    peor_consecuencia: str = ""
    requisito_legal: str = "No"
    eliminacion: str = ""
    sustitucion: str = ""
    ingenieria: str = ""
    administrativos: str = ""
    epp: str = ""

    @property
    def valoracion(self) -> Valoracion:
        return evaluar(self.nd, self.ne, self.nc)

    def como_lista(self) -> list:
        v = self.valoracion
        return [
            self.proceso, self.zona, self.actividad, self.tarea, self.rutinaria,
            self.peligro, self.clasificacion, self.efectos,
            self.control_fuente, self.control_medio, self.control_individuo,
            v.nd, v.ne, v.np, v.nivel_probabilidad, v.nc, v.nr, v.nivel_riesgo,
            v.aceptabilidad, self.expuestos,
            self.peor_consecuencia or v.nc_nombre, self.requisito_legal,
            self.eliminacion, self.sustitucion, self.ingenieria,
            self.administrativos, self.epp,
        ]


def matriz_a_csv(filas: Iterable[FilaMatriz], ruta: str | None = None) -> str:
    """Exporta las filas a CSV (separador ';', BOM para abrir bien en Excel)."""
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";", quoting=csv.QUOTE_MINIMAL)
    escritor.writerow(COLUMNAS_MATRIZ)
    for fila in filas:
        escritor.writerow(fila.como_lista())
    contenido = buffer.getvalue()
    if ruta:
        with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
            archivo.write(contenido)
    return contenido


def priorizar(filas: Iterable[FilaMatriz]) -> list[FilaMatriz]:
    """Ordena las filas de mayor a menor Nivel de Riesgo."""
    return sorted(filas, key=lambda f: f.valoracion.nr, reverse=True)


if __name__ == "__main__":  # pragma: no cover
    ejemplo = FilaMatriz(
        proceso="Mantenimiento", zona="Bloque A - pasillo", actividad="Cambio de luminarias",
        tarea="Ascenso a escalera de tijera (2,6 m)", peligro="Trabajo en alturas sin protección contra caídas",
        clasificacion="Condiciones de seguridad", efectos="Fractura, trauma craneoencefálico, muerte",
        nd="MA", ne="EE", nc="M", expuestos=2, requisito_legal="Sí",
        ingenieria="Instalar puntos de anclaje certificados",
        administrativos="Permiso de trabajo en alturas y certificación del personal",
        epp="Arnés de cuerpo entero con eslinga de absorción de choque",
    )
    print(ejemplo.valoracion)
    print()
    print(matriz_a_csv([ejemplo])[:400], "...")
