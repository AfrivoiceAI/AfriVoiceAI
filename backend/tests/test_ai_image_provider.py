import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.services import ai


class ImageGenerationProviderTests(unittest.TestCase):
    def test_cloudflare_is_used_before_pollinations(self):
        cloudflare_result = {"status": "completed", "provider": "cloudflare"}

        with (
            patch.object(ai.settings, "image_provider", "cloudflare"),
            patch.object(
                ai,
                "cloudflare_image_generate",
                new_callable=AsyncMock,
                return_value=cloudflare_result,
            ) as cloudflare_generate,
            patch.object(
                ai,
                "_pollinations_image_generate",
                new_callable=AsyncMock,
            ) as pollinations_generate,
        ):
            result = asyncio.run(ai.image_generate("A bright sunrise"))

        self.assertEqual(result, cloudflare_result)
        cloudflare_generate.assert_awaited_once_with("A bright sunrise", None)
        pollinations_generate.assert_not_awaited()

    def test_pollinations_is_used_when_cloudflare_fails(self):
        pollinations_result = {"status": "completed", "provider": "pollinations"}

        with (
            patch.object(ai.settings, "image_provider", "cloudflare"),
            patch.object(
                ai,
                "cloudflare_image_generate",
                new_callable=AsyncMock,
                side_effect=HTTPException(503, "Cloudflare unavailable"),
            ) as cloudflare_generate,
            patch.object(
                ai,
                "_pollinations_image_generate",
                new_callable=AsyncMock,
                return_value=pollinations_result,
            ) as pollinations_generate,
        ):
            result = asyncio.run(ai.image_generate("A bright sunrise"))

        self.assertEqual(result, pollinations_result)
        cloudflare_generate.assert_awaited_once_with("A bright sunrise", None)
        pollinations_generate.assert_awaited_once_with("A bright sunrise", None)


if __name__ == "__main__":
    unittest.main()
