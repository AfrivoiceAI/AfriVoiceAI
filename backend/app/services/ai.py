
import logging
import uuid
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import HTTPException, UploadFile

from app.core.config import settings


logger = logging.getLogger(__name__)

UPLOADS = Path("uploads")
UPLOADS.mkdir(parents=True, exist_ok=True)

AI_GATEWAY_CHAT_COMPLETIONS_URL = (
    "https://ai-gateway.vercel.sh/v1/chat/completions"
)

GEMINI_GENERATE_CONTENT_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models"
)

GROQ_TRANSCRIPTION_URL = (
    "https://api.groq.com/openai/v1/audio/transcriptions"
)


# ============================================================
# SHARED HELPERS
# ============================================================

def _response_body(response, limit: int = 1500) -> str:
    """
    Safely retrieve an HTTP response body for diagnostic logging.

    Some test/mock responses do not implement the .text property.
    This helper prevents logging from causing another exception.
    """
    body = getattr(response, "text", "")

    if not isinstance(body, str):
        return "<response body unavailable>"

    return body[:limit]


def _require_nonempty_text(value: str, message: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HTTPException(502, message)

    return value.strip()


# ============================================================
# TEXT GENERATION - AI GATEWAY
# ============================================================

async def gateway_text_generate(prompt: str):

    if not settings.ai_gateway_api_key or not settings.ai_gateway_model:
        raise HTTPException(
            status_code=503,
            detail=(
                "Hosted text generation is not configured. Set "
                "AI_GATEWAY_API_KEY and AI_GATEWAY_MODEL, "
                "then set AI_MODE=gateway."
            ),
        )

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                AI_GATEWAY_CHAT_COMPLETIONS_URL,
                headers={
                    "Authorization": (
                        f"Bearer {settings.ai_gateway_api_key}"
                    )
                },
                json={
                    "model": settings.ai_gateway_model,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                },
            )

    except httpx.TimeoutException:
        logger.exception("AI Gateway request timed out")
        raise HTTPException(
            504,
            "The hosted model timed out. Please try again.",
        )

    except httpx.RequestError:
        logger.exception("Unable to reach AI Gateway")
        raise HTTPException(
            503,
            "The hosted model service is temporarily unreachable.",
        )

    if response.is_error:
        status_code = response.status_code

        logger.warning(
            "AI Gateway returned HTTP %s. Provider response: %s",
            status_code,
            _response_body(response),
        )

        if status_code in (401, 403):
            detail = (
                "AI Gateway authentication or model access failed. "
                "Check the server configuration."
            )
        elif status_code == 402:
            detail = (
                "AI Gateway credits or the configured spend budget "
                "are unavailable."
            )
        elif status_code == 429:
            detail = (
                "The hosted model is rate limited. "
                "Please try again shortly."
            )
        elif status_code >= 500:
            detail = (
                "The hosted model provider is temporarily unavailable."
            )
        else:
            detail = (
                "AI Gateway rejected the request. "
                "Check the configured model ID."
            )

        raise HTTPException(
            429 if status_code == 429 else 503,
            detail,
        )

    try:
        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")

        choices = payload.get("choices", [])

        if not isinstance(choices, list) or not choices:
            raise ValueError("No choices returned.")

        message = choices[0].get("message", {})
        text = message.get("content", "")

    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        logger.exception("AI Gateway returned an unexpected response")
        raise HTTPException(
            502,
            "The hosted model returned an unexpected response.",
        )

    text = _require_nonempty_text(
        text,
        "The hosted model returned no text.",
    )

    return {
        "status": "completed",
        "text": text,
        "model": settings.ai_gateway_model,
    }


# ============================================================
# TEXT GENERATION - GOOGLE GEMINI
# ============================================================

