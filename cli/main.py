"""SalesAI code-generation & admin CLI.

Usage:
    python -m cli.main g module <Name...>       # full module (6 layers + wiring)
    python -m cli.main g model|dto|repository|service|controller|router <Name...>
    python -m cli.main g remove <Name...>       # remove a module
    python -m cli.main g token <email>          # issue a JWT for testing
    python -m cli.main g user <email> <pwd>     # create/seed an account
"""

import asyncio
from typing import Optional

import typer

from cli.generate import generate_layer, generate_module, remove_module

app = typer.Typer(help="SalesAI backend scaffolding CLI", no_args_is_help=True)
g = typer.Typer(help="Generate application components", no_args_is_help=True)
app.add_typer(g, name="g")
app.add_typer(g, name="generate")


def _run(results):
    for line in results:
        typer.echo(f"  {line}")


@g.command("module")
def module_cmd(
    names: list[str] = typer.Argument(..., help="Module names (PascalCase)"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing files"),
    skip: bool = typer.Option(False, "--skip", "-s", help="Skip existing files"),
):
    """Generate one or more full modules."""
    for name in names:
        typer.echo(f"→ Generating module: {name}")
        _run(generate_module(name, force=force, skip=skip))
    typer.echo("✔ Done. Run `alembic revision --autogenerate -m \"add <module>\"` then `alembic upgrade head`.")


def _layer_command(layer: str):
    def cmd(
        names: list[str] = typer.Argument(..., help="Module names (PascalCase)"),
        force: bool = typer.Option(False, "--force", "-f"),
        skip: bool = typer.Option(False, "--skip", "-s"),
    ):
        for name in names:
            typer.echo(generate_layer(layer, name, force=force, skip=skip))
    cmd.__name__ = f"{layer}_cmd"
    return cmd


for _layer in ("model", "dto", "repository", "service", "controller", "router"):
    g.command(_layer)(_layer_command(_layer))


@g.command("remove")
def remove_cmd(names: list[str] = typer.Argument(..., help="Module names to remove")):
    """Remove a module's files and unwire it."""
    for name in names:
        typer.echo(f"→ Removing module: {name}")
        _run(remove_module(name))


@g.command("token")
def token_cmd(
    email: str = typer.Argument(..., help="Account email"),
    role: str = typer.Option("user", "--role", help="admin | user"),
    account_id: Optional[str] = typer.Option(None, "--account-id", help="Existing account id"),
):
    """Issue a signed JWT for local testing.

    If `--account-id` is omitted, the account is looked up (or a random uuid is
    used) — but note the auth middleware matches the id against the DB, so use
    an id that exists (see `g user`).
    """
    import uuid

    from app.lib.security import sign_token

    aid = account_id or str(uuid.uuid4())
    token = sign_token(account_id=aid, email=email, role=role)
    typer.echo("\n✔ JWT generated")
    typer.echo("━" * 60)
    typer.echo(token)
    typer.echo("━" * 60)
    typer.echo(f"account_id={aid} email={email} role={role}")
    if not account_id:
        typer.echo("⚠ No --account-id given: this id may not exist in the DB. "
                   "Create one with `g user` first for authenticated requests to succeed.")


@g.command("user")
def user_cmd(
    email: str = typer.Argument(..., help="Account email"),
    password: str = typer.Argument(..., help="Account password"),
    role: str = typer.Option("user", "--role", help="admin | user"),
    name: Optional[str] = typer.Option(None, "--name"),
):
    """Create (seed) an account and print a ready-to-use JWT."""

    async def _create():
        from sqlalchemy import select

        from app.db.session import session_scope
        from app.lib.security import hash_password, sign_token
        from app.models.account import Account

        async with session_scope() as s:
            existing = (
                await s.execute(select(Account).where(Account.email == email))
            ).scalar_one_or_none()
            if existing is not None:
                typer.echo(f"⚠ Account {email} already exists (id={existing.id}, role={existing.role})")
                token = sign_token(account_id=existing.id, email=existing.email, role=existing.role)
            else:
                acc = Account(email=email, password=hash_password(password), name=name, role=role)
                s.add(acc)
                await s.flush()
                acc.account_id = acc.id
                acc.created_by = acc.id
                acc.updated_by = acc.id
                await s.flush()
                typer.echo(f"✔ Created account {email} (id={acc.id}, role={role})")
                token = sign_token(account_id=acc.id, email=acc.email, role=acc.role)
        typer.echo("\nJWT:")
        typer.echo(token)

    asyncio.run(_create())


if __name__ == "__main__":
    app()
