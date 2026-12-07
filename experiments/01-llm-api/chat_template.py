"""实验三：两种教学模板，或 Qwen / TinyLlama 真实 Tokenizer 的序列化对比。"""
from __future__ import annotations

import argparse

from common import ExperimentError, run, show

MESSAGES = [{"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
            {"role": "user", "content": "Explain chat templates"}]
# Synthetic fixtures illustrate formats; they are NOT the official model templates.
TEMPLATES = {
    "教学 ChatML": "{% for m in messages %}{{ '<|im_start|>' + m['role'] + '\\n' + m['content'] + '<|im_end|>\\n' }}{% endfor %}{% if add_generation_prompt %}{{ '<|im_start|>assistant\\n' }}{% endif %}",
    "教学 role tags": "{% for m in messages %}{{ '<|' + m['role'] + '|>\\n' + m['content'] + '</s>\\n' }}{% endfor %}{% if add_generation_prompt %}{{ '<|assistant|>\\n' }}{% endif %}",
}
MODEL_IDS = ("Qwen/Qwen2.5-0.5B-Instruct", "TinyLlama/TinyLlama-1.1B-Chat-v1.0")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--real", action="store_true", help="使用两种真实 Tokenizer，默认只读本机缓存")
    cli.add_argument("--download", action="store_true", help="允许从 Hugging Face 下载 Tokenizer（不下载模型权重）")
    args = cli.parse_args()
    if args.download and not args.real:
        cli.error("--download 需要同时指定 --real")
    try:
        from transformers import AutoTokenizer, PreTrainedTokenizerFast
        from tokenizers import Tokenizer
        from tokenizers.models import WordLevel
    except ImportError:
        raise ExperimentError("请先执行 uv sync --locked --extra templates") from None
    show("相同 messages", MESSAGES)
    for name in (MODEL_IDS if args.real else TEMPLATES):
        try:
            if args.real:
                tokenizer = AutoTokenizer.from_pretrained(
                    name, local_files_only=not args.download, trust_remote_code=False)
            else:
                tokenizer = PreTrainedTokenizerFast(
                    tokenizer_object=Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]")),
                    unk_token="[UNK]", chat_template=TEMPLATES[name])
            rendered = tokenizer.apply_chat_template(MESSAGES, tokenize=False, add_generation_prompt=True)
            show(name, {"serialized": rendered, "repr": repr(rendered),
                        "source": "real tokenizer" if args.real else "synthetic fixture"})
        except (OSError, ValueError) as exc:
            raise ExperimentError(f"Tokenizer 加载/模板失败：{type(exc).__name__}；可检查缓存或显式 --download") from None


if __name__ == "__main__":
    run(main)