async def gemini_text_generate(prompt: str):

    if (
        not settings.google_generative_ai_api_key
        or not settings.gemini_model
    ):
        raise HTTPException(
            status_code=503,
            detail=(
                "Hosted Gemini generation is not configured. Set "
                "GOOGLE_GENERATIVE_AI_API_KEY and GEMINI_MODEL, "
                "then set AI_MODE=gemini."
            ),
        )

    url = (
        f"{GEMINI_GENERATE_CONTENT_URL}/"
        f"{quote(settings.gemini_model, safe='')}:generateContent"
    )

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                url,
                headers={
                    "x-goog-api-key": (
                        settings.google_generative_ai_api_key
                    )
                },
                json={
                    "contents": [
                        {
                            "parts": [
                                {"text": prompt}
                            ]
                        }
                    ]
                },
            )

    except httpx.TimeoutException:
        logger.exception("Gemini request timed out")
        raise HTTPException(
            504,
            "The hosted model timed out. Please try again.",
        )

    except httpx.RequestError:
        logger.exception("Unable to reach Gemini")
        raise HTTPException(
            503,
            "The hosted model service is temporarily unreachable.",
        )

    if response.is_error:
        status_code = response.status_code

        logger.warning(
            "Gemini returned HTTP %s. Google response: %s",
            status_code,
            _response_body(response, 2000),
        )

        if status_code == 400:
            raise HTTPException(
                400,
                "Gemini rejected the request. Check the prompt, "
                "model ID and request configuration.",
            )

        if status_code in (401, 403):
            raise HTTPException(
                503,
                "Gemini authentication or model access failed. "
                "Check the API key and model permissions.",
            )

        if status_code == 429:
            raise HTTPException(
                429,
                "Gemini free-tier quota or rate limit was reached. "
                "Please try again later.",
            )

        if status_code >= 500:
            raise HTTPException(
                503,
                "The Gemini model service is temporarily unavailable.",
            )

        raise HTTPException(
            502,
            "Gemini rejected the request. Check the backend logs.",
        )

    try:
        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")

    except (ValueError, TypeError):
        logger.exception("Gemini returned invalid JSON")
        raise HTTPException(
            502,
            "Gemini returned an invalid response.",
        )

    candidates = payload.get("candidates", [])

    if not isinstance(candidates, list) or not candidates:
        feedback = payload.get("promptFeedback", {})

        if not isinstance(feedback, dict):
            feedback = {}

        block_reason = feedback.get("blockReason", "unknown")

        logger.warning(
            "Gemini returned no candidates. Block reason: %s",
            block_reason,
        )

        raise HTTPException(
            502,
            "Gemini did not generate a response. "
            "The prompt may have been blocked by a safety filter.",
        )

    candidate = candidates[0]

    if not isinstance(candidate, dict):
        raise HTTPException(
            502,
            "Gemini returned an unexpected candidate.",
        )

    content = candidate.get("content", {})

    if not isinstance(content, dict):
        content = {}

    parts = content.get("parts", [])

    if not isinstance(parts, list):
        parts = []

    text = "".join(
        part["text"]
        for part in parts
        if isinstance(part, dict)
        and isinstance(part.get("text"), str)
    )

    if not text.strip():
        finish_reason = candidate.get(
            "finishReason",
            "unknown",
        )

        logger.warning(
            "Gemini returned no text. Finish reason: %s",
            finish_reason,
        )

        raise HTTPException(
            502,
            "Gemini returned no text. "
            "The request may have been blocked or interrupted.",
        )

    return {
        "status": "completed",
        "text": text.strip(),
        "model": settings.gemini_model,
    }


# ============================================================
# TEXT GENERATION - OLLAMA
# ============================================================

async def ollama_text_generate(prompt: str):

    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(
                settings.ollama_base_url.rstrip("/") + "/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                },
            )

            response.raise_for_status()
            payload = response.json()

    except httpx.TimeoutException:
        logger.exception("Ollama request timed out")
        raise HTTPException(
            504,
            "The local model timed out. Please try again.",
        )

    except httpx.HTTPStatusError as error:
        logger.warning(
            "Ollama returned HTTP %s. Response: %s",
            error.response.status_code,
            _response_body(error.response),
        )
        raise HTTPException(
            503,
            "Ollama rejected the request. Check its model and endpoint.",
        )

    except httpx.RequestError:
        logger.exception("Unable to reach Ollama")
        raise HTTPException(
            503,
            "Ollama is unavailable. Check its service and network address.",
        )

    try:
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")

        text = payload.get("response", "")

    except (ValueError, TypeError):
        logger.exception("Ollama returned an unexpected response")
        raise HTTPException(
            502,
            "The local model returned an unexpected response.",
        )

    text = _require_nonempty_text(
        text,
        "The local model returned an empty response.",
    )

    return {
        "status": "completed",
        "text": text,
        "model": settings.ollama_model,
    }


# ============================================================
# TEXT GENERATION - MAIN ROUTER
# ============================================================

async def text_generate(prompt: str):

    if not isinstance(prompt, str) or not prompt.strip():
        raise HTTPException(
            422,
            "Prompt cannot be empty.",
        )

    mode = settings.ai_mode.lower()

    if mode == "demo":
        return {
            "status": "demo",
            "text": (
                f"[Demo output] {prompt}\n\n"
                "Configure a hosted model or enable Ollama "
                "to generate live text."
            ),
        }

    if mode == "gateway":
        return await gateway_text_generate(prompt)

    if mode == "gemini":
        return await gemini_text_generate(prompt)

    if mode == "ollama":
        return await ollama_text_generate(prompt)

    raise HTTPException(
        503,
        "Unsupported AI_MODE. Use demo, gateway, gemini, or ollama.",
    )


# ============================================================
# TEXT-TO-SPEECH - EDGE TTS
# ============================================================

