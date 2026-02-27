# Herramienta: Simplificador de Notas Técnicas

Esta herramienta convierte notas o informes técnicos en un texto claro y entendible para personas sin perfil técnico.

## Problema que resuelve
Los informes técnicos suelen incluir jerga, siglas y detalles de implementación que dificultan su lectura para audiencias no técnicas. Esto provoca:

- Pérdida de contexto.
- Mala interpretación de riesgos o decisiones.
- Baja adopción de recomendaciones técnicas.

## Solución propuesta
El proyecto ofrece dos formas de uso:

1. **CLI (`simplificador_notas.py`)** para automatización por comandos.
2. **Interfaz web (`interfaz_web.py`)** para usuarios que prefieren copiar/pegar texto, importar archivo local o cargar notas desde URL.

En ambos casos puedes usar:
- **DeepSeek** (si hay `DEEPSEEK_API_KEY`).
- **OpenAI** (si hay `OPENAI_API_KEY`).
- **Modo local integrado** sin API.

## Requisitos
- Python 3.9+
- Para API DeepSeek: variable `DEEPSEEK_API_KEY`.
- Para API OpenAI: variable `OPENAI_API_KEY`.

## Archivo de prueba por defecto
La CLI usa por defecto `ejemplos/notas_tecnicas.md` como entrada y `ejemplos/informe_simple.md` como salida.

```bash
python simplificador_notas.py --proveedor local
```

Si quieres, puedes cambiar a cualquier otro archivo con `--input` y `--output`.

## Uso por interfaz gráfica (web)
Lanza el servidor local:

```bash
python interfaz_web.py --host 0.0.0.0 --port 8000
```

Abre en tu navegador: `http://localhost:8000`

### Flujo de uso en la interfaz
- **Pegar texto**: escribe o pega notas técnicas en el textarea.
- **Importar archivo**: usa el selector de archivo (`.txt`/`.md`) y se cargará automáticamente en el textarea.
- **Cargar URL**: pega una URL con contenido textual y pulsa **Cargar URL**.
- Ajusta audiencia/proveedor/temperatura y pulsa **Simplificar**.

## Uso rápido CLI
### Opción A: DeepSeek
```bash
python simplificador_notas.py \
  --input ejemplos/notas_tecnicas.md \
  --output ejemplos/informe_simple.md \
  --audiencia "equipo de negocio" \
  --proveedor deepseek
```

### Opción B: automático (DeepSeek -> OpenAI -> local)
```bash
python simplificador_notas.py \
  --input ejemplos/notas_tecnicas.md \
  --output ejemplos/informe_simple.md \
  --audiencia "dirección" \
  --proveedor auto
```

### Opción C: local integrado (sin claves)
```bash
python simplificador_notas.py \
  --input ejemplos/notas_tecnicas.md \
  --output ejemplos/informe_simple_local.md \
  --proveedor local
```

### Opción D: dry-run / solo prompt (depuración sin API)
```bash
python simplificador_notas.py \
  --dry-run \
  --output ejemplos/prompt_debug.md
```

También puedes usar `--solo-prompt` como alias de `--dry-run`.

## Opciones CLI
- `--input`: archivo de entrada (`.txt` o `.md`).
- `--output`: archivo de salida en Markdown.
- `--audiencia`: define el perfil lector.
- `--proveedor`: `auto`, `deepseek`, `openai`, `local`.
- `--modelo`: modelo a usar (si no se indica, se usa el predeterminado del proveedor).
- `--temperatura`: valor entre `0` y `1` (validado por la CLI).
- `--sin-fallback-local`: si falla la API, corta con error en vez de usar modo local.
- `--dry-run` / `--solo-prompt`: genera solo el prompt para depuración.

## Validación de calidad de salida
Antes de guardar el resultado final, la herramienta verifica:

- Que existan todas las secciones Markdown obligatorias.
- Que la tabla de riesgos y la de glosario tengan cabeceras correctas.
- Que la longitud mínima de salida sea razonable.

Si el resultado de API no cumple calidad, se intenta fallback al modo local (salvo si usas `--sin-fallback-local`).

## Pruebas unitarias automatizadas
Se incluyen tests unitarios para:

- Construcción de prompts.
- Validaciones (`--temperatura`, estructura de salida).
- Errores esperados (credenciales/proveedor).
- Modo `dry-run`.
- Simplificación local vía API interna (`simplify_text`).

Ejecución:

```bash
python3 -m unittest -v tests/test_simplificador_notas.py
```

## Limitaciones
- El modo API depende de conectividad y credenciales.
- La carga por URL espera contenido de texto accesible públicamente.
- El modo local integrado no reemplaza un LLM avanzado, pero garantiza continuidad operativa cuando la API no está disponible.
