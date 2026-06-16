# Supabase Z-API WhatsApp Sender

Projeto em Python para ler contatos cadastrados no Supabase e enviar mensagens personalizadas pelo WhatsApp usando a Z-API.

## O que o script faz

O script busca contatos na tabela `contacts` e monta a mensagem:

```text
Olá, <nome_contato> tudo bem com você?
```

O valor de `<nome_contato>` e substituido pelo campo `name` vindo do banco.

## Estrutura da tabela no Supabase

Tabela: `contacts`

| Campo | Tipo sugerido | Descricao |
| --- | --- | --- |
| `id` | `bigint` | Identificador unico |
| `name` | `text` | Nome do contato |
| `phone` | `text` | Numero de WhatsApp |

## SQL para criar a tabela

```sql
create table if not exists contacts (
  id bigserial primary key,
  name text not null,
  phone text not null
);
```

Exemplo de dados:

```sql
insert into contacts (name, phone)
values
  ('Pedro', '5511999999999'),
  ('Maria', '5511888888888'),
  ('Thais', '5511777777777');
```

## Configuracao do ambiente

Crie um arquivo `.env` na raiz do projeto usando o `.env.example` como referencia:

```env
SUPABASE_URL=https://seu-projeto.supabase.co
SUPABASE_KEY=sua_chave_publicavel_ou_anon
DATABASE_URL=postgresql://postgres:sua_senha@db.seu-projeto.supabase.co:5432/postgres
ZAPI_INSTANCE_ID=seu_instance_id_da_zapi
ZAPI_TOKEN=seu_token_da_zapi
ZAPI_CLIENT_TOKEN=seu_client_token_da_zapi
```

Quando `DATABASE_URL` estiver preenchida, o script le a tabela diretamente pelo Postgres do Supabase. Se `DATABASE_URL` estiver vazia, ele usa `SUPABASE_URL` e `SUPABASE_KEY` pela API do Supabase.

O campo `ZAPI_CLIENT_TOKEN` deve receber somente o Client-Token da Z-API, nao a URL da API.

## Instalacao

Crie e ative um ambiente virtual, se desejar:

```bash
python -m venv .venv
```

No Windows:

```bash
.venv\Scripts\activate
```

No Linux/macOS:

```bash
source .venv/bin/activate
```

Instale as dependencias:

```bash
pip install -r requirements.txt
```

## Consultar dados do banco sem enviar WhatsApp

Use este comando para validar se o projeto consegue resgatar dados da tabela `contacts`:

```bash
python main.py --list-contacts
```

Esse modo consulta o banco e imprime os contatos com o telefone mascarado.

## Enviar mensagens

Depois de validar a leitura do banco, execute:

```bash
python main.py
```

## Fluxo do projeto

1. Carrega as variaveis de ambiente do arquivo `.env`.
2. Conecta no Supabase via `DATABASE_URL` ou pela API.
3. Le contatos da tabela `contacts`.
4. Valida contatos com `name` e `phone`.
5. Remove telefones duplicados.
6. Limita o envio a no maximo 3 contatos.
7. Monta a mensagem personalizada.
8. Envia a mensagem via Z-API.
9. Exibe logs simples no terminal.

## Seguranca

Nunca suba o arquivo `.env` para o GitHub. Ele contem tokens, URLs e chaves privadas. O arquivo `.gitignore` deste projeto ja ignora o `.env`.
