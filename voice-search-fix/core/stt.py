"""서버 STT: 브라우저가 녹음한 음성 파일을 글자로 바꾼다.

엔진은 환경 변수로 고른다(키를 코드·화면에 넣지 않기 위해).
  STT_ENGINE=openai          OpenAI 호환 /audio/transcriptions (STT_BASE_URL, STT_API_KEY, STT_MODEL)
  STT_ENGINE=faster-whisper  내 컴퓨터에서 실행 (pip install faster-whisper, STT_MODEL=base 등)
설정이 없으면 STTUnavailable을 낸다. 외부 API는 비용이 드니 팀 일정 전에는 켜지 않는다.
"""
from __future__ import annotations

import io
import os
import time

import httpx


class STTUnavailable(RuntimeError):
    pass


_whisper_model = None


def engine_name() -> str:
    return os.getenv("STT_ENGINE", "").strip()


def transcribe(audio: bytes, filename: str, content_type: str | None, language: str = "ko") -> tuple[str, str, float]:
    """(글자, 엔진 이름, 처리 ms)를 돌려준다."""
    engine = engine_name()
    t0 = time.perf_counter()
    if engine == "openai":
        base = (os.getenv("STT_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        key = os.getenv("STT_API_KEY")
        if not key:
            raise STTUnavailable("STT_API_KEY가 없어요")
        model = (os.getenv("STT_MODEL") or "whisper-1")
        r = httpx.post(
            f"{base}/audio/transcriptions",
            headers={"Authorization": f"Bearer {key}"},
            files={"file": (filename, audio, content_type or "application/octet-stream")},
            data={"model": model, "language": language, "response_format": "json"},
            timeout=60,
        )
        r.raise_for_status()
        text = r.json().get("text", "")
        name = f"openai:{model}"
    elif engine == "faster-whisper":
        global _whisper_model
        try:
            from faster_whisper import WhisperModel
        except ImportError as e:
            raise STTUnavailable("faster-whisper가 설치되어 있지 않아요 (pip install faster-whisper)") from e
        model = (os.getenv("STT_MODEL") or "base")
        if _whisper_model is None:
            _whisper_model = WhisperModel(model, device="auto", compute_type="int8")
        segments, _ = _whisper_model.transcribe(io.BytesIO(audio), language=language)
        text = "".join(s.text for s in segments)
        name = f"faster-whisper:{model}"
    else:
        raise STTUnavailable("서버 STT가 꺼져 있어요 (STT_ENGINE을 설정하세요)")
    return text.strip(), name, round((time.perf_counter() - t0) * 1000, 1)
