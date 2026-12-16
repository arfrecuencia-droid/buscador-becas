# Buscador de becas e inscritos

Dos modos de uso:

## 1. Publicado en internet (búsqueda diaria)

- `buscar_diario.py` recorre las fuentes una vez por día y guarda `docs/resultados.json`.
- GitHub Actions lo corre todos los días (`.github/workflows/buscar.yml`) y publica el resultado.
- `docs/index.html` (GitHub Pages) muestra las novedades con filtros por categoría, fuente y palabra. Tu lista de seguimiento queda en el navegador de cada persona.

Para probar el script a mano (desde la carpeta del proyecto):

```powershell
python buscar_diario.py
```

## 2. En tu PC o celular (búsqueda en vivo)

Desde la carpeta del proyecto:

```powershell
python server.py
```

- En la PC: http://127.0.0.1:8080
- Para el celular (misma Wi-Fi): `python server.py --red`, y abrir `http://<IP de tu PC>:8080` en el celular. La IP se ve con `ipconfig`.

Con el servidor, además aparece el botón "Buscar en portales", que consulta las fuentes en el momento.

Por seguridad el servidor solo escucha en tu PC, salvo que uses `--red`. Ver `SEGURIDAD.md`.

## Personalización

- `perfil.json` (solo local, no se sube al repositorio): palabras que suben en el orden de los resultados. Sin ese archivo, no hay orden por afinidad.
- `server.py`, lista `FUENTES`: sitios que se consultan. Solo agregar links de listados verificados.
- `CATEGORIAS` en `server.py`: categorías con que se etiquetan los resultados.

## Notas

- Los resultados traen título y link. Fechas y requisitos los cargás vos al agregar la convocatoria.
- Las fuentes que no responden se muestran como "sin respuesta"; no detienen la búsqueda.
- Los datos de seguimiento (estados, borradores, datos personales) se guardan solo en el navegador. Exportá la copia de seguridad desde "Mis datos".