async def edge_tts_generate(
    prompt: str,
    language: str,
    voice: str | None = None,
):

    if not isinstance(prompt, str) or not prompt.strip():
        raise HTTPException(
            422,
            "Speech text cannot be empty.",
        )

    selected_voice = voice or settings.edge_tts_voice

    # The available Edge TTS voices are English voices.
    # Do not claim that they provide validated African-language speech.
    if language in ("yo", "ig", "ha", "pcm"):
        raise HTTPException(
            501,
            f"The configured Edge TTS voice does not currently "
            f"support validated {language} speech.",
        )

    try:
        import edge_tts

    except ImportError:
        raise HTTPException(
            503,
            "Edge TTS is not installed. Install edge-tts.",
        )

    filename = f"{uuid.uuid4()}.mp3"
    output_path = UPLOADS / filename

    try:
        communicate = edge_tts.Communicate(
            text=prompt,
            voice=selected_voice,
        )

        await communicate.save(str(output_path))

    except Exception:
        logger.exception("Edge TTS generation failed")
        output_path.unlink(missing_ok=True)

        raise HTTPException(
            503,
            "Speech generation failed. Please try again.",
        )

    if not output_path.exists() or output_path.stat().st_size == 0:
        output_path.unlink(missing_ok=True)

        raise HTTPException(
            502,
            "Edge TTS returned an empty audio file.",
        )

    return {
        "status": "completed",
        "media_url": f"/media/{filename}",
        "model": "Microsoft Edge TTS",
        "provider": "edge",
        "voice": selected_voice,
        "format": "mp3",
    }


# ============================================================
# TEXT-TO-SPEECH - KOKORO
# ============================================================

async def kokoro_tts_generate(prompt: str, language: str):

    if language not in ("en", "en-NG"):
        raise HTTPException(
            501,
            "Kokoro speech generation is not validated for this language.",
        )

    try:
        from kokoro import KPipeline  # pyright: ignore[reportMissingImports]
        import soundfile as sf  # pyright: ignore[reportMissingImports]
        import numpy as np  # pyright: ignore[reportMissingImports]

    except ImportError:
        raise HTTPException(
            503,
            "Install requirements-audio.txt to enable Kokoro.",
        )

    filename = f"{uuid.uuid4()}.wav"
    output_path = UPLOADS / filename

    try:
        pipe = KPipeline(lang_code="a")

        chunks = [
            audio
            for _, _, audio in pipe(
                prompt,
                voice="af_heart",
                speed=1,
            )
        ]

        if not chunks:
            raise RuntimeError("Kokoro returned no audio.")

        audio_data = np.concatenate(chunks)

        sf.write(
            str(output_path),
            audio_data,
            24000,
        )

    except Exception:
        logger.exception("Kokoro speech generation failed")
        output_path.unlink(missing_ok=True)

        raise HTTPException(
            503,
            "Kokoro speech generation failed.",
        )

    if not output_path.exists() or output_path.stat().st_size == 0:
        output_path.unlink(missing_ok=True)

        raise HTTPException(
            502,
            "Kokoro returned an empty audio file.",
        )

    return {
        "status": "completed",
        "media_url": f"/media/{filename}",
        "model": "Kokoro-82M",
        "provider": "kokoro",
        "format": "wav",
    }


# ============================================================
# TEXT-TO-SPEECH - MAIN ROUTER
# ============================================================

async def speech_generate(
    prompt: str,
    language: str,
    voice: str | None = None,
):

    if not isinstance(prompt, str) or not prompt.strip():
        raise HTTPException(
            422,
            "Speech text cannot be empty.",
        )

    provider = settings.tts_provider.lower()

    if provider == "edge":
        return await edge_tts_generate(
            prompt,
            language,
            voice,
        )

    if provider == "kokoro":
        return await kokoro_tts_generate(prompt, language)

    if provider == "demo":
        return {
            "status": "demo",
            "message": (
                "Speech demo mode. Configure TTS_PROVIDER=edge "
                "or TTS_PROVIDER=kokoro to enable speech."
            ),
        }

    raise HTTPException(
        503,
        "Unsupported TTS_PROVIDER. Use demo, edge, or kokoro.",
    )


# ============================================================
# IMAGE GENERATION - FLUX
# ============================================================

