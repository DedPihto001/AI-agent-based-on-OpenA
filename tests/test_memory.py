"""
Тесты долговременной памяти (memory.json).

Регрессия по замечанию куратора: сообщения роли tool без связанного
assistant-сообщения с tool_calls давали некорректную историю при перезапуске.
Память должна хранить только пары «запрос пользователя → итоговый ответ».
"""

import json

from agent import agent


def _dialog_with_tool_calls() -> list[dict]:
    """Диалог с полным фрагментом tool-calling, как его видит Agent.run()."""
    return [
        {"role": "user", "content": "Сколько стоит биткоин в рублях?"},
        {"role": "assistant", "content": None, "tool_calls": [
            {"id": "call_1", "type": "function",
             "function": {"name": "get_crypto_price", "arguments": '{"coin": "bitcoin", "currency": "rub"}'}},
        ]},
        {"role": "tool", "tool_call_id": "call_1", "content": "1 bitcoin = 4,217,516.00 RUB"},
        {"role": "assistant", "content": "Сейчас 1 биткоин стоит примерно 4 217 516 рублей."},
        # следующий шаг диалога
        {"role": "user", "content": "А litecoin?"},
        {"role": "assistant", "content": "1 litecoin = 3,900.00 RUB."},
    ]


def test_save_memory_keeps_only_user_assistant_pairs(tmp_path, monkeypatch):
    fake_path = tmp_path / "memory.json"
    monkeypatch.setattr(agent, "MEMORY_PATH", fake_path)

    agent.save_memory(_dialog_with_tool_calls())

    data = json.loads(fake_path.read_text(encoding="utf-8"))
    roles = [m["role"] for m in data["messages"]]
    # ни tool-сообщений, ни «пустых» assistant без ответа в памяти быть не должно
    assert roles == ["user", "assistant", "user", "assistant"]
    assert data["messages"][1]["content"].startswith("Сейчас 1 биткоин")


def test_load_memory_after_tool_dialog(tmp_path, monkeypatch):
    fake_path = tmp_path / "memory.json"
    monkeypatch.setattr(agent, "MEMORY_PATH", fake_path)

    agent.save_memory(_dialog_with_tool_calls())
    loaded = agent.load_memory()

    # история валидна: только пары user/assistant, содержимое не потеряно
    assert [m["role"] for m in loaded] == ["user", "assistant", "user", "assistant"]
    assert "litecoin" in loaded[2]["content"]


def test_load_memory_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(agent, "MEMORY_PATH", tmp_path / "not_exists.json")
    assert agent.load_memory() == []


def test_load_memory_corrupted_file(tmp_path, monkeypatch):
    fake_path = tmp_path / "memory.json"
    fake_path.write_text("{ это не json", encoding="utf-8")
    monkeypatch.setattr(agent, "MEMORY_PATH", fake_path)
    assert agent.load_memory() == []  # агент не падает на битой памяти
