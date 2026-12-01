"""Text the person reads, in their language. Code, logs and keys stay in English."""

MESSAGES = {
    "en": {
        "title": "FastAPI Agent Pod",
        "subtitle": "Agent Pod example: Python/FastAPI",
        "animation_alt": "Abstract animation",
        "who_am_i": "Who am I",
        "sse": "Server-sent events",
        "ws_echo": "WebSocket echo",
        "send": "Send",
        "handled_error": "An error the app handles",
        "call_fail": "Call /fail",
        "unauthorized": "Your session is not valid. Open the app again from the InfiniteStack.",
        "report_unavailable": "The report is temporarily unavailable. Try again in a few minutes.",
        "unexpected": "Something went wrong. If it keeps happening, contact your administrator.",
    },
    "pt": {
        "title": "Agent Pod em FastAPI",
        "subtitle": "Exemplo de Agent Pod: Python/FastAPI",
        "animation_alt": "Animação abstrata",
        "who_am_i": "Quem sou eu",
        "sse": "Eventos do servidor (SSE)",
        "ws_echo": "Eco por WebSocket",
        "send": "Enviar",
        "handled_error": "Um erro que o app trata",
        "call_fail": "Chamar /fail",
        "unauthorized": "Sua sessão não é válida. Abra o app de novo pelo InfiniteStack.",
        "report_unavailable": "O relatório está indisponível no momento. Tente de novo em alguns minutos.",
        "unexpected": "Algo deu errado. Se continuar, fale com o administrador.",
    },
}
DEFAULT = "en"


def language(accept_language):
    """The first language of Accept-Language the app has messages for ("pt-BR" -> "pt")."""
    for part in (accept_language or "").split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in MESSAGES:
            return code
    return DEFAULT


def message(accept_language, key):
    return MESSAGES[language(accept_language)][key]
