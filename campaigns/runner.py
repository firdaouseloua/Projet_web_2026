import subprocess
import tempfile
import zipfile
import logging
import re

from pathlib import Path

logger = logging.getLogger(__name__)


MAX_RESULT_ARCHIVE_SIZE = 20 * 1024 * 1024
MAX_RESULT_UNCOMPRESSED_SIZE = 100 * 1024 * 1024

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

def run_campaign(template, plasmids_zip, correspondence, concentration, dilution_parameters=None, concentration_file=None,
    restriction_enzyme= None, primers_file = None, primer_pairs = None ):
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

        # The science is InSillyClo's job! We just handle the paperwork :)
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

        # Translate Django field names into actual InSillyClo arguments
        # No scientific calculations on our side, as promised :)
        parameter_flags = {
            "output_volume":
                "--output-plasmid-expected-volume",

            "enzyme_buffer_volume":
                "--enzyme-and-buffer-volume",

            "minimal_tip_volume":
                "--minimal-tip-volume",

            "minimal_remaining_well_volume":
                "--10x-minimal-remaining-well-volume",

            "dilution_tip_volume":
                "--10x-tip-volume",

            "output_concentration":
                "--concentration-of-input-plasmid-in-output",
        }

        for field, flag in parameter_flags.items():
            value = (dilution_parameters or {}).get(field)

            if value is not None:
                command.extend([flag, str(value)])

        # Individual concentrations get their own file
        # InSillyClo handles the rest of the maths, thankfully
        concentration_path = None

        if concentration_file is not None:
            concentration_path = (
                output_dir / "input-plasmid-concentrations.csv"
            )

            with concentration_path.open("wb") as file:
                for chunk in concentration_file.chunks():
                    file.write(chunk)

            command.extend([
                "--plasmid-concentration-file",
                str(concentration_path),
            ])

        # Forward gel validation options to InSillyClo.
        # Still refusing to reinvent biology in Django :)
        if restriction_enzyme:
            command.extend([
                "--restriction-enzyme-gel",
                restriction_enzyme,
            ])

        if primers_file is not None:
            primers_path = workdir / "primers.csv"

            with primers_path.open("wb") as file:
                for chunk in primers_file.chunks():
                    file.write(chunk)

            command.extend([
                "--primers-file",
                str(primers_path),
            ])

        for pair in primer_pairs or []:
            command.extend([
                "--primer-pair",
                pair,
            ])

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

        if not any(file != concentration_path for file in generated_files):
            raise RuntimeError("Simulation produced no output files.")

        # Let's not turn the server's memory into a plasmid warehouse balblabla
        if (
            sum(file.stat().st_size for file in generated_files)
            > MAX_RESULT_UNCOMPRESSED_SIZE
        ):
            raise ValueError("The simulation produced too much output.")

        # Package everything before TemporaryDirectory deletes it
        # This time we're actually keeping the results. Character development <''>
        results_zip = workdir / "campaign_results.zip"

        with zipfile.ZipFile(
            results_zip, "w", zipfile.ZIP_DEFLATED
        ) as archive:
            for file in generated_files:
                archive.write(file, file.relative_to(output_dir))

        if results_zip.stat().st_size > MAX_RESULT_ARCHIVE_SIZE:
            raise ValueError("The results archive is too large.")

        return results_zip.read_bytes()