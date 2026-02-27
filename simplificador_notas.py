#!/usr/bin/env python3
"""CLI para simplificar notas técnicas usando LLM externo o un modelo local integrado."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_INPUT_FILE = "ejemplos/notas_tecnicas.md"
DEFAULT_OUTPUT_FILE = "ejemplos/informe_simple.md"

SYSTEM_PROMPT = (
    "Eres un redactor técnico experto en traducción de lenguaje técnico a lenguaje claro. "
    "Tu objetivo es preservar el sentido del contenido original, evitar jerga innecesaria "
    "y explicar el impacto práctico para personas sin formación técnica."
)

REQUIRED_SECTIONS = [
    "## Resumen ejecutivo",
    "## Explicación simple",
    "## Impacto para la audiencia",
    "## Riesgos y mitigaciones",
    "## Próximos pasos recomendados",
    "## Glosario mínimo",
]

GLOSARIO_BASE = {
    "latencia": "Tiempo que tarda el sistema en responder.",
    "p95": "Indicador que muestra el tiempo de respuesta en la mayoría de los casos.",
    "api": "Puerta de comunicación entre sistemas.",
    "pool de conexiones": "Grupo de conexiones reutilizables a base de datos.",
    "lock contention": "Bloqueo entre tareas que compiten por el mismo recurso.",
    "orm": "Capa que traduce datos entre la base de datos y el código.",
    "caché": "Copia temporal de datos para responder más rápido.",
    "throughput": "Cantidad de trabajo procesado en un tiempo determinado.",
    "timeout": "Tiempo máximo de espera antes de dar una operación por fallida.",
}


def build_user_prompt(raw_text: str, audience: str) -> str:
    return f"""
Reescribe el siguiente contenido técnico para una audiencia: {audience}.

Reglas obligatorias:
1) Usa español claro, frases cortas y evita tecnicismos.
2) Si aparece jerga técnica, explica el término en una frase simple.
3) No inventes datos que no estén en el texto original.
4) Mantén decisiones, riesgos y recomendaciones.
5) Devuelve EXCLUSIVAMENTE Markdown con esta estructura:

## Resumen ejecutivo
(3 a 6 bullets)

## Explicación simple
(qué está pasando y por qué importa)

## Impacto para la audiencia
(beneficios, riesgos, coste o tiempo)

## Riesgos y mitigaciones
(tabla markdown con columnas: Riesgo | Mitigación)

## Próximos pasos recomendados
(lista numerada)

## Glosario mínimo
(tabla markdown con columnas: Término técnico | Explicación sencilla)

