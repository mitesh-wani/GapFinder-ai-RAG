import unittest
from app.core.security import verify_jwt
from app.api.routes_files import ALLOWED_MIMES, MAX_BYTES
from fastapi import HTTPException

class TestApiSecurity(unittest.TestCase):
    def test_verify_jwt_missing_header(self):
        with self.assertRaises(HTTPException) as ctx:
            verify_jwt(authorization="InvalidHeader")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_verify_jwt_invalid_token(self):
        with self.assertRaises(HTTPException) as ctx:
            verify_jwt(authorization="Bearer invalid.token.payload")
        self.assertEqual(ctx.exception.status_code, 401)

    def test_presign_validation_mime_and_size(self):
        # Bad MIME type must be rejected
        self.assertNotIn("application/x-msdownload", ALLOWED_MIMES)
        self.assertNotIn("image/png", ALLOWED_MIMES)
        self.assertIn("application/pdf", ALLOWED_MIMES)
        self.assertIn("text/plain", ALLOWED_MIMES)

        # Max size check: 40MB exceeds 25MB
        forty_mb = 40 * 1024 * 1024
        self.assertGreater(forty_mb, MAX_BYTES)

if __name__ == "__main__":
    unittest.main()
