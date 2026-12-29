# Document intake

Upload one PDF for a shipment. It is checked, stored and parsed. **Parsing**
reads what is on the page. **Extraction** (a later day) decides what each piece
of text means. No LLM is involved.

## Request

`POST /shipments/{reference}/documents` as `multipart/form-data` with:

- `document_type`: `purchase_order`, `commercial_invoice`, `packing_list` or
  `bill_of_lading`
- `file`: the PDF, sent as `application/pdf`

Interactive documentation: <http://127.0.0.1:8000/docs>.

## Flow

```text
size limit on the whole request
  -> shipment ID format, filename, size, extension, media type, "%PDF-" start
  -> wait for the parser (one document at a time)
  -> shipment exists? save file as <document id>.pdf, record "pending"
  -> open with PDFium: encrypted, damaged, too many pages, no text?
  -> Docling: save <document id>.json
  -> record "parsed" or "failed", and an audit event
```

## Refused: nothing is stored

| Status | Code |
|---|---|
| 404 | `shipment_not_found` |
| 409 | `document_exists` |
| 413 | `file_too_large` (over 5 MiB) |
| 415 | `unsupported_extension`, `unsupported_media_type`, `not_a_pdf` |
| 422 | `invalid_shipment_id`, `invalid_filename`, `empty_file` |
| 503 | `parser_busy`, `database_unavailable`, `storage_unavailable` |

A missing or unknown `document_type` or `file` also gives 422, in FastAPI's own
format.

## Recorded as failed: status 201, `parser_status: failed`

| `parser_error` | Meaning |
|---|---|
| `encrypted_pdf` | Needs a password |
| `corrupt_pdf` | Cannot be opened, or has no pages |
| `too_many_pages` | Over 20 pages |
| `no_text` | No text layer, for example a scan (OCR is off) |
| `parser_error` | Docling failed or is not set up |
| `storage_error` | The parsed output could not be saved |

A failed document can be uploaded again. A parsed one cannot be replaced.

## Completeness check: `text_source`

After Docling runs, every word in the PDF's own text layer must appear in the
result. If one is missing, or Docling hit the time limit, the PDF's text is kept
instead.

| `text_source` | Meaning |
|---|---|
| `docling` | Docling's result holds every word |
| `pdf_text_layer` | Every word, taken from the PDF; no table structure |

The check counts words. It does not prove that rows and columns were read in the
right order.

## Security and privacy

- The client's filename is kept only as a label. Paths use the document's ID.
- Logs contain IDs and error codes, not filenames or document text.
- The parsed text is in the upload volume, not in the database or logs.
- Docling runs locally with remote services and external plugins off.

## Limitations

- No login: the port is published to this computer only.
- The stated document type is not checked against the content.
- Parsing shares the API process. A crash in native code or running out of
  memory would stop the API, and the document would stay `pending`. Uploading
  it again replaces it.
- The time limit is checked by Docling between steps, so it is not a hard stop.
- Some layouts get no table structure from Docling. Day 6 must handle plain text.
- The busy lock works within one process. Run one worker.
- Oversized and busy requests are only limited, not rate limited.
- The extension, type and signature checks do not scan for malware.