async def image_generate(prompt: str):

    if not isinstance(prompt, str) or not prompt.strip():
        raise HTTPException(
            422,
            "Image prompt cannot be empty.",
        )

    if settings.image_provider != "flux":
        return {
            "status": "demo",
            "message": (
                "Image demo mode. Configure FLUX on a suitable GPU host."
            ),
        }

    try:
        import torch  # pyright: ignore[reportMissingImports]
        from diffusers import FluxPipeline  # pyright: ignore[reportMissingImports]

        if not torch.cuda.is_available():
            raise RuntimeError(
                "FLUX requires a CUDA-compatible GPU."
            )

        pipe = FluxPipeline.from_pretrained(
            "black-forest-labs/FLUX.1-schnell",
            torch_dtype=torch.bfloat16,
        ).to("cuda")

        image = pipe(
            prompt,
            num_inference_steps=4,
            guidance_scale=0.0,
        ).images[0]

        filename = f"{uuid.uuid4()}.png"
        output_path = UPLOADS / filename
        image.save(output_path)

    except ImportError:
        raise HTTPException(
            503,
            "Install requirements-image.txt on a supported GPU host.",
        )

    except Exception:
        logger.exception("Flux image generation failed")

        raise HTTPException(
            503,
            "Image generation failed. Check the backend logs.",
        )

    return {
        "status": "completed",
        "media_url": f"/media/{filename}",
        "model": "FLUX.1-schnell",
    }


# ============================================================
# SPEECH-TO-TEXT - GROQ
# ============================================================

async def groq_transcribe(file: UploadFile):

    if not settings.groq_api_key:
        raise HTTPException(
            status_code=503,
            detail=(
                "Groq speech-to-text is not configured. "
                "Set GROQ_API_KEY and ASR_PROVIDER=groq."
            ),
        )

    raw = await file.read()

    if not raw:
        raise HTTPException(
            422,
            "Audio file is empty.",
        )

    filename = Path(file.filename or "audio.wav").name
    content_type = file.content_type or "application/octet-stream"

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                GROQ_TRANSCRIPTION_URL,
                headers={
                    "Authorization": (
                        f"Bearer {settings.groq_api_key}"
                    )
                },
                files={
                    "file": (
                        filename,
                        raw,
                        content_type,
                    )
                },
                data={
                    "model": settings.groq_asr_model,
                    "response_format": "json",
                },
            )

    except httpx.TimeoutException:
        logger.exception("Groq transcription timed out")
        raise HTTPException(
            504,
            "The speech-to-text service timed out. Please try again.",
        )

    except httpx.RequestError:
        logger.exception("Unable to reach Groq")
        raise HTTPException(
            503,
            "The speech-to-text service is temporarily unreachable.",
        )

    if response.is_error:
        status_code = response.status_code

        logger.warning(
            "Groq returned HTTP %s. Provider response: %s",
            status_code,
            _response_body(response),
        )

        if status_code in (401, 403):
            detail = (
                "Groq authentication failed. Check GROQ_API_KEY."
            )

        elif status_code == 429:
            detail = (
                "Groq free-tier quota was reached. Please try again later."
            )

        elif status_code >= 500:
            detail = "Groq is temporarily unavailable."

        else:
            detail = (
                "Groq rejected the audio file. Check the format and size."
            )

        raise HTTPException(
            429 if status_code == 429 else 503,
            detail,
        )

    try:
        payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")

        text = payload.get("text", "")

    except (ValueError, TypeError, AttributeError):
        logger.exception("Groq returned an unexpected response")
        raise HTTPException(
            502,
            "The speech-to-text service returned an unexpected response.",
        )

    text = _require_nonempty_text(
        text,
        "The speech-to-text service returned no transcript.",
    )

    return {
        "status": "completed",
        "transcript": text,
        "model": settings.groq_asr_model,
        "provider": "groq",
    }


# ============================================================
# SPEECH-TO-TEXT - MAIN ROUTER
# ============================================================

async def transcribe(file: UploadFile):

    provider = settings.asr_provider.lower()

    if provider == "groq":
        return await groq_transcribe(file)

    if provider == "whisper":

        filename = Path(
            file.filename or "audio.wav"
        ).name

        path = UPLOADS / f"{uuid.uuid4()}_{filename}"

        try:
            import whisper  # pyright: ignore[reportMissingImports]

            path.write_bytes(await file.read())

            model = whisper.load_model(settings.whisper_model)
            result = model.transcribe(str(path))

            transcript = result.get("text", "")

            transcript = _require_nonempty_text(
                transcript,
                "Whisper returned an empty transcript.",
            )

            return {
                "status": "completed",
                "transcript": transcript,
                "model": "Whisper",
            }

        except ImportError:
            raise HTTPException(
                503,
                "Install requirements-audio.txt to enable local Whisper.",
            )

        except HTTPException:
            raise

        except Exception:
            logger.exception("Whisper transcription failed")

            raise HTTPException(
                503,
                "Whisper transcription failed.",
            )

        finally:
            path.unlink(missing_ok=True)

    if provider == "demo":
        return {
            "status": "demo",
            "transcript": (
                "Transcription demo. Set ASR_PROVIDER=groq "
                "and GROQ_API_KEY to enable Groq Whisper."
            ),
        }

    raise HTTPException(
        503,
        "Unsupported ASR_PROVIDER. Use demo, groq, or whisper.",
    )