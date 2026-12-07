from pathlib import Path

import pymupdf


class SpecificationDocumentError(Exception):
    """Raised when a technical specification document cannot be read safely."""


def extract_specification_pdf_text(
    pdf_path: str | Path,
) -> dict:
    """
    Extract selectable text from a PDF technical specification.

    Scanned/image-only PDFs are not supported by this first version.
    """

    path = Path(pdf_path)

    if not path.exists() or not path.is_file():
        raise SpecificationDocumentError(
            "The uploaded specification PDF could not be found."
        )

    if path.suffix.lower() != ".pdf":
        raise SpecificationDocumentError(
            "Technical specification upload currently supports PDF files only."
        )

    try:
        with pymupdf.open(str(path)) as document:
            if document.is_encrypted:
                raise SpecificationDocumentError(
                    "Password-protected PDFs are not supported."
                )

            if len(document) == 0:
                raise SpecificationDocumentError(
                    "The specification PDF contains no pages."
                )

            page_text = []

            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text").strip()

                if text:
                    page_text.append({
                        "page": page_number,
                        "text": text,
                    })

    except SpecificationDocumentError:
        raise
    except Exception as exc:
        raise SpecificationDocumentError(
            f"Unable to read the specification PDF: {exc}"
        ) from exc

    combined_text = "\n\n".join(
        item["text"] for item in page_text
    )

    if not combined_text.strip():
        raise SpecificationDocumentError(
            "No selectable text was found. This may be a scanned PDF; "
            "OCR support is not included yet."
        )

    return {
        "filename": path.name,
        "page_count": len(page_text),
        "pages": page_text,
        "text": combined_text,
    }

def extract_specification_requirements(
    pdf_data: dict,
    boq_items: list[dict],
) -> dict:
    """Map explicit PDF specification lines to exact BOQ item names."""

    import re

    def normalize(value: str) -> str:
        return re.sub(
            r"[^a-z0-9]+", " ",
            str(value).casefold()
        ).strip()

    requirements = {}
    unmatched_lines = []
    ambiguous_lines = []
    duplicate_items = set()

    for page in pdf_data.get("pages", []):
        for raw_line in page.get("text", "").splitlines():
            line = raw_line.strip()

            if ":" not in line:
                continue

            item_part, spec_part = line.split(":", 1)
            item_part = item_part.strip()
            spec_part = spec_part.strip()

            if not item_part or not spec_part:
                continue

            matches = [
                item for item in boq_items
                if normalize(item.get("item", "")) == normalize(item_part)
            ]

            if len(matches) == 1:
                boq_name = str(matches[0]["item"]).strip()

                if boq_name in requirements:
                    requirements.pop(boq_name, None)
                    duplicate_items.add(boq_name)
                    ambiguous_lines.append({
                        "line": line,
                        "page": page.get("page"),
                        "reason": "Duplicate specification for this BOQ item.",
                    })
                    continue

                if boq_name in duplicate_items:
                    ambiguous_lines.append({
                        "line": line,
                        "page": page.get("page"),
                        "reason": "BOQ item already has conflicting specification lines.",
                    })
                    continue

                requirements[boq_name] = {
                    "required_spec": spec_part,
                    "page": page.get("page"),
                    "source_text": line,
                }

            elif len(matches) > 1:
                ambiguous_lines.append({
                    "line": line,
                    "page": page.get("page"),
                    "reason": "Multiple BOQ items matched.",
                })
            else:
                unmatched_lines.append({
                    "line": line,
                    "page": page.get("page"),
                })

    if not requirements:
        raise SpecificationDocumentError(
            "No clear item-wise specifications matched the BOQ."
        )

    return {
        "filename": pdf_data.get("filename"),
        "requirements": requirements,
        "unmatched_lines": unmatched_lines,
        "ambiguous_lines": ambiguous_lines,
    }
