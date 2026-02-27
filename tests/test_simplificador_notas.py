import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import simplificador_notas as sn


class TestSimplificadorNotas(unittest.TestCase):
    def test_build_user_prompt_contains_structure(self):
        prompt = sn.build_user_prompt("texto técnico", "dirección")
        self.assertIn("audiencia: dirección", prompt)
        self.assertIn("## Resumen ejecutivo", prompt)
        self.assertIn("## Glosario mínimo", prompt)

    def test_validate_args_temperature_range(self):
        ok = mock.Mock(temperatura=0.8)
        sn.validate_args(ok)

        bad = mock.Mock(temperatura=1.5)
        with self.assertRaises(ValueError):
            sn.validate_args(bad)

    def test_normalize_bullets_removes_heading(self):
        text = "# Título\n- Punto A\n* Punto B"
        result = sn.normalize_bullets(text)
        self.assertEqual(result, ["Punto A", "Punto B"])

    def test_validate_output_quality_flags_missing_sections(self):
        errs = sn.validate_output_quality("## Resumen ejecutivo\n- breve")
        self.assertTrue(any("Falta sección requerida" in e for e in errs))

    def test_local_simplify_quality_pass(self):
        raw = "- latencia alta\n- lock contention"
        out = sn.local_simplify(raw, "cliente final")
        errs = sn.validate_output_quality(out)
        self.assertEqual(errs, [])

    def test_simplify_text_local(self):
        raw = "- latencia alta\n- lock contention"
        out = sn.simplify_text(raw, "cliente final", provider="local")
        self.assertIn("## Resumen ejecutivo", out)

    def test_run_with_provider_missing_key_error(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                sn.run_with_provider("deepseek", "", 0.2, "prompt")

    def test_main_dry_run_writes_prompt(self):
        with tempfile.TemporaryDirectory() as td:
            input_file = Path(td) / "in.md"
            output_file = Path(td) / "out.md"
            input_file.write_text("- nota técnica", encoding="utf-8")

            code = sn.main(
                [
                    "--input",
                    str(input_file),
                    "--output",
                    str(output_file),
                    "--dry-run",
                ]
            )
            self.assertEqual(code, 0)
            content = output_file.read_text(encoding="utf-8")
            self.assertIn("Reglas obligatorias:", content)

    def test_main_rejects_invalid_temperature(self):
        with tempfile.TemporaryDirectory() as td:
            input_file = Path(td) / "in.md"
            input_file.write_text("- nota técnica", encoding="utf-8")

            code = sn.main(["--input", str(input_file), "--temperatura", "2"])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
