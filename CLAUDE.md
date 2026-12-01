# CLAUDE.md

As instruções do projeto ficam em [AGENTS.md](AGENTS.md), compartilhadas com outros agentes. Elas são importadas abaixo.

@AGENTS.md

## Específico do Claude Code

- Antes de criar ou portar um pod, leia o [POD_CONTRACT.md](POD_CONTRACT.md). Para portar um app que
  já existe, siga o [HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md).
- Para validar um pod, rode-o como o IS roda, com o prefixo `/api/plugins/<id>`, como na seção
  "Testar como o IS roda, sem o IS" do guia de migração da tecnologia, e abra as páginas no
  navegador. Confira também que o app ainda roda do jeito de sempre, sem o IS. Ambientes virtuais,
  caches e downloads ficam fora do repositório.
- Não faça commit, push nem bump de versão sem pedido explícito.
- Nunca assine commits, PRs ou comentários como Claude: sem `Co-Authored-By: Claude` e sem
  "Generated with Claude Code". A autoria é a identidade git da máquina.
- Só ASCII simples no lugar dos caracteres tipográficos da tabela do contrato, inclusive nos `.md`.
