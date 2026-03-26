from __future__ import annotations

import os
from typing import Optional

from openai import OpenAI


class QwenClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        model: str = "qwen-plus-2025-04-28",
    ) -> None:
        self.api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise ValueError("未找到 DASHSCOPE_API_KEY 环境变量")
        self.client = OpenAI(api_key=self.api_key, base_url=base_url)
        self.model = model

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.1) -> str:
        completion = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
        )
        return completion.choices[0].message.content or ""
