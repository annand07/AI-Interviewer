import uuid
import edge_tts
from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, tts


class EdgeTTS(tts.TTS):
    def __init__(self, voice="en-IN-PrabhatNeural", rate="+0%"):
        super().__init__(capabilities=tts.TTSCapabilities(streaming=False),
                         sample_rate=24000, num_channels=1)
        self.voice, self.rate = voice, rate

    def synthesize(self, text, *, conn_options=DEFAULT_API_CONNECT_OPTIONS):
        return _Stream(tts=self, input_text=text, conn_options=conn_options)


class _Stream(tts.ChunkedStream):
    async def _run(self, output_emitter):
        # LiveKit decodes the MP3 itself, so no FFmpeg subprocess is needed.
        output_emitter.initialize(request_id=uuid.uuid4().hex, sample_rate=24000,
                                  num_channels=1, mime_type="audio/mpeg")
        speech = edge_tts.Communicate(self.input_text, self._tts.voice, rate=self._tts.rate)
        async for chunk in speech.stream():
            if chunk["type"] == "audio":
                output_emitter.push(chunk["data"])
        output_emitter.flush()
