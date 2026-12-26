import json
from pathlib import Path

import typer

from boatrace_agent.jobs.analyze import run_analyze, run_process_pending

app = typer.Typer(help="Boatrace prediction explanation agent CLI.")


@app.command()
def analyze(
    prediction_id: str = typer.Option(..., "--prediction-id", help="Target prediction ID."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Run without writing to the database."),
    input_path: Path | None = typer.Option(
        None,
        "--input",
        help="Fixture or JSON file with the full 120-combination prediction input.",
        exists=True,
        dir_okay=False,
        readable=True,
    ),
) -> None:
    """Analyze a single prediction and generate a verified explanation."""
    if not dry_run:
        raise typer.BadParameter("this slice only supports --dry-run; database writes are out of scope")
    if input_path is None:
        raise typer.BadParameter("dry-run requires --input with a full prediction fixture")

    result = run_analyze(prediction_id=prediction_id, dry_run=True, input_path=input_path)
    if result.output is None:
        raise typer.Exit(code=1)
    typer.echo(json.dumps(result.output.model_dump(mode="json"), ensure_ascii=False))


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


@app.command("read-prediction")
def read_prediction_command(
    prediction_id: str = typer.Option(..., "--prediction-id"),
    replay: bool = typer.Option(False, "--replay", help="Read archived predictions only."),
) -> None:
    """Print verified prediction inputs without executing an analysis."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from boatrace_agent.config import get_settings
    from boatrace_agent.repositories.read_prediction import read_prediction

    with Session(create_engine(get_settings().database_url)) as session:
        data = read_prediction(session, prediction_id, replay=replay)
        if data is None:
            raise typer.BadParameter("Prediction not available in selected mode")
        typer.echo(data.model_dump_json())


if __name__ == "__main__":
    app()
