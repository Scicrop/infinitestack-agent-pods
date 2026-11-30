"""Messages shown to the person, in their language. Code, logs and keys stay in English."""

MESSAGES = {
    "en": {
        "unauthorized": "Your session is not valid. Open the app again from the InfiniteStack.",
        "report_unavailable": "The report is temporarily unavailable. Try again in a few minutes.",
    },
    "pt": {
        "unauthorized": "Sua sessão não é válida. Abra o app de novo pelo InfiniteStack.",
        "report_unavailable": "O relatório está indisponível no momento. Tente de novo em alguns minutos.",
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
