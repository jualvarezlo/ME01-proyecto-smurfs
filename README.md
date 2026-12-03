# Proyecto de curso — ME01 Modelos Estocásticos 2026-02

**20 % de la nota final (símbolo `PR`).** Grupo 5 · AIMA 4.ª ed. Global, **capítulo 18: Probabilistic
Programming** (pp. 641–668).

| | |
|---|---|
| **Entrega** | **lunes 7 de diciembre de 2026, 8:00 pm**: responder el correo del profesor, solo a él, un integrante por el grupo, con los entregables comprimidos |
| **Enunciado** | [`enunciado.md`](enunciado.md) (copia del correo) |
| **Reglas de fondo** | Lineamientos §3.1.1 (entregables de tarea automatizada) y §3.1.5 (proyecto) |
| **Sustentación** | Probable, a veces en horario extraclase (§3.1.5) |

## Qué pide, en cuatro líneas

1. **Problema** de computación o comunicaciones cuya solución sea **al menos 50 %** técnicas del capítulo 18.
2. **Diseño** en un lenguaje de diseño (UML, flujo, bloques).
3. **Aplicación** propia: un lenguaje de alto nivel en su instalación estándar + **una** librería de
   estructuras de datos. Si el lenguaje o la librería ya traen el algoritmo, **no se puede usar**: se
   implementa desde cero. Cualquier otra herramienta requiere permiso del profesor, y nunca una que ya
   resuelva el problema (nada de PyMC, Stan, Pyro, BLOG, NumPyro…).
4. **Pruebas** en varios escenarios representativos, con análisis (mínimo 3 documentados).

## Mapa

```
proyecto/
├── README.md            ← este archivo
├── enunciado.md         correo del profesor
├── propuesta.md         alcance, modelo, escenarios y hallazgos (nota del grupo, no es entregable)
├── codigo/              la aplicación: Python, solo biblioteca estándar
│   ├── README.md        cómo correr todo y resultados
│   ├── ARQUITECTURA.md  módulos, modelo, algoritmos, datos y decisiones
│   └── resultados/      tablas de los escenarios e identidad sobre datos reales
├── fuentes/             material del libro (fuera de git)
│   └── cap-18-probabilistic-programming.txt → ../produccion-audiovisual/capitulo-18/
└── entregables/         lo que va al correo, un literal por carpeta
    ├── README.md        tabla de entregables y nombres de archivo
    ├── autores.md       integrantes y roles
    ├── correo-entrega.md lista de lo que lleva el correo
    ├── a-marco-teorico/
    ├── b-problema/
    ├── c-diseno/
    ├── d-codigo/
    ├── e-manuales/
    └── f-experimentacion/
```

## Avance

- [x] Integrantes: los mismos 6 de la producción audiovisual (confirmado 30 nov)
- [x] Problema: emparejamiento y detección de smurfs en un MOBA 5v5 como modelo de universo abierto ([`propuesta.md`](propuesta.md), 30 nov)
- [x] Lenguaje: Python, biblioteca estándar (librería de estructuras de datos: ninguna)
- [x] Código: motor probabilístico, simulador, Elo, calificación bayesiana, identidad, descarga de datos reales; 54 pruebas
- [x] Escenarios corridos con 5 semillas: 1 a 4 en simulación, más identidad sobre datos reales de NA ([`codigo/resultados/`](codigo/resultados/))
- [x] Documentación técnica del código ([`codigo/ARQUITECTURA.md`](codigo/ARQUITECTURA.md))
- [x] Permiso para matplotlib, solo para graficar (autorizado el 2 dic)
- [x] Figuras del literal f: [`codigo/resultados/figuras/`](codigo/resultados/figuras/) (PNG y PDF)

Documentos, los escribe el grupo:

- [ ] a. Marco teórico
- [ ] b. Descripción y justificación del problema
- [ ] c. Diseño
- [ ] d. Empaquetar el código + tabla de versiones
- [ ] e. Manual de usuario y manual técnico
- [ ] f. Documento de experimentación y análisis (los resultados ya están)
- [ ] Título + resumen ≤ 250 palabras + roles
- [ ] Empaquetar y responder el correo antes del lun 7 dic, 8:00 pm

## Regla de IA

§3.3.2: ningún motor de IA para actividades del curso sin una excepción escrita del profesor. **El grupo
tiene la excepción para el proyecto** (confirmado 30 nov). La restricción de herramientas sigue igual:
librería estándar + una de estructuras de datos, algoritmos del capítulo desde cero.
