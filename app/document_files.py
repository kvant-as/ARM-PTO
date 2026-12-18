"""Document metadata for uploads and files stored before filenames were kept."""
import mimetypes
import re
import zlib
from io import BytesIO
from pathlib import PureWindowsPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile


BINARY = "application/octet-stream"
SIGNATURES = {
    b"%PDF-": ("pdf", "application/pdf"),
    b"\x89PNG\r\n\x1a\n": ("png", "image/png"),
    b"\xff\xd8\xff": ("jpg", "image/jpeg"),
    b"GIF87a": ("gif", "image/gif"),
    b"GIF89a": ("gif", "image/gif"),
    b"{\\rtf": ("rtf", "application/rtf"),
}
OFFICE_FILES = {
    "word/document.xml": ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "xl/workbook.xml": ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "ppt/presentation.xml": ("pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
}


def document_values(upload):
    # Strip client-side paths and control characters while keeping Cyrillic names.
    filename = re.sub(r"[\x00-\x1f\x7f]", "", PureWindowsPath(upload.filename).name).strip()
    if filename in ("", ".", "..") or len(filename) > 255:
        raise ValueError("укажите корректное имя файла длиной до 255 символов")
    mime = upload.mimetype
    if mime == BINARY or not re.fullmatch(r"[\w.+-]+/[\w.+-]+", mime, re.ASCII) or len(mime) > 255:
        mime = mimetypes.guess_type(filename)[0] or BINARY
    return {"content": upload.read(), "filename": filename, "mime_type": mime}


def legacy_format(content):
    for signature, file_type in SIGNATURES.items():
        if content.startswith(signature):
            return file_type
    if content.startswith(b"PK\x03\x04"):
        try:
            with ZipFile(BytesIO(content)) as archive:
                # Only inspect the small Office manifest, never extract the document.
                if "[Content_Types].xml" in archive.namelist():
                    info = archive.getinfo("[Content_Types].xml")
                    if info.file_size <= 262144 and info.compress_type in (ZIP_STORED, ZIP_DEFLATED):
                        manifest = archive.read(info)
                        for path, (extension, mime) in OFFICE_FILES.items():
                            if path in archive.namelist() and (mime + ".main+xml").encode() in manifest:
                                return extension, mime
                return "zip", "application/zip"
        except (BadZipFile, OSError, RuntimeError, ValueError, EOFError, zlib.error):
            pass
    return "bin", BINARY
