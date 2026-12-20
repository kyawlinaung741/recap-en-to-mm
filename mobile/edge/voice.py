import asyncio
import edge_tts

def speak(text, voice, destination):
    async def run():
        request = edge_tts.Communicate(text.decode(), voice.decode(), connect_timeout=10, receive_timeout=25, max_retries=0)
        await asyncio.wait_for(request.save(destination.decode()), timeout=50)
    asyncio.run(run())
