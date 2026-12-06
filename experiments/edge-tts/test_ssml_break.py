"""Single isolated test of a literal 250 ms SSML break with edge-tts 7.4.2."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
import edge_tts
from edge_tts.config import TTSConfig
from edge_tts.constants import SEC_MS_GEC_VERSION, WSS_HEADERS, WSS_URL
from edge_tts.drm import DRM
from edge_tts.network import SSL_CTX, ws_receive_timeout
from edge_tts.protocol import connect_id, date_to_string, get_headers_and_data, mkssml, ssml_headers_plus_data


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "output"


def make_ssml() -> str:
    config = TTSConfig("en-US-AriaNeural", "+0%", "+0%", "+0Hz", "SentenceBoundary")
    # mkssml is edge-tts 7.4.2's own wrapper; supply a trusted literal markup fragment
    # in its escaped_text slot so only the break element remains XML markup.
    fragment = "And I know what you're thinking,<break time='250ms'/> too."
    return mkssml(config, fragment)


async def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    mp3_path = OUTPUT / f"ssml-break-250ms-{stamp}.mp3"
    log_path = OUTPUT / f"ssml-break-250ms-{stamp}.json"
    connection_id = connect_id()
    url = (
        f"{WSS_URL}&ConnectionId={connection_id}"
        f"&Sec-MS-GEC={DRM.generate_sec_ms_gec()}"
        f"&Sec-MS-GEC-Version={SEC_MS_GEC_VERSION}"
    )
    ssml = make_ssml()
    received_paths: list[str] = []
    frames: list[str] = []
    audio = bytearray()

    async with aiohttp.ClientSession(trust_env=True) as session:
        async with session.ws_connect(
            url,
            compress=15,
            headers=DRM.headers_with_muid(WSS_HEADERS),
            ssl=SSL_CTX,
            **ws_receive_timeout(60),
        ) as websocket:
            config_request = (
                f"X-Timestamp:{date_to_string()}\r\n"
                "Content-Type:application/json; charset=utf-8\r\n"
                "Path:speech.config\r\n\r\n"
                '{"context":{"synthesis":{"audio":{"metadataoptions":{'
                '"sentenceBoundaryEnabled":"false","wordBoundaryEnabled":"false"},'
                '"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n'
            )
            await websocket.send_str(config_request)
            await websocket.send_str(ssml_headers_plus_data(connect_id(), date_to_string(), ssml))
            async for message in websocket:
                frames.append(f"type={message.type.name}")
                if message.type == aiohttp.WSMsgType.TEXT:
                    header_bytes = message.data.encode("utf-8")
                    boundary = header_bytes.find(b"\r\n\r\n")
                    if boundary < 0:
                        received_paths.append(f"malformed text frame: {message.data[:500]}")
                        continue
                    headers, body = get_headers_and_data(header_bytes, boundary)
                    path = headers.get(b"Path", b"").decode("utf-8", "replace")
                    received_paths.append(path)
                    frames.append("headers=" + repr({k.decode('utf-8', 'replace'): v.decode('utf-8', 'replace') for k, v in headers.items()}))
                    if path == "turn.end":
                        break
                    if path == "response":
                        received_paths.append(body.decode("utf-8", "replace")[:2000])
                elif message.type == aiohttp.WSMsgType.BINARY:
                    headers, body = get_headers_and_data(message.data, int.from_bytes(message.data[:2], "big"))
                    path = headers.get(b"Path", b"").decode("utf-8", "replace")
                    frames.append("binary_headers=" + repr({k.decode('utf-8', 'replace'): v.decode('utf-8', 'replace') for k, v in headers.items()}))
                    if path == "audio" and headers.get(b"Content-Type") == b"audio/mpeg":
                        audio.extend(body)
                elif message.type == aiohttp.WSMsgType.ERROR:
                    raise RuntimeError(f"WebSocket error: {websocket.exception()}")
            frames.append(f"close_code={websocket.close_code}")

    result = {
        "edge_tts_version": edge_tts.__version__,
        "ssml": ssml,
        "received_paths": received_paths,
        "frames": frames,
        "audio_bytes": len(audio),
        "mp3": mp3_path.name if audio else None,
        "status": "success" if audio else "no_audio",
    }
    if audio:
        mp3_path.write_bytes(audio)
    log_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
