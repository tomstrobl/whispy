import os

import yaml

_MERGE_TAG = "tag:yaml.org,2002:merge"


class _UniqueKeyLoader(yaml.SafeLoader):
    """A ``SafeLoader`` that refuses a mapping with the same key twice.

    Plain YAML keeps only the last of two equal keys, so a researcher who adds
    a second ``ui:`` block loses the first one without a message and the UIs
    fall back to their defaults. Merge keys (``<<: *anchor``) may still be
    overridden by an explicit key: only the keys written in the mapping itself
    are compared.
    """

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = {}
            for key_node, _ in node.value:
                if key_node.tag == _MERGE_TAG:
                    continue
                key = self.construct_object(key_node, deep=deep)
                try:
                    first = seen.get(key)
                except TypeError:
                    # an unhashable key: the base constructor reports it
                    continue
                line = key_node.start_mark.line + 1
                if first is not None:
                    raise ValueError(
                        f"{key_node.start_mark.name}: the key {key!r} is "
                        f"written twice in the same block, on line {first} "
                        f"and on line {line}. YAML would keep only the last "
                        f"one and ignore the first. Remove one of them or "
                        f"merge their contents.")
                seen[key] = line
        return super().construct_mapping(node, deep=deep)

# Directory holding the package-default configs (``configs/`` at the repo root).
_CONFIGS_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "configs")


def read_config(file):
    """Read a YAML configuration file.

    Parameters
    ----------
    file : str, os.PathLike, dict, or list
        Path to the YAML configuration file. An already-loaded config (``dict``
        or ``list``) is returned unchanged.

    Returns
    -------
    config : dict or list
        The configuration (whatever the YAML top level holds; the package
        configs are mappings).

    Raises
    ------
    ValueError
        If a mapping in the file has the same key twice. The message names the
        file, the key and both lines.
    """

    # Allow an already-loaded config (dict/list) to pass through unchanged. This
    # lets a single combined config be read once and its sub-sections handed to
    # the individual consumers (e.g. ExperimentScheduler, DragAndDropMUSHRA), so
    # a whole experiment can be described in one file.
    if isinstance(file, (dict, list)):
        return file

    # Always decode as UTF-8. Without an explicit encoding, Python uses the
    # locale default (cp1252 on Windows), which fails on the non-ASCII bytes in
    # the configs (e.g. the ℹ️ glyph); macOS/Linux default to UTF-8.
    with open(file, "r", encoding="utf-8") as f:
        config = yaml.load(f, Loader=_UniqueKeyLoader)
    return config


def load_design(overrides=None, *, path=None):
    """Return the global UI theme, merged with optional per-UI overrides.

    ``configs/design.yml`` is the single source of truth for the look shared by
    every whispy UI (colors, fonts, button styling). Individual UIs load it via
    this helper and may layer their own theme tweaks on top, so all listening
    tests look alike by default while remaining individually customizable.

    Parameters
    ----------
    overrides : dict, str, os.PathLike, or None, optional
        A mapping of theme keys to override, or a path to a YAML file of such
        keys. Keys whose value is ``None`` are ignored, so a per-UI config can
        keep a key as a commented placeholder without clobbering the global
        default.
    path : str, optional
        Path to the global design file. Defaults to ``configs/design.yml``.

    Returns
    -------
    dict
        The merged theme: global defaults updated with ``overrides``.
    """
    if path is None:
        path = os.path.join(_CONFIGS_DIR, "design.yml")

    design = read_config(path) or {}
    merged = dict(design)

    # A non-dict, non-None override is treated as a path to a YAML file
    # (str or os.PathLike, e.g. pathlib.Path).
    if overrides is not None and not isinstance(overrides, dict):
        overrides = read_config(overrides) or {}
    if isinstance(overrides, dict):
        merged.update({k: v for k, v in overrides.items() if v is not None})

    return merged