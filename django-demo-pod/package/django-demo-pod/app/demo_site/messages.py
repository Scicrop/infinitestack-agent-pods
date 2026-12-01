"""Text the person reads, in their language. Code, logs and keys stay in English."""

MESSAGES = {
    "en": {
        "title": "Django Agent Pod",
        "subtitle": "Agent Pod example: Python/Django",
        "animation_alt": "Abstract animation",
        "who_am_i": "Who am I",
        "handled_error": "An error the app handles",
        "call_fail": "Call /fail",
        "unauthorized": "Your session is not valid. Open the app again from the InfiniteStack.",
        "report_unavailable": "The report is temporarily unavailable. Try again in a few minutes.",
        "not_found": "This page does not exist.",
    },
    "pt": {
        "title": "Agent Pod em Django",
        "subtitle": "Exemplo de Agent Pod: Python/Django",
        "animation_alt": "Animação abstrata",
        "who_am_i": "Quem sou eu",
        "handled_error": "Um erro que o app trata",
        "call_fail": "Chamar /fail",
        "unauthorized": "Sua sessão não é válida. Abra o app de novo pelo InfiniteStack.",
        "report_unavailable": "O relatório está indisponível no momento. Tente de novo em alguns minutos.",
        "not_found": "Esta página não existe.",
    },
}
DEFAULT = "en"


def language(request):
    """The first language of Accept-Language the app has messages for ("pt-BR" -> "pt")."""
    for part in request.headers.get("Accept-Language", "").split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in MESSAGES:
            return code
    return DEFAULT


def message(request, key):
    return MESSAGES[language(request)][key]
