// Text the person reads, in their language. Code, logs and keys stay in English.
const MESSAGES = {
  en: {
    title: "Node.js Agent Pod",
    subtitle: "Agent Pod example: Node.js/Express",
    animation_alt: "Abstract animation",
    who_am_i: "Who am I",
    unauthorized: "Your session is not valid. Open the app again from the InfiniteStack.",
    not_found: "This page does not exist.",
    unexpected: "Something went wrong. If it keeps happening, contact your administrator.",
  },
  pt: {
    title: "Agent Pod em Node.js",
    subtitle: "Exemplo de Agent Pod: Node.js/Express",
    animation_alt: "Animação abstrata",
    who_am_i: "Quem sou eu",
    unauthorized: "Sua sessão não é válida. Abra o app de novo pelo InfiniteStack.",
    not_found: "Esta página não existe.",
    unexpected: "Algo deu errado. Se continuar, fale com o administrador.",
  },
};
const DEFAULT = "en";

/** The first language of Accept-Language there are messages for ("pt-BR" becomes "pt"). */
export function language(req) {
  for (const part of (req.get("accept-language") || "").split(",")) {
    const code = part.split(";")[0].trim().toLowerCase().split("-")[0];
    if (MESSAGES[code]) return code;
  }
  return DEFAULT;
}

export function message(req, key) {
  return MESSAGES[language(req)][key];
}
