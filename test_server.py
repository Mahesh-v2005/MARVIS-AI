import unittest

from server import LANGUAGE_INSTRUCTIONS, password_hash, password_matches, plan_for


class PlanTests(unittest.TestCase):
    def test_hospital_plan_uses_backend_architecture(self):
        plan = plan_for("Build a hospital management system")
        self.assertEqual(plan["backend"], "Java 21 + Spring Boot")
        self.assertIn("Patients and appointments", plan["modules"])

    def test_explicit_python_request_wins(self):
        plan = plan_for("Build a Python machine-learning API")
        self.assertEqual(plan["backend"], "Python + FastAPI")


class AuthenticationTests(unittest.TestCase):
    def test_password_hash_is_verifiable_without_storing_plaintext(self):
        password = "correct-horse-local-pass"
        encoded = password_hash(password)
        self.assertNotIn(password, encoded)
        self.assertTrue(password_matches(password, encoded))
        self.assertFalse(password_matches("wrong-password", encoded))


class LanguageTests(unittest.TestCase):
    def test_tanglish_profile_is_explicit(self):
        self.assertIn("Tanglish", LANGUAGE_INSTRUCTIONS["tanglish"])
        self.assertIn("English", LANGUAGE_INSTRUCTIONS["tanglish"])

    def test_supported_language_profiles_are_complete(self):
        self.assertEqual(set(LANGUAGE_INSTRUCTIONS), {"english", "tamil", "tanglish", "hindi"})


if __name__ == "__main__":
    unittest.main()