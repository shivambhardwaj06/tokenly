"""Local Qwen2.5-7B-Instruct provider using Hugging Face Transformers.

Loads the pretrained model lazily via `AutoTokenizer` and `AutoModelForCausalLM`.
Hardware note:
- Full fp16 inference for Qwen2.5-7B-Instruct requires ~14 GB VRAM.
- 4-bit quantized inference (`LLM_LOAD_IN_4BIT=true`) requires ~5-6 GB VRAM + bitsandbytes.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

from app.core.config import get_settings
from app.core.exceptions import ProviderUnavailableError
from app.schemas.api import OptimizationOptions, ProviderStatus
from app.services.providers.base import (
    LLMProvider,
    OptimizationResult,
    build_optimization_prompts,
)

logger = logging.getLogger(__name__)


class QwenLocalProvider(LLMProvider):
    provider_id = "local_qwen"
    display_name = "Qwen2.5-7B-Instruct (Local Transformers)"
    kind = "local_llm"
    requires_api_key = False

    def __init__(self):
        self.settings = get_settings()
        self._tokenizer: Any = None
        self._model: Any = None
        self._load_error: Optional[str] = None
        self._deps_checked: bool = False
        self._deps_available: bool = False
        self._cuda_info: str = ""

    def _check_dependencies(self) -> bool:
        if self._deps_checked:
            return self._deps_available
        self._deps_checked = True
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: F401

            self._deps_available = True
            if torch.cuda.is_available():
                props = torch.cuda.get_device_properties(0)
                vram_gb = round(props.total_memory / (1024**3), 1)
                self._cuda_info = f"CUDA GPU detected: {props.name} ({vram_gb} GB VRAM)"
            else:
                self._cuda_info = "No CUDA GPU available (CPU mode only)."
        except ImportError as exc:
            self._deps_available = False
            self._load_error = (
                "PyTorch / Hugging Face Transformers are not installed. "
                "Install optional ML dependencies from backend/requirements-ml.txt "
                f"to run {self.settings.llm_model_id} locally. Details: {exc}"
            )
        return self._deps_available

    def get_status(self) -> ProviderStatus:
        deps_ok = self._check_dependencies()
        loaded = self._model is not None and self._tokenizer is not None
        if loaded:
            notes = f"Loaded in memory ({self.settings.llm_model_id}). {self._cuda_info}".strip()
        elif deps_ok:
            notes = (
                f"Dependencies installed. Model '{self.settings.llm_model_id}' will load lazily "
                f"on first request via AutoTokenizer & AutoModelForCausalLM. {self._cuda_info}"
            )
        else:
            notes = self._load_error or "Transformers dependencies not installed."

        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            kind="local_llm",
            model=self.settings.llm_model_id,
            configured=True,
            available=deps_ok,
            loaded=loaded,
            requires_api_key=False,
            notes=notes,
        )

    def _resolve_dtype(self, torch_module: Any):
        pref = self.settings.llm_dtype.lower()
        if pref == "float16":
            return torch_module.float16
        if pref == "bfloat16":
            return torch_module.bfloat16
        if pref == "float32":
            return torch_module.float32
        if torch_module.cuda.is_available():
            return torch_module.bfloat16 if torch_module.cuda.is_bf16_supported() else torch_module.float16
        return torch_module.float32

    def _ensure_loaded(self) -> None:
        if self._model is not None and self._tokenizer is not None:
            return
        if not self._check_dependencies():
            raise ProviderUnavailableError(
                self._load_error or "Local Qwen dependencies are not installed."
            )

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        model_id = self.settings.llm_model_id
        offload_folder = str(self.settings.resolve_path(self.settings.llm_offload_folder))
        logger.info("Loading local model %s with AutoTokenizer / AutoModelForCausalLM", model_id)

        try:
            self._tokenizer = AutoTokenizer.from_pretrained(model_id)
            load_kwargs: dict[str, Any] = {
                "torch_dtype": self._resolve_dtype(torch),
                "low_cpu_mem_usage": True,
                "offload_folder": offload_folder,
            }

            if self.settings.llm_load_in_4bit:
                from transformers import BitsAndBytesConfig

                load_kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_quant_type="nf4",
                )
                load_kwargs["device_map"] = "auto"
            elif self.settings.llm_device == "auto":
                load_kwargs["device_map"] = "auto" if torch.cuda.is_available() else "cpu"
            elif self.settings.llm_device == "cuda":
                load_kwargs["device_map"] = "cuda"
            else:
                load_kwargs["device_map"] = "cpu"

            self._model = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)
            self._model.eval()
            self._load_error = None
        except Exception as exc:
            self._model = None
            self._tokenizer = None
            self._load_error = (
                f"Failed to load local model '{model_id}': {exc}. "
                "Verify disk space, RAM/VRAM (Qwen2.5-7B-Instruct needs ~14 GB VRAM in fp16 "
                "or ~5-6 GB in 4-bit), and Hugging Face connectivity."
            )
            raise ProviderUnavailableError(self._load_error) from exc

    def _generate_sync(self, text: str, options: OptimizationOptions) -> str:
        self._ensure_loaded()
        import torch

        system_prompt, user_prompt = build_optimization_prompts(text, options)
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        prompt_text = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = self._tokenizer([prompt_text], return_tensors="pt")
        device = next(self._model.parameters()).device
        inputs = {k: v.to(device) for k, v in inputs.items()}

        do_sample = self.settings.llm_temperature > 0.0
        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": self.settings.llm_max_new_tokens,
            "do_sample": do_sample,
            "pad_token_id": self._tokenizer.eos_token_id,
        }
        if do_sample:
            gen_kwargs["temperature"] = self.settings.llm_temperature

        with torch.no_grad():
            output_ids = self._model.generate(**inputs, **gen_kwargs)

        generated = output_ids[0][inputs["input_ids"].shape[1] :]
        return self._tokenizer.decode(generated, skip_special_tokens=True).strip()

    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        optimized = await asyncio.to_thread(self._generate_sync, text, options)
        changes = ["Optimized using local Qwen2.5-7B-Instruct (Hugging Face Transformers)."]
        if options.summarize:
            changes.append("Applied explicit user-requested summarization.")
        return OptimizationResult(
            optimized_text=optimized or text,
            provider_id=self.provider_id,
            model_name=self.settings.llm_model_id,
            changes_applied=changes,
            warnings=[],
        )