Contenido técnico de entrada:
```
{raw_text}
```
""".strip()


def normalize_bullets(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    bullets: list[str] = []
    for line in lines:
        if line.startswith("#"):
            continue
        cleaned = re.sub(r"^[-*\d.)\s]+", "", line).strip()
        if cleaned:
            bullets.append(cleaned)
    return bullets


def extract_glossary(text: str) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    low = text.lower()
    for term, expl in GLOSARIO_BASE.items():
        if term in low:
            found.append((term, expl))
    if not found:
        found.append(("informe técnico", "Documento con detalles especializados del sistema."))
    return found[:6]


def local_simplify(raw_text: str, audience: str) -> str:
    bullets = normalize_bullets(raw_text)
    if not bullets:
        bullets = ["No se detectaron puntos claros en la entrada. Revisa el formato del texto."]

    resumen = "\n".join([f"- {b}" for b in bullets[:5]])
    explicacion = (
        f"El contenido describe incidencias o decisiones técnicas y se ha adaptado para {audience}. "
        "En términos simples, hay tareas del sistema que compiten por recursos y eso puede afectar "
        "la velocidad, la estabilidad o la experiencia de usuario."
    )
    impacto = (
        "Si no se corrige, puede haber respuestas lentas, errores visibles para usuarios y pérdida de "
        "confianza en el servicio. Si se aplica el plan técnico, se mejora continuidad operativa y calidad."
    )

    riesgos_rows = [
        "| Riesgo | Mitigación |",
        "|---|---|",
        "| Lentitud o caída del servicio | Ajustar configuración, optimizar consultas y distribuir carga. |",
        "| Impacto en usuarios o negocio | Priorizar incidencias críticas y comunicar avances periódicamente. |",
    ]

    pasos = [
        "1. Confirmar el problema principal con métricas actuales.",
        "2. Aplicar cambios de bajo riesgo primero (configuración y consultas).",
        "3. Medir resultados y comparar contra línea base.",
        "4. Documentar decisiones en lenguaje no técnico para las áreas interesadas.",
    ]

    glosario_rows = ["| Término técnico | Explicación sencilla |", "|---|---|"]
    for term, expl in extract_glossary(raw_text):
        glosario_rows.append(f"| {term} | {expl} |")

    return "\n\n".join(
        [
            "## Resumen ejecutivo\n" + resumen,
            "## Explicación simple\n" + explicacion,
            "## Impacto para la audiencia\n" + impacto,
            "## Riesgos y mitigaciones\n" + "\n".join(riesgos_rows),
            "## Próximos pasos recomendados\n" + "\n".join(pasos),
            "## Glosario mínimo\n" + "\n".join(glosario_rows),
        ]
    )


def validate_output_quality(markdown_text: str) -> list[str]:
    errors: list[str] = []
    for section in REQUIRED_SECTIONS:
        if section not in markdown_text:
            errors.append(f"Falta sección requerida: {section}")

    if "| Riesgo | Mitigación |" not in markdown_text:
        errors.append("Falta cabecera de tabla de riesgos.")

    if "| Término técnico | Explicación sencilla |" not in markdown_text:
        errors.append("Falta cabecera de tabla de glosario.")

    if len(markdown_text.strip()) < 280:
        errors.append("La salida es demasiado corta y puede ser de baja calidad.")

    return errors


def call_chat_api(
    *,
    base_url: str,
    api_key: str,
    model: str,
    temperature: float,
    user_prompt: str,
) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
    }

    endpoint = base_url.rstrip("/") + "/chat/completions"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Error HTTP {err.code} al invocar API: {detail}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"No se pudo conectar con la API: {err}") from err

    parsed = json.loads(body)
    try:
        return parsed["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as err:
        raise RuntimeError(f"Respuesta inesperada de API: {body}") from err


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Transforma notas técnicas en texto simple usando DeepSeek/OpenAI o un "
            "modelo local integrado."
        )
    )
    parser.add_argument(
        "--input",
        default=DEFAULT_INPUT_FILE,
        help=(
            "Ruta del archivo de entrada (.txt o .md). "
            f"Por defecto usa {DEFAULT_INPUT_FILE} para pruebas rápidas."
        ),
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT_FILE,
        help=f"Ruta del archivo Markdown de salida (por defecto: {DEFAULT_OUTPUT_FILE})",
    )
    parser.add_argument(
        "--audiencia",
        default="personas sin formación técnica",
        help="Perfil de audiencia objetivo",
    )
    parser.add_argument(
        "--proveedor",
        default="auto",
        choices=["auto", "deepseek", "openai", "local"],
        help="Proveedor del modelo: auto intenta DeepSeek y luego OpenAI.",
    )
    parser.add_argument("--modelo", default="", help="Modelo a utilizar (opcional)")
    parser.add_argument(
        "--temperatura",
        default=0.2,
        type=float,
        help="Creatividad del modelo (0 a 1)",
    )
    parser.add_argument(
        "--sin-fallback-local",
        action="store_true",
        help="Desactiva el fallback al modelo local cuando falla la API.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="No llama a ninguna API; genera y guarda únicamente el prompt para depuración.",
    )
    parser.add_argument(
        "--solo-prompt",
        action="store_true",
        help="Alias de --dry-run para pruebas de depuración.",
    )
    return parser.parse_args(argv)


def validate_args(args: argparse.Namespace) -> None:
    if not 0 <= args.temperatura <= 1:
        raise ValueError("--temperatura debe estar entre 0 y 1.")


def run_with_provider(provider: str, model: str, temperature: float, prompt: str) -> str:
    if provider == "deepseek":
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError("Falta DEEPSEEK_API_KEY para usar el proveedor deepseek.")
        model_name = model or "deepseek-chat"
        return call_chat_api(
            base_url="https://api.deepseek.com",
            api_key=api_key,
            model=model_name,
            temperature=temperature,
            user_prompt=prompt,
        )

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("Falta OPENAI_API_KEY para usar el proveedor openai.")
        model_name = model or "gpt-4o-mini"
        return call_chat_api(
            base_url="https://api.openai.com/v1",
            api_key=api_key,
            model=model_name,
            temperature=temperature,
            user_prompt=prompt,
        )

    raise RuntimeError(f"Proveedor no soportado: {provider}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        validate_args(args)
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    input_path = Path(args.input)
    output_path = Path(args.output)

    if not input_path.exists():
        print(f"ERROR: no existe el archivo de entrada: {input_path}", file=sys.stderr)
        return 1

    raw_text = input_path.read_text(encoding="utf-8")
    prompt = build_user_prompt(raw_text, args.audiencia)

    if args.dry_run or args.solo_prompt:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(prompt + "\n", encoding="utf-8")
        print(f"OK: dry-run generado en {output_path}")
        return 0

    result = ""
    if args.proveedor == "local":
        result = local_simplify(raw_text, args.audiencia)
    elif args.proveedor in {"deepseek", "openai"}:
        try:
            result = run_with_provider(args.proveedor, args.modelo, args.temperatura, prompt)
        except RuntimeError as err:
            if args.sin_fallback_local:
                print(f"ERROR: {err}", file=sys.stderr)
                return 1
            print(f"WARN: {err}", file=sys.stderr)
            print("WARN: usando modelo local integrado como fallback.", file=sys.stderr)
            result = local_simplify(raw_text, args.audiencia)
    else:  # auto
        errors: list[str] = []
        for provider in ("deepseek", "openai"):
            try:
                result = run_with_provider(provider, args.modelo, args.temperatura, prompt)
                break
            except RuntimeError as err:
                errors.append(f"{provider}: {err}")
        if not result:
            if args.sin_fallback_local:
                print("ERROR: no se pudo usar ningún proveedor API.", file=sys.stderr)
                for item in errors:
                    print(f" - {item}", file=sys.stderr)
                return 1
            print("WARN: no se pudo usar ningún proveedor API.", file=sys.stderr)
            for item in errors:
                print(f" - {item}", file=sys.stderr)
            print("WARN: usando modelo local integrado como fallback.", file=sys.stderr)
            result = local_simplify(raw_text, args.audiencia)

    quality_errors = validate_output_quality(result)
    if quality_errors:
        if args.proveedor != "local" and not args.sin_fallback_local:
            print("WARN: salida API con calidad insuficiente; usando fallback local.", file=sys.stderr)
            for item in quality_errors:
                print(f" - {item}", file=sys.stderr)
            result = local_simplify(raw_text, args.audiencia)
            quality_errors = validate_output_quality(result)

        if quality_errors:
            print("ERROR: la validación de calidad de salida ha fallado.", file=sys.stderr)
            for item in quality_errors:
                print(f" - {item}", file=sys.stderr)
            return 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result + "\n", encoding="utf-8")
    print(f"OK: informe simplificado generado en {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
