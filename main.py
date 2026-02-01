"""
AgentMail Campaigns CLI.

A command-line interface for managing email campaigns.
"""

from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel

from config import config
from src.contacts import Contact, ContactManager
from src.templates import EmailTemplate, TemplateEngine
from src.campaigns import Campaign, CampaignManager, CampaignStatus
from src.tracking import Tracker

# Initialize CLI app
app = typer.Typer(
    name="agentmail-campaigns",
    help="Email campaign management CLI powered by AgentMail",
    no_args_is_help=True,
)
console = Console()

# Sub-apps
contacts_app = typer.Typer(help="Manage contacts")
templates_app = typer.Typer(help="Manage email templates")
campaigns_app = typer.Typer(help="Manage campaigns")

app.add_typer(contacts_app, name="contacts")
app.add_typer(templates_app, name="templates")
app.add_typer(campaigns_app, name="campaigns")


# ============================================================================
# Contacts Commands
# ============================================================================


@contacts_app.command("add")
def contacts_add(
    email: str = typer.Argument(..., help="Email address"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Contact name"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Comma-separated tags"),
):
    """Add a new contact."""
    manager = ContactManager()
    tag_list = [t.strip() for t in tags.split(",")] if tags else []

    try:
        contact = manager.add(email=email, name=name, tags=tag_list)
        console.print(f"[green]Added contact:[/green] {contact.email}")
        if contact.name:
            console.print(f"  Name: {contact.name}")
        if contact.tags:
            console.print(f"  Tags: {', '.join(contact.tags)}")
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@contacts_app.command("list")
def contacts_list(
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Filter by tags"),
    include_unsubscribed: bool = typer.Option(False, "--all", "-a", help="Include unsubscribed"),
):
    """List all contacts."""
    manager = ContactManager()
    tag_list = [t.strip() for t in tags.split(",")] if tags else None
    contacts = manager.list(tags=tag_list, include_unsubscribed=include_unsubscribed)

    if not contacts:
        console.print("[yellow]No contacts found[/yellow]")
        return

    table = Table(title=f"Contacts ({len(contacts)})")
    table.add_column("Email", style="cyan")
    table.add_column("Name")
    table.add_column("Tags", style="green")
    table.add_column("Status")

    for c in contacts:
        status = "[red]Unsubscribed[/red]" if c.unsubscribed else "[green]Active[/green]"
        table.add_row(c.email, c.name or "-", ", ".join(c.tags) or "-", status)

    console.print(table)


