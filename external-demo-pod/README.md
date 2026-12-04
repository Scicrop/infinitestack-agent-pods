# external-demo-pod

Exemplo de **app externo** ([EXTERNAL.md](../EXTERNAL.md)): o cliente implanta o app com o pipeline
dele, e o IS só autentica, encaminha e assina quem está chamando. O app confere o `X-IS-Identity` e
recusa (401) quem chega pela URL dele sem passar pelo IS.

```
external-demo-pod/
|-- package/external-demo-pod/   o .ispz: manifest e permissões, sem código
|-- service/                     o app que o cliente implanta (FastAPI)
|   |-- main.py
|   `-- is_identity.py           confere o X-IS-Identity; biblioteca padrão, copie para o seu app
|-- tools/token_dev.py           gera tokens como o IS, para teste local
|-- tests/                       pytest
`-- Dockerfile                   a imagem que o cliente monta
```

## Ambiente

| Variável | Valor | Onde |
|---|---|---|
| `IS_PLUGIN_ID` | `external-demo-pod`, a audiência do token | Dockerfile |
| `IS_PLUGIN_BASE_PATH` | `/api/plugins/external-demo-pod`, o prefixo | Dockerfile |
| `IS_IDENTITY_REQUIRED` | `1`: sem a chave o app **não sobe** | Dockerfile |
| `IS_APP_IDENTITY_KEY` | a chave que o IS mostrou na instalação | Secret do cluster, nunca na imagem |

Sem `IS_IDENTITY_REQUIRED` e sem a chave (a máquina do desenvolvedor), o app sobe sem conferir nada,
avisa no log e o `/health` diz `"identity": "off"`. Com `IS_IDENTITY_REQUIRED=1` e sem a chave, ele
para na subida: o pod fica em CrashLoop com a mensagem, em vez de ir ao ar aberto.

`/health` fica livre para as sondas do cluster. Todo o resto exige token válido: assinatura com a
chave do app, `iss` = `infinitestack`, `aud` = `IS_PLUGIN_ID`, `exp` com 5 s de tolerância.

## Instalar no IS e implantar

```sh
./scripts/build-ispz.sh external-demo-pod
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/external-demo-pod-0.1.0.ispz -url https://app.example.local"
```

A saída mostra `Identity key:` **uma vez**. Ela vai direto para onde o app roda, por exemplo:

```sh
kubectl -n <namespace> create secret generic external-demo-pod-identity --from-literal=IS_APP_IDENTITY_KEY=<chave>
```

```yaml
env:
  - name: IS_APP_IDENTITY_KEY
    valueFrom:
      secretKeyRef: { name: external-demo-pod-identity, key: IS_APP_IDENTITY_KEY }
```

Para trocar a chave: `iscli -c "appsecrets -app external-demo-pod -rotate -confirm"`, e atualizar o
Secret. Entre as duas coisas o app responde 401.

## Testar localmente

**1. Sem chave**, o dia a dia: nada é conferido.

```sh
pip install -r service/requirements.txt
uvicorn main:app --app-dir service --reload --port 8000
# http://localhost:8000/
```

**2. Com uma chave de teste**, para ver a conferência funcionando:

```sh
export IS_APP_IDENTITY_KEY=$(python tools/token_dev.py --new-key)
export IS_PLUGIN_ID=external-demo-pod
uvicorn main:app --app-dir service --port 8000

curl -i localhost:8000/api/me                                     # 401
TOKEN=$(python tools/token_dev.py --user maria --role USER)
curl -i -H "X-IS-Identity: $TOKEN" localhost:8000/api/me           # 200, username maria
```

No navegador, uma extensão de cabeçalhos (ModHeader, por exemplo) manda o `X-IS-Identity`. O token do
IS vive 60 s; para a extensão, gere um de 8 h com `--ttl 28800`. Isso só vale com a chave de teste:
quem confere a validade é o próprio app.

**3. Ponta a ponta**, com um IS local: instale o `.ispz` com `-url http://host.docker.internal:8000`,
exporte a chave que a instalação mostrou e abra o app pelo IS.

**Testes:**

```sh
pip install -r service/requirements.txt -r requirements-dev.txt
pytest tests
```

Cobrem token válido, sem token, malformado, expirado, de outro app, assinado com outra chave,
`alg: none`, só os `X-IS-User-Id`/`X-IS-Role` sem assinatura, a tolerância de 5 s, o WebSocket
(fecha com 1008), o `/health` livre e a recusa de subir sem a chave.

## Prefixo

O IS repassa o caminho **com** o prefixo, então o app usa o `root_path` do `FastAPI` (o
`--root-path` do uvicorn espera um proxy que o retire, e tudo daria 404). O FastAPI avisa que o
parâmetro está deprecado; ele continua roteando por ele. As páginas usam URLs relativas
([HOW_TO_PORT_FASTAPI.md](../HOW_TO_PORT_FASTAPI.md)).
