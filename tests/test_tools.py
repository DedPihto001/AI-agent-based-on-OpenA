"""
Тесты инструментов агента.

Сеть не используется: ответы внешних API (Open-Meteo, CoinGecko, open.er-api.com)
подменяются через monkeypatch. Проверяются калькулятор (включая безопасность),
погода, крипта, валюты, файлы и генерация QR-кодов.
"""

import pytest

from agent import tools


class FakeResp:
    """Минимальная заглушка ответа requests с нужным JSON."""

    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


# ---------------------------------------------------------------------------
# Калькулятор
# ---------------------------------------------------------------------------

def test_calculator_arithmetic():
    assert tools.calculator("2 + 2") == "2 + 2 = 4"


def test_calculator_complex():
    result = tools.calculator("(2**10 + sqrt(144)) / log2(64)")
    assert result.endswith("172.66666666666666")


def test_calculator_functions_and_constants():
    assert tools.calculator("sin(pi/2) + cos(0)").endswith("2.0")


def test_calculator_blocks_code_execution():
    # попытка импорта/вызова произвольного кода должна быть отклонена
    assert "Разрешены только вызовы" in tools.calculator("__import__('os').system('dir')")


def test_calculator_blocks_attribute_calls():
    # доступ к атрибутам объектов (dunder-атрибуты и т.п.) запрещён
    assert "запрещённая конструкция" in tools.calculator("().__class__.__base__")


def test_calculator_unknown_name():
    assert "Неизвестное имя" in tools.calculator("hack(1)")


def test_calculator_syntax_error():
    assert "Не удалось вычислить" in tools.calculator("2 +")


# ---------------------------------------------------------------------------
# Погода (подменённый Open-Meteo)
# ---------------------------------------------------------------------------

def test_weather(monkeypatch):
    def fake_get(url, params=None, timeout=None):
        assert timeout == tools.DEFAULT_TIMEOUT  # таймаут обязан быть
        if "geocoding-api" in url:
            return FakeResp({"results": [{
                "latitude": 55.75, "longitude": 37.62,
                "name": "Москва", "country": "Россия",
            }]})
        return FakeResp({"current": {
            "time": "2026-12-04T12:00",
            "temperature_2m": -4.7,
            "apparent_temperature": -8.0,
            "weather_code": 3,           # пасмурно
            "wind_speed_10m": 8.0,
            "relative_humidity_2m": 85,
        }})

    monkeypatch.setattr(tools.requests, "get", fake_get)
    out = tools.get_weather("Москва")
    assert "Москва" in out and "-4.7 °C" in out
    assert "пасмурно" in out and "8.0 км/ч" in out


def test_weather_unknown_city(monkeypatch):
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, params=None, timeout=None: FakeResp({"results": []}))
    assert "не найден" in tools.get_weather("Ниоткуда")


# ---------------------------------------------------------------------------
# Крипта и валюты (подменённые API)
# ---------------------------------------------------------------------------

def test_crypto_price(monkeypatch):
    payload = {"bitcoin": {"rub": 4217516.0}}
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, params=None, timeout=None: FakeResp(payload))
    assert tools.get_crypto_price("bitcoin", "rub") == "1 bitcoin = 4,217,516.00 RUB"


def test_crypto_price_unknown_coin(monkeypatch):
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, params=None, timeout=None: FakeResp({}))
    assert "Проверьте id монеты" in tools.get_crypto_price("notacoin")


def test_currency_rate(monkeypatch):
    payload = {
        "result": "success",
        "time_last_update_utc": "Fri, 04 Dec 2026 00:02:32 +0000",
        "rates": {"EUR": 0.9241, "RUB": 82.72},
    }
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, params=None, timeout=None: FakeResp(payload))
    out = tools.get_currency_rate("USD", "EUR,RUB")
    assert "1 USD = 0.9241 EUR" in out and "1 USD = 82.72 RUB" in out


def test_currency_rate_unknown_code(monkeypatch):
    payload = {"result": "success", "rates": {"EUR": 0.92}}
    monkeypatch.setattr(tools.requests, "get",
                        lambda url, params=None, timeout=None: FakeResp(payload))
    assert "Неизвестные коды валют" in tools.get_currency_rate("USD", "XXX")


# ---------------------------------------------------------------------------
# Файлы
# ---------------------------------------------------------------------------

def test_file_write_and_read():
    tools.file_write("test_notes.txt", "привет, агент")
    try:
        assert tools.file_read("test_notes.txt") == "привет, агент"
    finally:
        tools._resolve("test_notes.txt").unlink()


def test_file_read_missing():
    assert "Файл не найден" in tools.file_read("no_such_file_42.txt")


# ---------------------------------------------------------------------------
# QR-код
# ---------------------------------------------------------------------------

def test_generate_qr():
    out = tools.generate_qr("https://example.com", "test_qr.png")
    try:
        assert "QR-код" in out
        path = tools._resolve("test_qr.png")
        assert path.exists() and path.stat().st_size > 0
        with path.open("rb") as fh:
            assert fh.read(8) == b"\x89PNG\r\n\x1a\n"  # валидная сигнатура PNG
    finally:
        tools._resolve("test_qr.png").unlink(missing_ok=True)
