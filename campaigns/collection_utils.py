import io
import re
import zipfile

from django.core.files.base import ContentFile


def collection_to_zip(collection):
    # Same ZIP as before minus the manual upload drama :)
    buffer = io.BytesIO()

    seen = set()
    total_size = 0

    plasmids = collection.plasmids.values_list(
        "identifier",
        "genbank",
    ).iterator()

    with zipfile.ZipFile(
        buffer,
        "w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        for identifier, genbank in plasmids:

            if not genbank or not genbank.strip():
                raise ValueError(
                    f"Missing GenBank data for plasmid {identifier}."
                )

            # No weird filenames escaping our little ZIP
            if not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9_.-]*",
                identifier,
            ):
                raise ValueError(
                    "Invalid plasmid identifier in the collection."
                )

            filename = f"{identifier}.gb"

            if filename.lower() in seen:
                raise ValueError(
                    f"Duplicate GenBank filename: {filename}."
                )

            seen.add(filename.lower())

            content = genbank.encode("utf-8")
            total_size += len(content)

            # Same safety limits as our existing runner
            if (
                len(seen) > 2000
                or total_size > 100 * 1024 * 1024
            ):
                raise ValueError(
                    "The selected collection is too large."
                )

            archive.writestr(filename, content)

        if not seen:
            raise ValueError(
                "The selected collection contains no plasmids."
            )

    if buffer.tell() > 50 * 1024 * 1024:
        raise ValueError(
            "The generated ZIP exceeds the 50 MB limit."
        )

    return ContentFile(
        buffer.getvalue(),
        name="collection.zip",
    )