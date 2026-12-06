"""Generate isolated Edge TTS punctuation, SSML and voice comparison samples."""

from __future__ import annotations

import asyncio
import csv
import datetime
import os
import re
from pathlib import Path

import aiohttp
import edge_tts
from edge_tts.config import TTSConfig
from edge_tts.constants import SEC_MS_GEC_VERSION, WSS_HEADERS, WSS_URL
from edge_tts.drm import DRM
from edge_tts.network import SSL_CTX, ws_receive_timeout
from edge_tts.protocol import connect_id, date_to_string, get_headers_and_data, ssml_headers_plus_data


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
RATE = "+0%"
DEFAULT_VOICE = "en-US-AriaNeural"
PASSAGE = (
    "And I know what you're thinking, too. "
    "Appreciation is foundational. "
    "Gratitude is transactional. "
    "To show gratitude, you are actually receiving something."
)
SENTENCES = [
    "And I know what you're thinking, too.",
    "Appreciation is foundational.",
    "Gratitude is transactional.",
    "To show gratitude, you are actually receiving something.",
]
VOICES = [
    "en-US-AriaNeural",
    "en-US-JennyNeural",
    "en-US-GuyNeural",
    "en-GB-SoniaNeural",
]


def ssml_with_breaks(text: str, milliseconds: int) -> str:
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    escaped = re.sub(r",(?=\s)", f',<break time="{milliseconds}ms"/>', escaped)
    escaped = re.sub(r"\.(?=\s|$)", f'.<break time="{milliseconds}ms"/>', escaped)
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
        '<voice name="en-US-AriaNeural"><prosody pitch="+0Hz" rate="+0%" volume="+0%">'
        f"{escaped}</prosody></voice></speak>"
    )


async def save_ssml_sample(name: str, ssml: str) -> dict[str, str]:
    """Send literal SSML over Edge's websocket; Communicate accepts plain text only."""
    path = OUTPUT / f"{name}.mp3"
    tc = TTSConfig(DEFAULT_VOICE, RATE, "+0%", "+0Hz", "SentenceBoundary")
    voice = tc.voice
    ssml = ssml.replace('voice name="en-US-AriaNeural"', f'voice name="{voice}"')
    audio_bytes = bytearray()
    async with aiohttp.ClientSession(trust_env=True) as session:
        async with session.ws_connect(
            f"{WSS_URL}&ConnectionId={connect_id()}"
            f"&Sec-MS-GEC={DRM.generate_sec_ms_gec()}"
            f"&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}",
            compress=15,
            headers=DRM.headers_with_muid(WSS_HEADERS),
            ssl=SSL_CTX,
            **ws_receive_timeout(60),
        ) as websocket:
            stamp = date_to_string()
            await websocket.send_str(
                f"X-Timestamp:{stamp}\r\nContent-Type:application/json; charset=utf-8\r\n"
                "Path:speech.config\r\n\r\n"
                '{"context":{"synthesis":{"audio":{"metadataoptions":{'
                '"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"false"},'
                '"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n'
            )
            await websocket.send_str(ssml_headers_plus_data(connect_id(), stamp, ssml))
            async for message in websocket:
                if message.type == aiohttp.WSMsgType.BINARY:
                    packet = message.data
                    if len(packet) < 2:
                        continue
                    header_len = int.from_bytes(packet[:2], "big")
                    try:
                        headers, data = get_headers_and_data(packet, header_len)
                    except (ValueError, IndexError):
                        continue
                    if headers.get(b"Path") == b"audio" and headers.get(b"Content-Type") == b"audio/mpeg":
                        audio_bytes.extend(data)
                elif message.type == aiohttp.WSMsgType.TEXT:
                    if "Path:turn.end" in message.data:
                        break
                    if "Path:response" in message.data:
                        print(f"SSML service response frame: {message.data[:800]}")
                elif message.type == aiohttp.WSMsgType.ERROR:
                    raise RuntimeError(f"Edge websocket error: {websocket.exception()}")
    if not audio_bytes:
        raise RuntimeError("Edge TTS returned no audio for literal SSML request")
    path.write_bytes(audio_bytes)
    return {"file": path.name, "voice": DEFAULT_VOICE, "rate": RATE, "input": ssml}


async def save_sample(name: str, text: str, voice: str = DEFAULT_VOICE) -> dict[str, str]:
    path = OUTPUT / f"{name}.mp3"
    await edge_tts.Communicate(text, voice, rate=RATE).save(str(path))
    return {"file": path.name, "voice": voice, "rate": RATE, "input": text}


async def main() -> None:
    global OUTPUT
    batch = datetime.datetime.now().strftime("run-%Y%m%d-%H%M%S")
    output = OUTPUT / batch
    output.mkdir(parents=True, exist_ok=False)
    OUTPUT = output
    manifest: list[dict[str, str]] = []
    punctuation_cases = {
        "punct_original": PASSAGE,
        "punct_no_comma": PASSAGE.replace(",", ""),
        "punct_period_to_comma": PASSAGE.replace(". ", ", "),
        "punct_question": PASSAGE.replace("thinking, too.", "thinking, too?"),
    }
    for name, text in punctuation_cases.items():
        manifest.append(await save_sample(name, text))
    for ms in (250, 500):
        manifest.append(await save_ssml_sample(f"ssml_break_{ms}ms", ssml_with_breaks(PASSAGE, ms)))
    for index, sentence in enumerate(SENTENCES, start=1):
        manifest.append(await save_sample(f"dictation_sentence_{index}", sentence))
    for voice in VOICES:
        manifest.append(await save_sample(f"voice_{voice}", PASSAGE, voice))

    manifest_path = OUTPUT / "manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=["file", "voice", "rate", "input"])
        writer.writeheader()
        writer.writerows(manifest)
    print(f"Generated {len(manifest)} samples in: {OUTPUT}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    asyncio.run(main())
