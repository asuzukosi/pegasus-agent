from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock

from openai.types.chat import ChatCompletionChunk

from pegasus.client.llm_client import LLMClient
from pegasus.client.response import StreamEventType
from pegasus.config.config import Config


def chunk(*choices, usage=None):
    return ChatCompletionChunk(
        id="chat-1",
        created=0,
        model="test",
        object="chat.completion.chunk",
        choices=list(choices),
        usage=usage,
    )


USAGE = {"prompt_tokens": 7, "completion_tokens": 3, "total_tokens": 10}


class StreamingTests(IsolatedAsyncioTestCase):
    async def complete(self, *chunks):
        client = LLMClient(Config())
        client._client = MagicMock()
        self.create = AsyncMock()
        client._client.chat.completions.create = self.create
        self.create.return_value.__aiter__.return_value = chunks
        events = [event async for event in client.chat_completion([], stream=True)]
        self.assertEqual(events[-1].type, StreamEventType.MESSAGE_COMPLETE)
        return events[-1]

    async def test_trailing_usage_preserves_finish_reason(self):
        event = await self.complete(
            chunk({"index": 0, "delta": {}, "finish_reason": "stop"}),
            chunk(usage=USAGE),
        )
        self.assertEqual(self.create.await_args.kwargs["stream_options"], {"include_usage": True})
        self.assertEqual(event.finish_reason, "stop")
        self.assertEqual(event.usage.prompt_tokens, 7)
        self.assertEqual(event.usage.completion_tokens, 3)
        self.assertEqual(event.usage.total_tokens, 10)

    async def test_usage_only_stream(self):
        event = await self.complete(chunk(usage=USAGE))
        self.assertIsNone(event.finish_reason)
        self.assertEqual(event.usage.total_tokens, 10)

    async def test_empty_stream(self):
        event = await self.complete()
        self.assertIsNone(event.finish_reason)
        self.assertIsNone(event.usage)

    async def test_later_choice_without_finish_reason(self):
        event = await self.complete(
            chunk({"index": 0, "delta": {}, "finish_reason": "length"}),
            chunk({"index": 0, "delta": {}, "finish_reason": None}),
        )
        self.assertEqual(event.finish_reason, "length")
