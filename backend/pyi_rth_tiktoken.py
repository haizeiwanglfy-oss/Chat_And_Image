"""PyInstaller runtime hook — register tiktoken encoding plugins in frozen builds."""

import tiktoken_ext.openai_public  # noqa: F401
