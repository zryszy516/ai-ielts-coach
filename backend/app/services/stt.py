import re
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from app.core.config import get_settings


class STTError(RuntimeError):
    pass


@dataclass
class STTResult:
    transcript: str
    timestamps: list[dict[str, Any]]
    speech_rate_wpm: Optional[float]
    pause_count: int
    max_pause_ms: int
    raw: dict[str, Any]


def _audio_format(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    if suffix == "mp3":
        return "mp3"
    if suffix == "wav":
        return "wav"
    if suffix == "ogg":
        return "opus"
    if suffix in {"m4a", "mp4"}:
        return "aac"
    return suffix or "wav"


def _prepare_recognition_file(path: Path) -> tuple[Path, str]:
    if path.suffix.lower() != ".wav":
        return path, _audio_format(path)
    with wave.open(str(path), "rb") as audio:
        pcm = audio.readframes(audio.getnframes())
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".pcm")
    temp.write(pcm)
    temp.close()
    return Path(temp.name), "pcm"


def _as_ms(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number < 1000:
        return int(number * 1000)
    return int(number)


def _collect_word_items(node: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if isinstance(node, dict):
        text = node.get("text") or node.get("word")
        begin = _as_ms(node.get("begin_time") or node.get("beginTime") or node.get("start_time") or node.get("start"))
        end = _as_ms(node.get("end_time") or node.get("endTime") or node.get("stop_time") or node.get("end"))
        if text and begin is not None and end is not None:
            items.append({"text": str(text), "begin_time": begin, "end_time": end})
        for key in ("words", "tokens", "timestamp", "timestamps"):
            if key in node:
                items.extend(_collect_word_items(node[key]))
    elif isinstance(node, list):
        if len(node) >= 3 and isinstance(node[0], str):
            begin = _as_ms(node[1])
            end = _as_ms(node[2])
            if begin is not None and end is not None:
                items.append({"text": node[0], "begin_time": begin, "end_time": end})
        else:
            for item in node:
                items.extend(_collect_word_items(item))
    return items


def _sentence_list(result: Any) -> list[dict[str, Any]]:
    sentences = result.get_sentence() if hasattr(result, "get_sentence") else None
    if isinstance(sentences, dict):
        return [sentences]
    if isinstance(sentences, list):
        return [item for item in sentences if isinstance(item, dict)]
    return []


def _metrics(words: list[dict[str, Any]], transcript: str, duration_seconds: int = 0) -> tuple[Optional[float], int, int]:
    word_count = len(re.findall(r"\b[a-zA-Z']+\b", transcript))
    if words:
        start = min(item["begin_time"] for item in words)
        end = max(item["end_time"] for item in words)
        duration_ms = max(1, end - start)
    else:
        duration_ms = max(1, duration_seconds * 1000)
    speech_rate_wpm = round(word_count / (duration_ms / 60000), 1) if word_count else None

    pause_count = 0
    max_pause_ms = 0
    sorted_words = sorted(words, key=lambda item: item["begin_time"])
    for previous, current in zip(sorted_words, sorted_words[1:]):
        pause_ms = max(0, current["begin_time"] - previous["end_time"])
        max_pause_ms = max(max_pause_ms, pause_ms)
        if pause_ms >= 1200:
            pause_count += 1
    return speech_rate_wpm, pause_count, max_pause_ms


def transcribe_with_timestamps(path: Path, duration_seconds: int = 0) -> STTResult:
    settings = get_settings()
    if not settings.llm_api_key:
        raise STTError("未配置 LLM_API_KEY，无法调用 DashScope 语音识别")
    if not path.exists():
        raise STTError(f"音频文件不存在：{path}")

    try:
        import dashscope
        from dashscope.audio.asr import Recognition, RecognitionCallback
    except ImportError as exc:
        raise STTError("未安装 dashscope，请先安装依赖") from exc

    dashscope.api_key = settings.llm_api_key
    recognition_path, recognition_format = _prepare_recognition_file(path)
    recognition = Recognition(
        model=settings.stt_model,
        callback=RecognitionCallback(),
        format=recognition_format,
        sample_rate=settings.stt_sample_rate,
    )
    try:
        result = recognition.call(str(recognition_path), timestamp_alignment_enabled=True)
    except Exception as exc:
        raise STTError(f"语音识别调用失败：{exc}") from exc
    finally:
        if recognition_path != path:
            recognition_path.unlink(missing_ok=True)

    if getattr(result, "status_code", 200) != 200:
        raise STTError(getattr(result, "message", "语音识别失败"))

    sentences = _sentence_list(result)
    transcript = " ".join(str(item.get("text", "")).strip() for item in sentences if item.get("text")).strip()
    words = _collect_word_items(sentences)
    if not transcript and words:
        transcript = " ".join(item["text"] for item in words)
    speech_rate_wpm, pause_count, max_pause_ms = _metrics(words, transcript, duration_seconds)
    raw = {
        "request_id": getattr(result, "request_id", ""),
        "status_code": getattr(result, "status_code", None),
        "code": getattr(result, "code", ""),
        "message": getattr(result, "message", ""),
        "output": getattr(result, "output", {}),
        "usage": getattr(result, "usage", None),
    }
    return STTResult(
        transcript=transcript,
        timestamps=words or sentences,
        speech_rate_wpm=speech_rate_wpm,
        pause_count=pause_count,
        max_pause_ms=max_pause_ms,
        raw=raw,
    )
