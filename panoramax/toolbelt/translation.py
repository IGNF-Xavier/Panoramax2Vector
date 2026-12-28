"""Translations read straight from a ``.ts`` file.

Release packages are built by ``lrelease``, which turns each ``.ts`` file into
the ``.qm`` Qt loads. A plugin installed from the sources, or zipped without
that step, would stay in English: this translator covers that case.
"""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

from qgis.PyQt.QtCore import QTranslator

#: Entries of a ``.ts`` file which must not be shown.
IGNORED_TYPES = ("unfinished", "vanished", "obsolete")


class TsTranslator(QTranslator):
    """A translator holding the finished messages of a ``.ts`` file."""

    def __init__(self, path: Path, parent=None) -> None:
        super().__init__(parent)
        self.messages: dict[tuple[str, str], str] = {}
        for context in ElementTree.parse(path).getroot().findall("context"):
            name = context.findtext("name")
            for message in context.findall("message"):
                translation = message.find("translation")
                if (
                    translation is not None
                    and translation.text
                    and translation.get("type") not in IGNORED_TYPES
                ):
                    key = (name, message.findtext("source"))
                    self.messages[key] = translation.text

    def isEmpty(self) -> bool:
        return not self.messages

    def translate(self, context, sourceText, disambiguation=None, n=-1):
        # None lets Qt go on to the next translator, then to the source text
        return self.messages.get((context, sourceText))
