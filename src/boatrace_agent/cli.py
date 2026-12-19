import json

import typer

from boatrace_agent.jobs.analyze import run_analyze, run_process_pending

app = typer.Typer(help="Boatrace prediction explanation agent CLI.")


@app.command()
def analyze(
    prediction_id: str = typer.Option(..., "--prediction-id", help="Target prediction ID."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Run without writing to the database."),
) -> None:
    """Analyze a single prediction and generate a verified explanation."""
    result = run_analyze(prediction_id=prediction_id, dry_run=dry_run)
    typer.echo(
        json.dumps(
            {
                "prediction_id": result.prediction_id,
                "dry_run": result.dry_run,
                "status": result.status,
            },
            ensure_ascii=False,
        )
    )


@app.command("process-pending")
def process_pending(
    limit: int = typer.Option(10, "--limit", min=1, help="Maximum number of predictions to process."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Run without writing to the database."),
) -> None:
    """Process pending predictions up to the specified limit."""
    results = run_process_pending(limit=limit, dry_run=dry_run)
    typer.echo(
        json.dumps(
            {
                "processed": len(results),
                "limit": limit,
                "dry_run": dry_run,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    app()
