"""Offline unit tests (no network / API key).

Run from the project root:  python -m unittest discover -s tests -v
"""

import io
import pathlib
import sys
import unittest

# So that `import agent` finds the module in the app/ folder.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))

import agent


class TestCalculator(unittest.TestCase):
    def test_basic_operations(self):
        self.assertEqual(agent.calculate("2 + 3 * 4"), 14)
        self.assertEqual(agent.calculate("2 ** 10"), 1024)
        self.assertAlmostEqual(agent.calculate("28000 * 3 * 1.10"), 92400.0)

    def test_rejects_dangerous_input(self):
        with self.assertRaises(agent.CalculatorError):
            agent.calculate('__import__("os").system("echo hack")')
        with self.assertRaises(agent.CalculatorError):
            agent.calculate("open('x')")

    def test_invalid_syntax(self):
        with self.assertRaises(agent.CalculatorError):
            agent.calculate("2 +")


class TestToolDispatcher(unittest.TestCase):
    def test_calculator_success(self):
        content, note = agent.run_tool("calculator", '{"expression": "2*30000*1.10"}')
        self.assertEqual(content, "66000")  # tidy float -> integer when whole
        self.assertIn("calculator:", note)

    def test_unknown_tool(self):
        content, note = agent.run_tool("whatever", "{}")
        self.assertIn("unknown", content)
        self.assertIsNone(note)

    def test_broken_json_arguments(self):
        content, note = agent.run_tool("calculator", "{not json")
        self.assertTrue(content.startswith("Error"))
        self.assertIn("failed", note)


class TestDocument(unittest.TestCase):
    def test_txt(self):
        text = agent.extract_text("receipt.txt", "Latte Rp 30.000".encode("utf-8"))
        self.assertIn("Latte", text)

    def test_docx(self):
        import docx
        d = docx.Document()
        d.add_paragraph("Test Menu")
        d.add_paragraph("Espresso Rp 18.000")
        buf = io.BytesIO()
        d.save(buf)
        self.assertIn("Espresso", agent.extract_text("menu.docx", buf.getvalue()))

    def test_unsupported_format(self):
        with self.assertRaises(agent.DocumentError):
            agent.extract_text("image.png", b"\x89PNG")


class TestAgentHelper(unittest.TestCase):
    def test_has_document(self):
        self.assertFalse(agent.has_document("   \n  "))
        self.assertTrue(agent.has_document("some content"))

    def test_system_prompt(self):
        self.assertIn("PRICE 30000", agent.build_system_prompt("PRICE 30000"))
        self.assertIn("no document yet", agent.build_system_prompt(""))

    def test_to_plain_text(self):
        result = agent.to_plain_text("Total **Rp 99.000** `code` *italic*")
        self.assertNotIn("*", result)
        self.assertNotIn("`", result)
        self.assertIn("Rp 99.000", result)
        self.assertEqual(agent.to_plain_text("# Title"), "Title")


if __name__ == "__main__":
    unittest.main(verbosity=2)