@contacts_app.command("import")
def contacts_import(
    csv_file: Path = typer.Argument(..., help="CSV file to import"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Tags for imported contacts"),
    email_col: str = typer.Option("email", "--email-col", help="Email column name"),
    name_col: Optional[str] = typer.Option("name", "--name-col", help="Name column name"),
):
    """Import contacts from CSV."""
    if not csv_file.exists():
        console.print(f"[red]File not found:[/red] {csv_file}")
        raise typer.Exit(1)

    manager = ContactManager()
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    imported, skipped = manager.import_csv(
        csv_path=csv_file,
        email_column=email_col,
        name_column=name_col,
        tags=tag_list,
    )

    console.print(f"[green]Imported:[/green] {imported} contacts")
    if skipped:
        console.print(f"[yellow]Skipped:[/yellow] {skipped} (duplicates or invalid)")


@contacts_app.command("remove")
def contacts_remove(email: str = typer.Argument(..., help="Email to remove")):
    """Remove a contact."""
    manager = ContactManager()
    if manager.remove(email):
        console.print(f"[green]Removed:[/green] {email}")
    else:
        console.print(f"[yellow]Not found:[/yellow] {email}")


@contacts_app.command("unsubscribe")
def contacts_unsubscribe(email: str = typer.Argument(..., help="Email to unsubscribe")):
    """Mark a contact as unsubscribed."""
    manager = ContactManager()
    if manager.unsubscribe(email):
        console.print(f"[green]Unsubscribed:[/green] {email}")
    else:
        console.print(f"[yellow]Not found:[/yellow] {email}")


# ============================================================================
# Templates Commands
# ============================================================================


@templates_app.command("create")
def templates_create(
    name: str = typer.Argument(..., help="Template name"),
    subject: str = typer.Option(..., "--subject", "-s", help="Email subject"),
    body: Optional[str] = typer.Option(None, "--body", "-b", help="Plain text body"),
    body_file: Optional[Path] = typer.Option(None, "--file", "-f", help="Read body from file"),
):
    """Create a new email template."""
    if not body and not body_file:
        console.print("[red]Error:[/red] Provide --body or --file")
        raise typer.Exit(1)

    if body_file:
        if not body_file.exists():
            console.print(f"[red]File not found:[/red] {body_file}")
            raise typer.Exit(1)
        body = body_file.read_text()

    engine = TemplateEngine()
    try:
        template = engine.create(name=name, subject=subject, body_text=body)
        console.print(f"[green]Created template:[/green] {template.name}")
        vars = template.get_variables()
        if vars:
            console.print(f"  Variables: {', '.join(vars)}")
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@templates_app.command("list")
def templates_list():
    """List all templates."""
    engine = TemplateEngine()
    templates = engine.list()

    if not templates:
        console.print("[yellow]No templates found[/yellow]")
        return

    table = Table(title=f"Templates ({len(templates)})")
    table.add_column("Name", style="cyan")
    table.add_column("Subject")
    table.add_column("Variables", style="green")
    table.add_column("Updated")

    for t in templates:
        vars = ", ".join(t.get_variables()) or "-"
        updated = t.updated_at.strftime("%Y-%m-%d %H:%M")
        table.add_row(t.name, t.subject[:40] + "..." if len(t.subject) > 40 else t.subject, vars, updated)

    console.print(table)


@templates_app.command("preview")
def templates_preview(
    name: str = typer.Argument(..., help="Template name"),
    email: Optional[str] = typer.Option(None, "--email", "-e", help="Sample email for preview"),
    contact_name: Optional[str] = typer.Option(None, "--name", "-n", help="Sample name for preview"),
):
    """Preview a template with sample data."""
    engine = TemplateEngine()

    vars = {}
    if email:
        vars["email"] = email
    if contact_name:
        vars["name"] = contact_name

    try:
        subject, text, _ = engine.preview(name, vars)
        console.print(Panel(f"[bold]Subject:[/bold] {subject}\n\n{text}", title=f"Template: {name}"))
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@templates_app.command("delete")
def templates_delete(name: str = typer.Argument(..., help="Template name")):
    """Delete a template."""
    engine = TemplateEngine()
    if engine.delete(name):
        console.print(f"[green]Deleted:[/green] {name}")
    else:
        console.print(f"[yellow]Not found:[/yellow] {name}")


# ============================================================================
# Campaigns Commands
# ============================================================================


@campaigns_app.command("create")
def campaigns_create(
    name: str = typer.Argument(..., help="Campaign name"),
    template: str = typer.Option(..., "--template", "-t", help="Template name to use"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Contact tags (comma-separated)"),
):
    """Create a new campaign."""
    manager = CampaignManager()
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    try:
        campaign = manager.create(name=name, template_name=template, contact_tags=tag_list)
        console.print(f"[green]Created campaign:[/green] {campaign.name} (ID: {campaign.id})")
        console.print(f"  Template: {campaign.template_name}")
        console.print(f"  Recipients: {campaign.total_count}")
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@campaigns_app.command("list")
def campaigns_list(
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status"),
):
    """List all campaigns."""
    manager = CampaignManager()
    status_filter = CampaignStatus(status) if status else None
    campaigns = manager.list(status=status_filter)

    if not campaigns:
        console.print("[yellow]No campaigns found[/yellow]")
        return

    table = Table(title=f"Campaigns ({len(campaigns)})")
    table.add_column("ID", style="cyan")
    table.add_column("Name")
    table.add_column("Status")
    table.add_column("Sent/Total")
    table.add_column("Created")

    for c in campaigns:
        status_color = {
            CampaignStatus.DRAFT: "white",
            CampaignStatus.SCHEDULED: "yellow",
            CampaignStatus.SENDING: "blue",
            CampaignStatus.COMPLETED: "green",
            CampaignStatus.FAILED: "red",
            CampaignStatus.PAUSED: "yellow",
        }.get(c.status, "white")

        table.add_row(
            c.id,
            c.name,
            f"[{status_color}]{c.status.value}[/{status_color}]",
            f"{c.sent_count}/{c.total_count}",
            c.created_at.strftime("%Y-%m-%d %H:%M"),
        )

    console.print(table)


@campaigns_app.command("send")
def campaigns_send(
    campaign_id: str = typer.Argument(..., help="Campaign ID or name"),
):
    """Send a campaign immediately."""
    manager = CampaignManager()

    # Try ID first, then name
    campaign = manager.get(campaign_id) or manager.get_by_name(campaign_id)
    if not campaign:
        console.print(f"[red]Campaign not found:[/red] {campaign_id}")
        raise typer.Exit(1)

    console.print(f"Sending campaign: [bold]{campaign.name}[/bold]")
    console.print(f"Recipients: {campaign.total_count}")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Sending...", total=campaign.total_count)

        def update_progress(sent: int, total: int):
            progress.update(task, completed=sent, description=f"Sending... {sent}/{total}")

        try:
            result = manager.send(campaign.id, progress_callback=update_progress)
            progress.update(task, completed=result.total_count)
        except ValueError as e:
            console.print(f"[red]Error:[/red] {e}")
            raise typer.Exit(1)

    console.print(f"\n[green]Campaign complete![/green]")
    console.print(f"  Sent: {result.sent_count}")
    console.print(f"  Failed: {result.failed_count}")


@campaigns_app.command("schedule")
def campaigns_schedule(
    campaign_id: str = typer.Argument(..., help="Campaign ID or name"),
    at: str = typer.Option(..., "--at", help="Send time (YYYY-MM-DD HH:MM)"),
):
    """Schedule a campaign for later."""
    manager = CampaignManager()

    campaign = manager.get(campaign_id) or manager.get_by_name(campaign_id)
    if not campaign:
        console.print(f"[red]Campaign not found:[/red] {campaign_id}")
        raise typer.Exit(1)

    try:
        send_at = datetime.strptime(at, "%Y-%m-%d %H:%M")
    except ValueError:
        console.print("[red]Invalid date format. Use YYYY-MM-DD HH:MM[/red]")
        raise typer.Exit(1)

    if send_at <= datetime.now():
        console.print("[red]Scheduled time must be in the future[/red]")
        raise typer.Exit(1)

    try:
        campaign = manager.schedule(campaign.id, send_at)
        console.print(f"[green]Scheduled:[/green] {campaign.name}")
        console.print(f"  Send at: {send_at.strftime('%Y-%m-%d %H:%M')}")
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@campaigns_app.command("status")
def campaigns_status(campaign_id: str = typer.Argument(..., help="Campaign ID or name")):
    """Show campaign status and statistics."""
    tracker = Tracker()
    manager = CampaignManager()

    campaign = manager.get(campaign_id) or manager.get_by_name(campaign_id)
    if not campaign:
        console.print(f"[red]Campaign not found:[/red] {campaign_id}")
        raise typer.Exit(1)

    stats = tracker.get_campaign_stats(campaign.id)
    if not stats:
        console.print("[red]Could not get stats[/red]")
        raise typer.Exit(1)

    console.print(Panel(
        f"[bold]Name:[/bold] {stats.campaign_name}\n"
        f"[bold]Status:[/bold] {stats.status}\n"
        f"[bold]Total:[/bold] {stats.total}\n"
        f"[bold]Sent:[/bold] {stats.sent} ({stats.success_rate:.1f}%)\n"
        f"[bold]Failed:[/bold] {stats.failed}\n"
        f"[bold]Pending:[/bold] {stats.pending}\n"
        f"[bold]Replies:[/bold] {stats.replied} ({stats.reply_rate:.1f}%)",
        title=f"Campaign: {campaign_id}",
    ))


# ============================================================================
# Stats Commands
# ============================================================================


@app.command("stats")
def stats():
    """Show overall statistics."""
    tracker = Tracker()
    overall = tracker.get_overall_stats()

    console.print(Panel(
        f"[bold]Total Campaigns:[/bold] {overall.total_campaigns}\n"
        f"[bold]Active:[/bold] {overall.active_campaigns}\n"
        f"[bold]Completed:[/bold] {overall.completed_campaigns}\n"
        f"\n"
        f"[bold]Emails Sent:[/bold] {overall.total_emails_sent}\n"
        f"[bold]Emails Failed:[/bold] {overall.total_emails_failed}\n"
        f"[bold]Total Replies:[/bold] {overall.total_replies}\n"
        f"\n"
        f"[bold]Avg Success Rate:[/bold] {overall.average_success_rate:.1f}%\n"
        f"[bold]Avg Reply Rate:[/bold] {overall.average_reply_rate:.1f}%",
        title="Overall Statistics",
    ))


# ============================================================================
# Setup Command
# ============================================================================


@app.command("setup")
def setup():
    """Verify setup and create initial inbox."""
    console.print("[bold]AgentMail Campaigns Setup[/bold]\n")

    # Check API key
    if not config.AGENTMAIL_API_KEY:
        console.print("[red]Error:[/red] AGENTMAIL_API_KEY not set in .env")
        raise typer.Exit(1)

    console.print(f"[green]API key:[/green] {config.AGENTMAIL_API_KEY[:20]}...")

    # Test API connection
    from src.client import CampaignClient

    try:
        client = CampaignClient()
        inbox_id = client.get_or_create_inbox()
        console.print(f"[green]Inbox ready:[/green] {client.inbox_email}")
        console.print(f"[green]Inbox ID:[/green] {inbox_id}")
    except Exception as e:
        console.print(f"[red]Failed to connect:[/red] {e}")
        raise typer.Exit(1)

    console.print("\n[green]Setup complete![/green] You're ready to send campaigns.")


if __name__ == "__main__":
    app()
