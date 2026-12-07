"""实验二：对比携带历史与不携带历史的请求。"""
from common import ChatClient, message, parser, run, show


def main() -> None:
    args = parser(__doc__).parse_args()
    with ChatClient(args.online, call_limit=3) as client:
        history = [{"role": "user", "content": "请记住：本次实验的代号是蓝鲸。"}]
        first = client.complete(history)
        history.append(message(first))
        question = {"role": "user", "content": "本次实验的代号是什么？如果不知道请明确说明。"}
        with_history = client.complete([*history, question])
        without_history = client.complete([question])
        show("对比", {"携带历史": message(with_history)["content"],
                      "不携带历史": message(without_history)["content"]})


if __name__ == "__main__":
    run(main)
