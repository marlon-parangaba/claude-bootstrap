# claude-bootstrap

> Setup inicial para qualquer projeto com Claude Code — detecta contexto, baixa skills e gera `CLAUDE.md` dinamicamente.

## Como usar

### Em um projeto novo ou existente

```bash
# 1. Clone ou baixe o bootstrap
git clone https://github.com/SEU_USUARIO/claude-bootstrap.git /tmp/claude-bootstrap

# 2. Entre no seu projeto
cd meu-projeto

# 3. Rode o setup
bash /tmp/claude-bootstrap/setup.sh
```

O script vai:
1. Detectar automaticamente o tipo do projeto (Web, API, Data Science ou CLI)
2. Identificar o framework e stack em uso
3. Baixar as skills relevantes do GitHub para `.claude/skills/`
4. Gerar um `CLAUDE.md` personalizado na raiz do projeto

---

### Opções disponíveis

```bash
# Forçar tipo de projeto sem detecção automática
bash setup.sh --type web
bash setup.sh --type api
bash setup.sh --type data-science
bash setup.sh --type cli

# Gerar CLAUDE.md sem baixar skills (útil se já tem as skills)
bash setup.sh --no-download

# Listar skills disponíveis no repo oficial Anthropic
bash setup.sh --list-skills

# Especificar nome do projeto e diretório
bash setup.sh --name "Meu Projeto" --dir /caminho/do/projeto
```

---

## Fonte das skills

As skills são baixadas diretamente do repositório oficial da Anthropic:

```
https://github.com/anthropics/skills/tree/main/skills
```

Nenhuma configuração necessária — o `setup.py` já aponta para esse repo.

Skills disponíveis:

| Skill | Descrição |
|-------|-----------|
| `docx` | Criação e edição de Word (.docx) |
| `file-reading` | Leitura de uploads de qualquer formato |
| `frontend-design` | Interfaces web production-grade |
| `pdf` | Criação, merge, split, formulários PDF |
| `pdf-reading` | Extração e leitura de conteúdo PDF |
| `pptx` | Apresentações PowerPoint |
| `product-self-knowledge` | Conhecimento sobre produtos Anthropic/Claude |
| `xlsx` | Planilhas Excel |

---

## Estrutura do repositório

```
claude-bootstrap/
├── setup.sh              ← ponto de entrada (bash → chama python)
├── setup.py              ← lógica principal
├── templates/
│   └── CLAUDE.md.j2      ← template Jinja2 do CLAUDE.md
├── skills/               ← skills locais (opcional, para uso offline)
└── README.md
```

---

## Como funciona a detecção de contexto

O script usa três camadas em ordem de prioridade:

| Camada | Como funciona |
|--------|---------------|
| **1. Flag CLI** | `--type web` define o tipo diretamente |
| **2. Análise de arquivos** | Detecta `package.json`, `requirements.txt`, `*.ipynb`, etc. |
| **3. Interativo** | Se nada for detectado, pergunta ao usuário |

---

## Skills sugeridas por tipo de projeto

| Tipo | Skills |
|------|--------|
| Web | `frontend-design`, `file-reading`, `product-self-knowledge` |
| API/Backend | `file-reading`, `pdf-reading`, `product-self-knowledge` |
| Data Science | `xlsx`, `pdf-reading`, `file-reading` |
| CLI | `file-reading`, `product-self-knowledge` |

Você pode adicionar skills extras de forma interativa durante o setup.

---

## Repositório de skills

Para que o download funcione, você precisa de um repositório GitHub com as skills no formato:

```
claude-skills/
└── skills/
    ├── frontend-design/
    │   └── SKILL.md
    ├── pdf-reading/
    │   └── SKILL.md
    └── xlsx/
        └── SKILL.md
```

---

## Dependências Python

Instaladas automaticamente pelo `setup.sh`:

- `requests` — download das skills do GitHub
- `jinja2` — renderização do template CLAUDE.md
- `rich` — interface de terminal com cores e progresso

---

## Atualizando skills

Para baixar versões mais recentes das skills:

```bash
bash /tmp/claude-bootstrap/setup.sh
```

Ou só regenerar o CLAUDE.md sem baixar:

```bash
bash /tmp/claude-bootstrap/setup.sh --no-download
```

---

## Licença

MIT
