"""Metadata-aware class ID selection shared by model and explanation code."""


NORMAL_CLASS_NAMES = {"normal", "benign"}


def resolve_class_index(class_names, requested=None, normal_index=None):
    """Resolve an explicit class ID or choose the first non-normal metadata class."""
    names = list(class_names)
    if not names or len(names) != len(set(names)):
        raise ValueError("Class names must be non-empty and unique")
    if normal_index is not None:
        if isinstance(normal_index, bool) or not isinstance(normal_index, int):
            raise ValueError("Normal class index must be an integer from the metadata")
        if not 0 <= normal_index < len(names):
            raise ValueError("Normal class index is outside the metadata class order")
    if requested is None:
        normal_ids = {normal_index} if normal_index is not None else {
            index for index, name in enumerate(names)
            if str(name).strip().casefold() in NORMAL_CLASS_NAMES
        }
        requested = next((index for index in range(len(names)) if index not in normal_ids), None)
        if requested is None:
            raise ValueError("Cannot choose an attack class: metadata contains no non-normal class")
    if isinstance(requested, bool) or not isinstance(requested, int):
        raise ValueError("Class index must be an integer from the metadata")
    if not 0 <= requested < len(names):
        raise ValueError(f"Class index must be in [0, {len(names) - 1}]")
    return requested
