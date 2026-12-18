import asyncio, io
import av, numpy as np
from livekit_agent import custom_tts


def test_tts_decodes_mp3(monkeypatch):
    buf = io.BytesIO()
    with av.open(buf, "w", format="mp3") as out:
        stream = out.add_stream("mp3", rate=24000, layout="mono")
        frame = av.AudioFrame.from_ndarray(np.zeros((1, 24000), dtype=np.int16), format="s16", layout="mono")
        frame.sample_rate = 24000
        for packet in [*stream.encode(frame), *stream.encode(None)]:
            out.mux(packet)

    class Fake:
        def __init__(self, *a, **k): pass
        async def stream(self):
            yield {"type": "audio", "data": buf.getvalue()}

    monkeypatch.setattr(custom_tts.edge_tts, "Communicate", Fake)

    async def run():
        return await custom_tts.EdgeTTS().synthesize("hello").collect()

    assert asyncio.run(run()).duration > 0.8
