"""Thin LLM client layer: Claude when ANTHROPIC_API_KEY is set, offline mock otherwise."""

from __future__ import annotations

import json
import os
import re
from typing import Protocol


class LLM(Protocol):
    def complete(self, system: str, prompt: str) -> str: ...


class ClaudeLLM:
    def __init__(self, model: str | None = None, max_tokens: int = 1024) -> None:
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install the 'anthropic' package: pip install -r requirements.txt") from exc
        self._client = anthropic.Anthropic()
        self.model = model or os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
        self.max_tokens = max_tokens

    def complete(self, system: str, prompt: str) -> str:  # pragma: no cover - network
        msg = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(block.text for block in msg.content if block.type == "text")


class MockLLM:
    """Deterministic template-based drafts, so the pipeline runs offline."""

    def complete(self, system: str, prompt: str) -> str:
        task_type = re.search(r"^TYPE: (.+)$", prompt, re.MULTILINE).group(1)
        inputs = json.loads(re.search(r"^INPUT: (.+)$", prompt, re.MULTILINE).group(1))
        name = inputs.get("product_name", "Produto")
        brand = inputs.get("brand", "")
        kw = inputs.get("keyword", name)
        specs = [s.strip() for s in inputs.get("specs", "").split(";") if s.strip()]

        if task_type == "seo_meta":
            title = f"{kw.title()} | {name}"[:60]
            desc = f"Compre {name} {brand} com envio para todo o Brasil. {', '.join(specs[:2])}. Atendimento especializado."
            return f"TITLE: {title}\nDESCRIPTION: {desc[:160]}"
        if task_type == "image_alt_text":
            return f"{name} {brand} visto de frente, com painel de controles em destaque"[:125]
        if task_type == "faq":
            return "\n".join(
                [
                    f"P: O {name} funciona com o meu computador?",
                    "R: Consulte as especificações de conexão na página do produto.",
                    f"P: O {name} tem garantia?",
                    "R: Sim, garantia do fabricante conforme a nota fiscal.",
                    "P: Vocês enviam para todo o Brasil?",
                    "R: Sim, com rastreamento.",
                ]
            )
        spec_text = "; ".join(specs) if specs else "recursos pensados para produção musical"
        return (
            f"O {name}, da {brand}, é uma escolha sólida para quem procura um {kw} confiável no estúdio "
            f"e no palco. Entre os destaques estão: {spec_text}. "
            "A construção robusta e a interface direta permitem que você passe menos tempo em menus "
            "e mais tempo criando. É indicado tanto para quem está montando o primeiro setup quanto para "
            "produtores experientes que querem ampliar as possibilidades sonoras. Confira as especificações "
            "completas, tire suas dúvidas com nossa equipe e leve para casa um equipamento escolhido "
            "por quem entende de áudio."
        )


def get_llm(force_mock: bool = False) -> LLM:
    if force_mock or not os.getenv("ANTHROPIC_API_KEY"):
        return MockLLM()
    return ClaudeLLM()
