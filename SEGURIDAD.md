# Seguridad

## Servidor local (`server.py`)

- Por defecto solo escucha en la propia PC (`127.0.0.1`).
- Para abrirlo desde el celular: `python server.py --red`. Queda accesible a cualquiera en la misma red Wi-Fi y **no tiene contraseña**. Usalo solo en tu red de confianza y apagalo al terminar (Ctrl+C).
- Nunca lo uses con `--red` en una Wi-Fi pública.

## Datos personales

- Tus datos de seguimiento (nombre, teléfono, mail, estados, borradores) se guardan solo en el navegador, sin cifrar.
- Hacé una copia de seguridad desde "Mis datos" si los necesitás en otro lado.
- En GitHub Pages, todas las páginas de tu usuario comparten el mismo origen. No publiques otras páginas en ese mismo usuario.

## Links de terceros

- Los resultados apuntan a sitios que no controlamos. Verificá siempre que el dominio sea el oficial.
- Nunca pagues una postulación ni des datos bancarios o de DNI desde un link de la búsqueda.

## Configuración de GitHub (antes de publicar)

1. **Autenticación en dos pasos** en tu cuenta de GitHub (Settings → Password and authentication).
2. **Proteger la rama `main`**: bloquear force push y borrado de la rama. No exigir pull requests, porque la tarea diaria escribe directo en `main` y se bloquearía.
3. **No agregar secretos** al repositorio. La tarea diaria no los necesita.
4. **Permisos de Actions** (Settings → Actions → General): dejar en "Read repository contents" y permitir escritura solo para el workflow de la búsqueda (ya está declarado en `buscar.yml`).
5. **Pages** (Settings → Pages): publicar solo la carpeta `/docs`.
