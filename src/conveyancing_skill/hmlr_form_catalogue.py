"""Reveal verified HMLR binaries in lookups without altering catalogue defaults."""


def apply_verified_hmlr_sources(rows, sources):
    """Return fresh rows for officially captured revisions, not a live-source claim."""
    updated = []
    for row in rows:
        source = sources.get(row["code"])
        if source is not None:
            row = {
                **row, "version": source["revision"], "file_revision_verified": True,
                "official_form_page_url": source["publication"],
                "official_download_link": source["word"]["url"],
                "official_pdf_download_link": source["pdf"]["url"],
                "source_downloads_checked_on": source["checked"],
                "official_word_sha256": source["word"]["sha256"],
                "official_pdf_sha256": source["pdf"]["sha256"],
            }
        updated.append(row)
    return updated
