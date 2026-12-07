# Malla IC — Ingeniería Civil (Universidad de Lima)

Aplicación web para seguir la malla curricular: mapa de prerrequisitos, notas y evaluaciones, ruta crítica, planificador de matrícula y sílabos 2026-2.

- Abre `malla_curricular.html` (o la página publicada). Funciona sin conexión e instalable como app.
- **Tus datos se guardan solo en tu navegador** (`localStorage`). Usa *Exportar copia* / *Importar copia* del menú para pasarlos a otro dispositivo.
- `data/silabos-2026-2.*`: datos extraídos de los sílabos oficiales; se regeneran con `python -I data/extraer_silabos.py <carpeta_pdfs> <salida.json> <salida.js>`.
- `data/personal.js` (opcional, no incluido): si existe, la app copia una vez esos datos personales al navegador.
