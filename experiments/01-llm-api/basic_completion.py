"""实验一：打印请求、完整响应和关键字段。"""
from common import ChatClient, parser, run, show


def main() -> None:
    args = parser(__doc__).parse_args()
    with ChatClient(args.online, call_limit=1) as client:
        result = client.complete([{"role": "user", "content": "请用一句话解释大语言模型。"}])
        show("观察字段", {key: result.get(key) for key in ("usage", "choices")})


if __name__ == "__main__":
    run(main)
