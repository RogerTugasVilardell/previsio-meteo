# previsio-meteo

Dades per al visor de la previsió del temps de Nació Digital.

Cada hora, una acció de GitHub descarrega la predicció general del Servei Meteorològic de Catalunya (Meteocat), publicada com a dades obertes a [analisi.transparenciacatalunya.cat](https://analisi.transparenciacatalunya.cat/Medi-Ambient/Predicci-meteorol-gica-de-Catalunya/tbmx-edrm/about_data) (`https://static-m.meteo.cat/content/opendata/dadesobertes_pg.json`), la transforma amb `transforma.py` i la publica a GitHub Pages:

- `https://rogertugasvilardell.github.io/previsio-meteo/dades.js` (`window.NACIO_METEO={…}`), que carrega el visor;
- `dades.json`, el mateix per revisar-lo;
- `historic/AAAAMMDD-HHMM.json`, una còpia del fitxer original cada vegada que canvia.

Per provar-ho en local: `python3 transforma.py` (o `python3 transforma.py fitxer.json`). Només fa servir la biblioteca estàndard de Python.

Font de les dades: Servei Meteorològic de Catalunya.
