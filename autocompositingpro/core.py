"""Small, Nuke-independent validation helpers."""
import os


SUPPORTED_EXTENSIONS = {
    ".mov", ".mp4", ".mxf", ".avi", ".mkv", ".exr", ".dpx", ".tif",
    ".tiff", ".png", ".jpg", ".jpeg", ".bmp", ".webp", ".cin", ".sgi",
}


def validate_media_path(path):
    """Return a diagnostic string, or None when path exists and has a known suffix.

    This is only a basic preflight. Actual codec/reader support is determined by
    the Nuke Read node installed on the user's workstation.
    """
    if not path or not str(path).strip():
        return "No file was selected."
    normalized = os.path.expanduser(os.path.expandvars(str(path)))
    if not os.path.isfile(normalized):
        return "File does not exist or is not a regular file: {}".format(normalized)
    suffix = os.path.splitext(normalized)[1].lower()
    if suffix and suffix not in SUPPORTED_EXTENSIONS:
        return "Unrecognized media extension '{}'; Nuke may still support it.".format(suffix)
    return None


def clamp(value, low, high):
    return max(low, min(high, float(value)))
