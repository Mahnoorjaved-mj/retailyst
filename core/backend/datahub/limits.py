"""Data Hub limits and thresholds (see docs/decisions/0009-upload-limits.md)."""

MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MB
MAX_ROWS = 200_000  # per file in V1, to stay inside Neon free storage
ALLOWED_EXTENSIONS = (".csv", ".xlsx")
PREVIEW_ROWS = 20
MAX_SAVED_ERRORS = 20_000  # rejected rows stored per upload (the counts are always exact)
INSERT_BATCH = 2_000
MATCH_THRESHOLD = 90  # RapidFuzz token_sort_ratio, 0-100 (ADR 0011)
