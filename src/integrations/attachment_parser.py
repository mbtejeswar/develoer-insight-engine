"""
Attachment Parser - Multimodal attachment parsing from Jira tickets
Supports PDF, DOCX, and image attachments
"""

from typing import Dict, Any, List, Optional, BinaryIO
from pathlib import Path
from datetime import datetime

from jira_integration.client import get_jira_client
from utils.logger import get_logger


logger = get_logger(__name__)


class AttachmentParser:
    """
    Multimodal attachment parser for Jira tickets.

    Supports:
    - PDF documents (text extraction)
    - DOCX documents (text extraction)
    - Images (OCR with vision models - placeholder for future)
    - Text files (direct reading)
    """

    def __init__(self):
        self.jira_client = get_jira_client()
        self.temp_dir = Path("state/attachments")
        self.temp_dir.mkdir(parents=True, exist_ok=True)

        logger.info("AttachmentParser initialized")

    def parse_attachments(
        self,
        issue_key: str,
        max_attachments: int = 5,
        max_size_mb: float = 10.0,
    ) -> Dict[str, Any]:
        """
        Parse all attachments from a Jira ticket.

        Args:
            issue_key: Jira ticket key
            max_attachments: Maximum number of attachments to parse
            max_size_mb: Maximum attachment size in MB

        Returns:
            Dict with:
            - total_attachments: Total attachments found
            - parsed_attachments: Number successfully parsed
            - content: Combined text content from all attachments
            - attachment_details: List of individual attachment info
            - errors: List of parsing errors
        """
        logger.info(f"[AttachmentParser] Parsing attachments for {issue_key}")

        result = {
            "total_attachments": 0,
            "parsed_attachments": 0,
            "content": "",
            "attachment_details": [],
            "errors": [],
        }

        try:
            # Fetch issue with attachments
            issue = self.jira_client.get_issue(issue_key)
            fields = issue.get("fields", {})
            attachments = fields.get("attachment", [])

            if not attachments:
                logger.info(f"[AttachmentParser] No attachments found for {issue_key}")
                return result

            result["total_attachments"] = len(attachments)
            logger.info(f"[AttachmentParser] Found {len(attachments)} attachments")

            # Sort by size (smallest first) and limit
            attachments = sorted(attachments, key=lambda a: a.get("size", 0))[:max_attachments]

            all_content = []

            for attachment in attachments:
                try:
                    # Check size
                    size_bytes = attachment.get("size", 0)
                    size_mb = size_bytes / (1024 * 1024)

                    if size_mb > max_size_mb:
                        logger.warning(
                            f"[AttachmentParser] Skipping {attachment.get('filename')} "
                            f"(size: {size_mb:.1f}MB > {max_size_mb}MB limit)"
                        )
                        result["errors"].append(
                            f"Skipped {attachment.get('filename')}: size exceeds limit"
                        )
                        continue

                    # Parse attachment
                    content = self._parse_single_attachment(issue_key, attachment)

                    if content:
                        all_content.append(content)

                        result["attachment_details"].append({
                            "filename": attachment.get("filename"),
                            "mimetype": attachment.get("mimeType"),
                            "size": size_bytes,
                            "content_length": len(content),
                            "parsed": True,
                        })

                        result["parsed_attachments"] += 1
                    else:
                        result["errors"].append(
                            f"Failed to parse {attachment.get('filename')}"
                        )

                except Exception as exc:
                    logger.warning(
                        f"[AttachmentParser] Error parsing {attachment.get('filename')}: {exc}"
                    )
                    result["errors"].append(
                        f"Error parsing {attachment.get('filename')}: {str(exc)}"
                    )

            # Combine all content
            result["content"] = "\n\n---\n\n".join(all_content)

            logger.info(
                f"[AttachmentParser] Parsed {result['parsed_attachments']}/{result['total_attachments']} "
                f"attachments for {issue_key}"
            )

        except Exception as exc:
            logger.error(f"[AttachmentParser] Failed to parse attachments: {exc}")
            result["errors"].append(f"General error: {str(exc)}")

        return result

    def _parse_single_attachment(
        self,
        issue_key: str,
        attachment: Dict[str, Any],
    ) -> Optional[str]:
        """
        Parse a single attachment.

        Args:
            issue_key: Jira ticket key
            attachment: Attachment metadata dict

        Returns:
            Extracted text content or None if parsing failed
        """
        filename = attachment.get("filename", "")
        mimetype = attachment.get("mimeType", "")
        content_url = attachment.get("content")

        if not content_url:
            logger.warning(f"[AttachmentParser] No content URL for {filename}")
            return None

        # Download attachment
        temp_path = self._download_attachment(issue_key, attachment)

        if not temp_path:
            return None

        # Parse based on type
        try:
            if mimetype == "application/pdf":
                return self._parse_pdf(temp_path)
            elif mimetype == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                return self._parse_docx(temp_path)
            elif mimetype.startswith("image/"):
                return self._parse_image(temp_path, mimetype)
            elif mimetype.startswith("text/"):
                return self._parse_text(temp_path)
            else:
                logger.info(
                    f"[AttachmentParser] Unsupported mimetype {mimetype} for {filename}"
                )
                return None

        except Exception as exc:
            logger.warning(f"[AttachmentParser] Failed to parse {filename}: {exc}")
            return None

        finally:
            # Clean up temp file
            if temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except Exception:
                    pass

    def _download_attachment(
        self,
        issue_key: str,
        attachment: Dict[str, Any],
    ) -> Optional[Path]:
        """Download attachment to temp file"""
        import requests
        import uuid

        content_url = attachment.get("content")
        filename = attachment.get("filename", "unknown")

        try:
            response = requests.get(
                content_url,
                auth=(self.jira_client.email, self.jira_client.api_token),
                timeout=60,
            )

            if response.status_code == 200:
                # Create temp file
                temp_filename = f"{uuid.uuid4()}_{filename}"
                temp_path = self.temp_dir / temp_filename

                with open(temp_path, 'wb') as f:
                    f.write(response.content)

                logger.debug(f"[AttachmentParser] Downloaded {filename} to {temp_path}")
                return temp_path
            else:
                logger.warning(
                    f"[AttachmentParser] Failed to download {filename}: "
                    f"{response.status_code}"
                )
                return None

        except Exception as exc:
            logger.warning(f"[AttachmentParser] Download error for {filename}: {exc}")
            return None

    def _parse_pdf(self, filepath: Path) -> Optional[str]:
        """Extract text from PDF"""
        try:
            import PyPDF2

            with open(filepath, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                text_parts = []

                for page in reader.pages:
                    try:
                        text = page.extract_text()
                        if text.strip():
                            text_parts.append(text)
                    except Exception as exc:
                        logger.warning(f"[AttachmentParser] Error extracting PDF page: {exc}")

                content = "\n\n".join(text_parts)

                logger.info(
                    f"[AttachmentParser] Extracted {len(content)} chars from PDF "
                    f"({len(reader.pages)} pages)"
                )

                return content if content.strip() else None

        except ImportError:
            logger.warning("[AttachmentParser] PyPDF2 not installed - cannot parse PDFs")
            return None
        except Exception as exc:
            logger.warning(f"[AttachmentParser] Failed to parse PDF: {exc}")
            return None

    def _parse_docx(self, filepath: Path) -> Optional[str]:
        """Extract text from DOCX"""
        try:
            from docx import Document

            doc = Document(filepath)
            text_parts = []

            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)

            # Extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join([cell.text for cell in row.cells])
                    if row_text.strip():
                        text_parts.append(row_text)

            content = "\n\n".join(text_parts)

            logger.info(
                f"[AttachmentParser] Extracted {len(content)} chars from DOCX "
                f"({len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables)"
            )

            return content if content.strip() else None

        except ImportError:
            logger.warning("[AttachmentParser] python-docx not installed - cannot parse DOCX")
            return None
        except Exception as exc:
            logger.warning(f"[AttachmentParser] Failed to parse DOCX: {exc}")
            return None

    def _parse_image(self, filepath: Path, mimetype: str) -> Optional[str]:
        """
        Extract text from image using OCR.

        For MVP, returns placeholder. Full implementation would use:
        - Tesseract OCR for basic text extraction
        - Vision models (Claude 3.5 Sonnet, GPT-4V) for understanding
        """
        logger.info(
            f"[AttachmentParser] Image OCR not implemented for {filepath.name} "
            f"(type: {mimetype})"
        )

        # Placeholder: In production, integrate Tesseract or vision API
        return None

    def _parse_text(self, filepath: Path) -> Optional[str]:
        """Read text file"""
        try:
            # Try different encodings
            encodings = ['utf-8', 'latin-1', 'cp1252']

            for encoding in encodings:
                try:
                    with open(filepath, 'r', encoding=encoding) as f:
                        content = f.read()

                    if content.strip():
                        logger.info(
                            f"[AttachmentParser] Read {len(content)} chars from text file "
                            f"(encoding: {encoding})"
                        )

                        return content

                except UnicodeDecodeError:
                    continue

            logger.warning(f"[AttachmentParser] Failed to decode {filepath.name}")
            return None

        except Exception as exc:
            logger.warning(f"[AttachmentParser] Failed to read text file: {exc}")
            return None


# Singleton
_parser = None


def get_attachment_parser() -> AttachmentParser:
    """Get or create AttachmentParser singleton"""
    global _parser
    if _parser is None:
        _parser = AttachmentParser()
    return _parser
