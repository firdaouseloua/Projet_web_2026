import subprocess
import tempfile
import zipfile
import logging
import re

from pathlib import Path

logger = logging.getLogger(__name__)


def format_simulation_error(stderr, stdout=""):
    # Nobody signed up to read an entire Python traceback :)
    details = stderr or stdout or ""

    # Keep the technical chaos in the server logs
    logger.error("InSillyClo simulation failed:\n%s", details)

    match = re.search(
        r"\[([^,\]]+),\s*([^\]]+)\]\s*Cannot find sequence",
        details,
    )

    if match:
        plasmid, part = match.groups()

        return (
            f"Missing plasmid sequence: InSillyClo could not find "
            f"part '{part}' required for plasmid '{plasmid}'. "
            "Please check your correspondence table and GenBank archive."
        )

    if "MissingSequenceForInputPart" in details:
        return (
            "A required plasmid sequence could not be found. "
            "Please check your correspondence table and GenBank archive."
        )

    # If we don't recognize the error, don't expose internal paths :/
    return (
        "InSillyClo could not complete the simulation. "
        "Please check that your input files are valid and compatible."
    )

def run_campaign(template, plasmids_zip, correspondence, concentration):
    # Everyone gets their own workspace. No plasmid roommate drama!
    with tempfile.TemporaryDirectory() as temp:
        workdir = Path(temp)
        plasmid_dir = workdir / "plasmids"
        output_dir = workdir / "output"

        plasmid_dir.mkdir()
        output_dir.mkdir()

        template_path = workdir / "campaign.xlsx"
        correspondence_path = workdir / "correspondence.csv"
        archive_path = workdir / "plasmids.zip"

        # Save uploaded files so InSillyClo can actually use them
        for uploaded_file, destination in [
            (template, template_path),
            (correspondence, correspondence_path),
            (plasmids_zip, archive_path),
        ]:
            with destination.open("wb") as file:
                for chunk in uploaded_file.chunks():
                    file.write(chunk)

        # ZIP files are convenient, until someone uploads chaos!
        try:
            with zipfile.ZipFile(archive_path) as archive:
                members = [
                    member for member in archive.infolist()
                    if not member.is_dir()
                    and member.filename.lower().endswith((".gb", ".gbk"))
                ]

                if not members:
                    raise ValueError("No GenBank files found in the ZIP.")

                if (
                    len(members) > 2000
                    or sum(m.file_size for m in members) > 100 * 1024 * 1024
                ):
                    raise ValueError("The GenBank archive is too large.")

                names = [Path(m.filename).name for m in members]

                if len(names) != len(set(names)):
                    raise ValueError("Duplicate GenBank filenames found.")

                for member in members:
                    destination = plasmid_dir / Path(member.filename).name
                    with archive.open(member) as source:
                        with destination.open("wb") as target:
                            while chunk := source.read(1024 * 1024):
                                target.write(chunk)

        except zipfile.BadZipFile as exc:
            raise ValueError("Invalid ZIP archive.") from exc

        # The science is InSillyClo's job. We just handle the paperwork :)
        command = [
            "insillyclo",
            "--fail-on-error",
            "simulate",
            "--input-template-filled", str(template_path),
            "--input-parts-file", str(correspondence_path),
            "--plasmid-repository", str(plasmid_dir),
            "--default-mass-concentration", str(concentration),
            "--output-dir", str(output_dir),
        ]

        # Collect logs because debugging without errors is a nightmare :(
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
                cwd=workdir,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Simulation timed out.") from exc
        except FileNotFoundError as exc:
            raise RuntimeError("InSillyClo is not installed.") from exc

        if result.returncode != 0:
            raise RuntimeError(
                format_simulation_error( result.stderr, result.stdout,)
            )

        generated_files = list(output_dir.rglob("*"))
        generated_files = [f for f in generated_files if f.is_file()]

        if not generated_files:
            raise RuntimeError("Simulation produced no output files.")

        # Package everything before TemporaryDirectory deletes it
        # This time we're actually keeping the results. Character development <''>
        results_zip = workdir / "campaign_results.zip"

        with zipfile.ZipFile(
            results_zip, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            for file in generated_files:
                archive.write(file, file.relative_to(output_dir))

        return results_zip.read_bytes()