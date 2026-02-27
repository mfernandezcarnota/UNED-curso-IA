#!/usr/bin/env python3
"""Interfaz web local para simplificar notas técnicas (pegar texto, archivo o URL)."""

from __future__ import annotations

import argparse
import html
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import simplificador_notas as sn


HTML_TEMPLATE = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Simplificador de Notas Técnicas</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 24px; background: #f7f9fc; color: #222; }}
    .card {{ background: white; border-radius: 10px; padding: 16px; margin-bottom: 16px; box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
    textarea {{ width: 100%; min-height: 220px; }}
    input[type=text], select {{ width: 100%; padding: 8px; margin: 4px 0 10px; }}
    button {{ padding: 10px 14px; margin-right: 8px; cursor: pointer; }}
    .row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
    .warn {{ color: #8a5a00; }}
    .err {{ color: #9f1239; white-space: pre-wrap; }}
    pre {{ background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 8px; overflow-x: auto; }}
  </style>
</head>
<body>
  <h1>Simplificador de Notas Técnicas</h1>
  <p>Pega notas técnicas, importa un archivo local o carga texto desde URL.</p>

  <div class="card">
    <form method="post">
      <div class="row">
        <div>
          <label>Audiencia</label>
          <input type="text" name="audiencia" value="{audiencia}" />
        </div>
        <div>
          <label>Proveedor</label>
          <select name="proveedor">
            {provider_options}
          </select>
        </div>
      </div>

      <div class="row">
        <div>
          <label>Modelo (opcional)</label>
          <input type="text" name="modelo" value="{modelo}" placeholder="deepseek-chat / gpt-4o-mini" />
        </div>
        <div>
          <label>Temperatura (0..1)</label>
          <input type="text" name="temperatura" value="{temperatura}" />
        </div>
      </div>

      <label>URL de notas (opcional)</label>
      <input type="text" name="url" value="{url_value}" placeholder="https://ejemplo.com/notas.txt" />

      <label>Importar archivo local (.txt/.md)</label>
      <input type="file" id="archivoLocal" accept=".txt,.md" />

      <label>Texto de notas técnicas</label>
      <textarea name="texto" id="texto">{texto}</textarea>

      <p>
        <button type="submit" name="accion" value="cargar_url">Cargar URL</button>
        <button type="submit" name="accion" value="simplificar">Simplificar</button>
      </p>
    </form>
  </div>

  <div class="card">
    <h3>Mensajes</h3>
    <div class="{msg_class}">{mensaje}</div>
  </div>

  <div class="card">
    <h3>Resultado</h3>
    <pre>{resultado}</pre>
  </div>

<script>
  const input = document.getElementById('archivoLocal');
  const texto = document.getElementById('texto');
  input.addEventListener('change', (ev) => {{
    const file = ev.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {{ texto.value = reader.result || ''; }};
    reader.readAsText(file, 'utf-8');
  }});
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        self._render()

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        data = urllib.parse.parse_qs(raw)

        texto = data.get("texto", [""])[0]
        audiencia = data.get("audiencia", ["personas sin formación técnica"])[0]
        proveedor = data.get("proveedor", ["local"])[0]
        modelo = data.get("modelo", [""])[0]
        temperatura_str = data.get("temperatura", ["0.2"])[0]
        url_value = data.get("url", [""])[0]
        accion = data.get("accion", ["simplificar"])[0]

        try:
            temperatura = float(temperatura_str)
        except ValueError:
            temperatura = 0.2

        msg = ""
        msg_class = "warn"
        resultado = ""

        if accion == "cargar_url":
            if not url_value.strip():
                msg = "Debes indicar una URL para cargar texto."
                msg_class = "err"
            else:
                try:
                    req = urllib.request.Request(
                        url_value.strip(),
                        headers={"User-Agent": "Mozilla/5.0"},
                        method="GET",
                    )
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        texto = resp.read().decode("utf-8", errors="replace")
                    msg = "Texto cargado desde URL correctamente."
                except (urllib.error.URLError, ValueError) as err:
                    msg = f"No se pudo cargar la URL: {err}"
                    msg_class = "err"
        else:
            if not texto.strip():
                msg = "Debes pegar texto, importar archivo o cargar una URL antes de simplificar."
                msg_class = "err"
            else:
                try:
                    args_mock = argparse.Namespace(temperatura=temperatura)
                    sn.validate_args(args_mock)
                    resultado = sn.simplify_text(
                        texto,
                        audience=audiencia,
                        provider=proveedor,
                        model=modelo,
                        temperature=temperatura,
                    )
                    msg = "Informe generado correctamente."
                except (RuntimeError, ValueError) as err:
                    msg = f"Error al simplificar: {err}"
                    msg_class = "err"

        self._render(
            texto=texto,
            audiencia=audiencia,
            proveedor=proveedor,
            modelo=modelo,
            temperatura=temperatura_str,
            url_value=url_value,
            mensaje=msg,
            msg_class=msg_class,
            resultado=resultado,
        )

    def _render(
        self,
        *,
        texto: str = "",
        audiencia: str = "personas sin formación técnica",
        proveedor: str = "local",
        modelo: str = "",
        temperatura: str = "0.2",
        url_value: str = "",
        mensaje: str = "Completa el formulario y pulsa Simplificar.",
        msg_class: str = "warn",
        resultado: str = "",
    ) -> None:
        options = []
        for value in ["local", "auto", "deepseek", "openai"]:
            selected = "selected" if value == proveedor else ""
            options.append(f'<option value="{value}" {selected}>{value}</option>')

        page = HTML_TEMPLATE.format(
            texto=html.escape(texto),
            audiencia=html.escape(audiencia),
            provider_options="\n".join(options),
            modelo=html.escape(modelo),
            temperatura=html.escape(temperatura),
            url_value=html.escape(url_value),
            mensaje=html.escape(mensaje),
            msg_class=msg_class,
            resultado=html.escape(resultado),
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)


def main() -> int:
    parser = argparse.ArgumentParser(description="Interfaz web del simplificador de notas técnicas.")
    parser.add_argument("--host", default="0.0.0.0", help="Host de escucha")
    parser.add_argument("--port", type=int, default=8000, help="Puerto HTTP")
    args = parser.parse_args()

    server = HTTPServer((args.host, args.port), Handler)
    print(f"UI disponible en http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
