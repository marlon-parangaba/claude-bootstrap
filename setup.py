#!/usr/bin/env python3
"""
Claude Code Bootstrap
Detecta contexto do projeto, baixa skills relevantes e gera CLAUDE.md dinamicamente.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

# ── Dependências opcionais com fallback gracioso ──────────────────────────────
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
    HAS_JINJA2 = True
except ImportError:
    HAS_JINJA2 = False

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.prompt import Prompt, Confirm
    from rich.table import Table
    from rich import print as rprint
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    class Console:
        def print(self, *args, **kwargs): print(*args)
    console = Console()

# ── Configuração central ──────────────────────────────────────────────────────
# Repo oficial da Anthropic — fonte das skills
GITHUB_USER   = "anthropics"
GITHUB_REPO   = "skills"
GITHUB_BRANCH = "main"
SKILLS_DIR    = "skills"   # pasta dentro do repo

GITHUB_RAW = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/{GITHUB_BRANCH}"
GITHUB_API = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/contents/{SKILLS_DIR}"

# ── Skills disponíveis no repo oficial (anthropics/skills) ───────────────────
# https://github.com/anthropics/skills/tree/main/skills
ALL_SKILLS = [
    "docx",               # criação e edição de Word (.docx)
    "file-reading",       # leitura de uploads de qualquer formato
    "frontend-design",    # interfaces web production-grade
    "pdf",                # criação, merge, split, forms PDF
    "pdf-reading",        # extração e leitura de PDFs
    "pptx",               # apresentações PowerPoint
    "product-self-knowledge",  # conhecimento sobre produtos Anthropic/Claude
    "xlsx",               # planilhas Excel
]

# ── Mapeamento de tipos de projeto → skills sugeridas ────────────────────────
PROJECT_SKILL_MAP = {
    "web": [
        "frontend-design",
        "file-reading",
        "product-self-knowledge",
    ],
    "api": [
        "file-reading",
        "pdf-reading",
        "pdf",
        "product-self-knowledge",
    ],
    "data-science": [
        "xlsx",
        "pdf-reading",
        "pdf",
        "file-reading",
    ],
    "cli": [
        "file-reading",
        "product-self-knowledge",
    ],
}

# ── Heurísticas de detecção automática de tipo ───────────────────────────────
DETECTION_RULES = [
    # (tipo, arquivos que indicam esse tipo)
    ("web",          ["package.json", "next.config.js", "vite.config.ts", "nuxt.config.ts",
                      "angular.json", "svelte.config.js", "astro.config.mjs"]),
    ("api",          ["requirements.txt", "pyproject.toml", "Pipfile", "manage.py",
                      "main.py", "app.py", "server.js", "index.js", "Dockerfile"]),
    ("data-science", ["*.ipynb", "notebook.py", "analysis.py", "train.py",
                      "data/", "notebooks/", "mlflow.yml"]),
    ("cli",          ["cli.py", "main.py", "Makefile", "__main__.py",
                      "bin/", "scripts/"]),
]

STACK_INDICATORS = {
    "web": {
        "package.json": lambda c: _parse_package_json(c),
        "next.config.js": lambda _: {"framework": "Next.js", "language": "TypeScript/JavaScript"},
        "vite.config.ts": lambda _: {"framework": "Vite", "language": "TypeScript"},
        "nuxt.config.ts": lambda _: {"framework": "Nuxt 3", "language": "TypeScript"},
    },
    "api": {
        "requirements.txt": lambda c: _parse_requirements(c),
        "pyproject.toml":   lambda c: _parse_pyproject(c),
        "package.json":     lambda c: _parse_package_json(c),
    },
    "data-science": {
        "requirements.txt": lambda c: _parse_requirements(c),
        "pyproject.toml":   lambda c: _parse_pyproject(c),
    },
    "cli": {
        "requirements.txt": lambda c: _parse_requirements(c),
        "package.json":     lambda c: _parse_package_json(c),
    },
}

# ── Parsers de stack ──────────────────────────────────────────────────────────

def _parse_package_json(content: str) -> dict:
    try:
        data = json.loads(content)
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        framework = "Node.js"
        if "next" in deps:      framework = "Next.js"
        elif "nuxt" in deps:    framework = "Nuxt"
        elif "react" in deps:   framework = "React"
        elif "vue" in deps:     framework = "Vue"
        elif "svelte" in deps:  framework = "Svelte"
        elif "astro" in deps:   framework = "Astro"
        lang = "TypeScript" if "typescript" in deps else "JavaScript"
        return {"framework": framework, "language": lang, "package_manager": _detect_pkg_manager()}
    except Exception:
        return {}

def _parse_requirements(content: str) -> dict:
    libs = [line.split("==")[0].split(">=")[0].strip().lower()
            for line in content.splitlines() if line and not line.startswith("#")]
    framework = "Python"
    if "fastapi" in libs:   framework = "FastAPI"
    elif "flask" in libs:   framework = "Flask"
    elif "django" in libs:  framework = "Django"
    elif "pandas" in libs or "numpy" in libs: framework = "Data Science (pandas/numpy)"
    return {"framework": framework, "language": "Python", "deps": libs[:8]}

def _parse_pyproject(content: str) -> dict:
    for line in content.splitlines():
        if "fastapi" in line.lower(): return {"framework": "FastAPI",  "language": "Python"}
        if "flask"   in line.lower(): return {"framework": "Flask",    "language": "Python"}
        if "django"  in line.lower(): return {"framework": "Django",   "language": "Python"}
    return {"framework": "Python", "language": "Python"}

def _detect_pkg_manager() -> str:
    if Path("pnpm-lock.yaml").exists():  return "pnpm"
    if Path("yarn.lock").exists():       return "yarn"
    if Path("bun.lockb").exists():       return "bun"
    return "npm"

# ── Detecção de tipo de projeto ───────────────────────────────────────────────

def detect_project_type(project_dir: Path) -> Optional[str]:
    """Analisa arquivos existentes e retorna o tipo de projeto, ou None."""
    files = set(p.name for p in project_dir.iterdir() if p.is_file())
    dirs  = set(p.name for p in project_dir.iterdir() if p.is_dir())
    all_  = files | dirs

    # Verificar notebooks explicitamente
    if list(project_dir.glob("**/*.ipynb")):
        return "data-science"

    for proj_type, indicators in DETECTION_RULES:
        for indicator in indicators:
            if indicator.endswith("/"):
                if indicator.rstrip("/") in dirs:
                    return proj_type
            elif "*" in indicator:
                pattern = indicator.replace("*", "")
                if any(pattern in f for f in files):
                    return proj_type
            elif indicator in all_:
                return proj_type
    return None

def detect_stack_info(project_type: str, project_dir: Path) -> dict:
    """Extrai informações de stack dos arquivos de configuração."""
    info = {}
    rules = STACK_INDICATORS.get(project_type, {})
    for filename, parser in rules.items():
        fp = project_dir / filename
        if fp.exists():
            try:
                result = parser(fp.read_text(encoding="utf-8"))
                info.update(result)
                break
            except Exception:
                continue
    return info

# ── Download de skills do GitHub ─────────────────────────────────────────────

def list_remote_skills() -> list[str]:
    """
    Retorna lista de skills disponíveis no repo oficial anthropics/skills.
    Tenta a API do GitHub; se falhar (rate limit, sem token, rede),
    usa a lista estática ALL_SKILLS como fallback garantido.
    """
    if not HAS_REQUESTS:
        return ALL_SKILLS
    try:
        resp = requests.get(
            GITHUB_API, timeout=8,
            headers={"Accept": "application/vnd.github.v3+json"},
        )
        if resp.status_code == 200:
            dirs = [item["name"] for item in resp.json() if item["type"] == "dir"]
            return dirs if dirs else ALL_SKILLS
        # 403 rate-limit, 404 ou qualquer erro — usa lista estática
        return ALL_SKILLS
    except Exception:
        return ALL_SKILLS

def download_skill(skill_name: str, target_dir: Path) -> bool:
    """
    Baixa SKILL.md do repo oficial anthropics/skills para a pasta local.
    URL: https://raw.githubusercontent.com/anthropics/skills/main/skills/<skill>/SKILL.md
    """
    if not HAS_REQUESTS:
        return False
    url = f"{GITHUB_RAW}/{SKILLS_DIR}/{skill_name}/SKILL.md"
    skill_dir = target_dir / skill_name
    skill_dir.mkdir(parents=True, exist_ok=True)
    try:
        resp = requests.get(url, timeout=20)
        if resp.status_code == 200:
            (skill_dir / "SKILL.md").write_bytes(resp.content)
            return True
        return False
    except Exception:
        return False

def sync_skills(skills_to_get: list[str], project_dir: Path) -> dict[str, bool]:
    """Baixa todas as skills relevantes e retorna status de cada uma."""
    target = project_dir / ".claude" / "skills"
    target.mkdir(parents=True, exist_ok=True)
    results = {}
    for skill in skills_to_get:
        results[skill] = download_skill(skill, target)
    return results

# ── Geração do CLAUDE.md ─────────────────────────────────────────────────────

def build_claude_md(context: dict) -> str:
    """Gera o conteúdo do CLAUDE.md a partir do contexto detectado."""
    if HAS_JINJA2:
        template_dir = Path(__file__).parent / "templates"
        env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape([]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        template = env.get_template("CLAUDE.md.j2")
        return template.render(**context)
    else:
        # Fallback sem Jinja2
        return _build_claude_md_simple(context)

def _build_claude_md_simple(ctx: dict) -> str:
    """Fallback simples sem Jinja2."""
    lines = [
        f"# {ctx.get('project_name', 'Projeto')}",
        "",
        f"> Gerado pelo claude-bootstrap em {ctx.get('generated_at', 'hoje')}",
        "",
        "## Visão geral",
        f"- **Tipo**: {ctx.get('project_type', 'N/A')}",
        f"- **Framework**: {ctx.get('stack', {}).get('framework', 'N/A')}",
        f"- **Linguagem**: {ctx.get('stack', {}).get('language', 'N/A')}",
        "",
        "## Skills ativas",
    ]
    for skill in ctx.get("active_skills", []):
        lines.append(f"- `{skill}`")
    return "\n".join(lines)

# ── Fluxo interativo ──────────────────────────────────────────────────────────

TYPE_LABELS = {
    "web":          "Web (React / Next / Vue / Astro)",
    "api":          "API / Backend (Python ou Node)",
    "data-science": "Data Science / ML",
    "cli":          "CLI / Scripts",
}

def ask_project_type() -> str:
    if HAS_RICH:
        console.print("\n[bold]Qual é o tipo do projeto?[/bold]")
        for i, (key, label) in enumerate(TYPE_LABELS.items(), 1):
            console.print(f"  [cyan]{i}[/cyan]. {label}")
        choice = Prompt.ask("\nEscolha", choices=["1", "2", "3", "4"], default="1")
        return list(TYPE_LABELS.keys())[int(choice) - 1]
    else:
        print("\nTipo de projeto:")
        for i, (key, label) in enumerate(TYPE_LABELS.items(), 1):
            print(f"  {i}. {label}")
        choice = input("Escolha [1-4]: ").strip() or "1"
        return list(TYPE_LABELS.keys())[int(choice) - 1]

def ask_project_name(project_dir: Path) -> str:
    default = project_dir.name
    if HAS_RICH:
        return Prompt.ask("Nome do projeto", default=default)
    return input(f"Nome do projeto [{default}]: ").strip() or default

def ask_extra_skills(available: list[str], already_selected: list[str]) -> list[str]:
    """Permite adicionar skills extras além das sugeridas."""
    extras = [s for s in available if s not in already_selected]
    if not extras:
        return []
    if HAS_RICH:
        console.print("\n[dim]Skills adicionais disponíveis:[/dim]")
        for i, s in enumerate(extras, 1):
            console.print(f"  [dim]{i}[/dim]. {s}")
        raw = Prompt.ask("Adicionar extras? (números separados por vírgula, ou Enter para pular)", default="")
    else:
        print("\nSkills adicionais disponíveis:")
        for i, s in enumerate(extras, 1):
            print(f"  {i}. {s}")
        raw = input("Adicionar extras? (números, Enter para pular): ").strip()

    selected = []
    if raw.strip():
        for token in raw.split(","):
            try:
                idx = int(token.strip()) - 1
                if 0 <= idx < len(extras):
                    selected.append(extras[idx])
            except ValueError:
                pass
    return selected

# ── Ponto de entrada ──────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Claude Code Bootstrap — gera CLAUDE.md e baixa skills",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  bash setup.sh                          # detecção automática + interativo
  bash setup.sh --type web               # força tipo web
  bash setup.sh --type api --no-download # gera CLAUDE.md sem baixar skills
  bash setup.sh --list-skills            # lista skills disponíveis no GitHub
        """
    )
    parser.add_argument("--type", choices=["web", "api", "data-science", "cli"],
                        help="Tipo de projeto (pula detecção automática)")
    parser.add_argument("--no-download", action="store_true",
                        help="Gera CLAUDE.md sem baixar skills do GitHub")
    parser.add_argument("--list-skills", action="store_true",
                        help="Lista skills disponíveis no GitHub e sai")
    parser.add_argument("--name", help="Nome do projeto (padrão: nome da pasta)")
    parser.add_argument("--dir", default=".", help="Diretório do projeto (padrão: .)")
    args = parser.parse_args()

    project_dir = Path(args.dir).resolve()

    # ── Listar skills e sair ──────────────────────────────────────────────────
    if args.list_skills:
        if HAS_RICH:
            console.print("\n[bold cyan]Buscando skills disponíveis...[/bold cyan]")
        remote = list_remote_skills()
        if remote:
            if HAS_RICH:
                t = Table(title="Skills disponíveis no GitHub")
                t.add_column("Skill", style="cyan")
                for s in remote: t.add_row(s)
                console.print(t)
            else:
                print("Skills disponíveis:")
                for s in remote: print(f"  - {s}")
        else:
            console.print("[yellow]Nenhuma skill encontrada (verifique GITHUB_USER/GITHUB_REPO em setup.py)[/yellow]")
        sys.exit(0)

    # ── Step 1: Detectar tipo ─────────────────────────────────────────────────
    if HAS_RICH:
        console.print(Panel.fit("[bold cyan]Claude Code Bootstrap[/bold cyan]",
                                subtitle=f"[dim]{project_dir}[/dim]"))

    project_type = args.type
    if not project_type:
        if HAS_RICH:
            with console.status("[cyan]Analisando arquivos do projeto...[/cyan]"):
                project_type = detect_project_type(project_dir)
        else:
            print("→ Analisando arquivos do projeto...")
            project_type = detect_project_type(project_dir)

    if project_type:
        label = TYPE_LABELS.get(project_type, project_type)
        if HAS_RICH:
            console.print(f"[green]✓ Tipo detectado:[/green] {label}")
        else:
            print(f"✓ Tipo detectado: {label}")
    else:
        if HAS_RICH:
            console.print("[yellow]⚠ Tipo não detectado automaticamente[/yellow]")
        else:
            print("⚠ Tipo não detectado. Escolha manualmente:")
        project_type = ask_project_type()

    # ── Step 2: Info de stack ─────────────────────────────────────────────────
    stack_info = detect_stack_info(project_type, project_dir)

    # ── Step 3: Nome do projeto ───────────────────────────────────────────────
    project_name = args.name or ask_project_name(project_dir)

    # ── Step 4: Skills sugeridas + extras ────────────────────────────────────
    suggested_skills = PROJECT_SKILL_MAP.get(project_type, [])

    remote_skills = []
    if not args.no_download:
        if HAS_RICH:
            with console.status("[cyan]Buscando skills disponíveis no GitHub...[/cyan]"):
                remote_skills = list_remote_skills()
        else:
            print("→ Buscando skills disponíveis no GitHub...")
            remote_skills = list_remote_skills()

    extra_skills = ask_extra_skills(remote_skills, suggested_skills)
    all_skills = list(dict.fromkeys(suggested_skills + extra_skills))  # dedup, preserva ordem

    if HAS_RICH:
        console.print(f"\n[bold]Skills selecionadas:[/bold] {', '.join(all_skills)}")
    else:
        print(f"\nSkills selecionadas: {', '.join(all_skills)}")

    # ── Step 5: Baixar skills ─────────────────────────────────────────────────
    skill_results = {}
    if not args.no_download and all_skills:
        if HAS_RICH:
            with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                          console=console) as prog:
                task = prog.add_task("[cyan]Baixando skills...", total=len(all_skills))
                for skill in all_skills:
                    prog.update(task, description=f"[cyan]Baixando {skill}...")
                    skill_results[skill] = download_skill(
                        skill, project_dir / ".claude" / "skills"
                    )
                    prog.advance(task)
        else:
            print("→ Baixando skills...")
            for skill in all_skills:
                print(f"  {skill}... ", end="", flush=True)
                ok = download_skill(skill, project_dir / ".claude" / "skills")
                skill_results[skill] = ok
                print("✓" if ok else "✗")

    # ── Step 6: Gerar CLAUDE.md ───────────────────────────────────────────────
    from datetime import date

    context = {
        "project_name":   project_name,
        "project_type":   project_type,
        "project_type_label": TYPE_LABELS.get(project_type, project_type),
        "stack":          stack_info,
        "active_skills":  all_skills,
        "skill_results":  skill_results,
        "generated_at":   date.today().isoformat(),
        "github_user":    GITHUB_USER,
        "github_repo":    GITHUB_REPO,
    }

    claude_md = build_claude_md(context)
    output_path = project_dir / "CLAUDE.md"

    # Backup se já existir
    if output_path.exists():
        backup = output_path.with_suffix(".md.bak")
        output_path.rename(backup)
        if HAS_RICH:
            console.print(f"[dim]CLAUDE.md existente salvo como {backup.name}[/dim]")

    output_path.write_text(claude_md, encoding="utf-8")

    # ── Resumo final ──────────────────────────────────────────────────────────
    if HAS_RICH:
        ok_count  = sum(1 for v in skill_results.values() if v)
        err_count = sum(1 for v in skill_results.values() if not v)
        console.print(f"\n[bold green]✓ CLAUDE.md gerado em {output_path}[/bold green]")
        if skill_results:
            console.print(f"  Skills baixadas: [green]{ok_count}[/green]"
                          + (f"  falhas: [red]{err_count}[/red]" if err_count else ""))
        console.print("\n[dim]Próximos passos:[/dim]")
        console.print("  1. Revise o CLAUDE.md e ajuste convenções ao seu projeto")
        console.print("  2. Commite o CLAUDE.md junto com seu código")
        console.print(f"  3. Skills baixadas em [cyan]{project_dir / '.claude' / 'skills'}[/cyan]")
        console.print("  4. Para atualizar skills: [dim]bash setup.sh[/dim] novamente\n")
    else:
        print(f"\n✓ CLAUDE.md gerado em {output_path}")
        print("  Edite o arquivo e ajuste ao seu projeto.")

if __name__ == "__main__":
    main()
