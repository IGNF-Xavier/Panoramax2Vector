#! python3  # noqa: E265

"""Publishing the tags of the campaign on screen, on behalf of the controller.

The preview freezes what would be published; the update sends that, reads the
pictures again and says which still differ. Nothing is written without the
operator allowing it in the browser.
"""

from __future__ import annotations

from datetime import date, timedelta

from qgis.PyQt.QtCore import QObject, QUrl
from qgis.PyQt.QtGui import QDesktopServices

from panoramax2vector.logic import kept_tags, publication, publication_values
from panoramax2vector.logic.calibration import context_from_picture
from panoramax2vector.logic.campaigns import campaign_code
from panoramax2vector.logic.lens_math import LensError
from panoramax2vector.logic.publication import ADDED, REMOVED, REPLACED
from panoramax2vector.service import publisher as publishing
from panoramax2vector.service.sign_in import SignIn
from panoramax2vector.toolbelt import PlgOptionsManager

#: names listed of the pictures still to update
NAMED = 6


def _covers(first: str, last: str, day: str) -> bool:
    """Whether a sequence may hold pictures of a day, a time zone apart."""
    try:
        wanted = date.fromisoformat(day)
        start = date.fromisoformat(first) - timedelta(days=1)
        end = date.fromisoformat(last) + timedelta(days=1)
    except ValueError:
        return True
    return start <= wanted <= end


class PublicationFlow(QObject):
    """The publication section of the campaign tab."""

    def __init__(self, controller) -> None:
        super().__init__(controller)
        self.c = controller
        self.box = controller.panel.campaign.publication
        self.box.previewRequested.connect(self.preview)
        self.box.publishRequested.connect(self.publish)
        self.box.cancelRequested.connect(self.reset)
        self.box.choiceChanged.connect(self._show_preview)
        self.sign_in = SignIn(self)
        self.sign_in.waiting.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        self.sign_in.granted.connect(self._granted)
        self.sign_in.failed.connect(self._refused)
        #: how requests are sent, replaced by the tests
        self.transport = publishing.send
        self.publisher = None
        self.context = None
        self.code = ""
        self._reading = 0  # answers of an abandoned reading are dropped
        self._clear()

    def _clear(self) -> None:
        self.values = None
        self.owner = ""
        self.sequences: list = []
        #: {picture: (tilt, lens)} as they were when first previewed
        self.intent: dict = {}
        self.shots: list = []
        #: {picture: Picture} as last read
        self.fresh: dict = {}
        self.changes: list = []
        self.too_long = ""  # lens model which does not fit in a tag

    @property
    def sending(self) -> bool:
        return self.publisher is not None

    def follow(self, picture) -> None:
        """The picture on screen changed: another campaign starts afresh."""
        code = campaign_code(context_from_picture(picture)) if picture else ""
        if code != self.code and not self.sending:
            self.reset()
            self.box.forget()
            self.code = code

    def reset(self) -> None:
        if self.sending:
            return
        self._reading += 1
        self.sign_in.cancel()
        self._clear()
        self.box.show_idle()

    def close(self) -> None:
        self._reading += 1
        self.sign_in.cancel()

    # -- the preview -------------------------------------------------------

    def preview(self) -> None:
        picture = self.c.current_picture
        context = context_from_picture(picture) if picture else None
        code = campaign_code(context) if context else ""
        owner = getattr(picture, "owner", "")
        if not code or not owner:
            self.box.show_idle(
                self.tr("Open a picture of the campaign to publish."), "warning"
            )
            return
        settings = PlgOptionsManager.get_plg_settings()
        instance = self.c.map_tool.api_client.base_url.rstrip("/")
        if (
            settings.my_account_id
            and settings.my_account_instance.rstrip("/") == instance
            and settings.my_account_id != owner
        ):
            self.box.show_idle(
                self.tr(
                    "These pictures belong to another account: only their author "
                    "publishes corrections."
                ),
                "warning",
            )
            return
        self._clear()
        self.code, self.context, self.owner = code, context, owner
        self.values = publication_values.values_of(
            self.c.known_height(context),
            self.c.fix.landmarks(context),
            self.c.fix.passes(context),
        )
        self.box.show_busy(self.tr("Reading the pictures of the campaign…"))
        self._reading += 1
        reading = self._reading
        opened = picture.get_sequence_id()

        def listed(collections) -> None:
            if reading != self._reading:
                return
            if collections is None:
                self._unreadable()
                return
            self.sequences = [
                sequence
                for sequence, first, last in collections
                if sequence != opened and _covers(first, last, context.day)
            ]
            self.sequences.insert(0, opened)
            self._read(self._previewed)

        self.c.map_tool.api_client.request_collections(owner, listed)

    def _read(self, callback) -> None:
        """The pictures of the campaign as published now; None on failure."""
        client = self.c.map_tool.api_client
        reading = self._reading
        remaining = list(self.sequences)
        found: dict = {}

        def received(pictures=None, first: bool = False) -> None:
            if reading != self._reading:
                return
            if not first:
                if pictures is None:
                    callback(None)
                    return
                for picture in pictures:
                    if campaign_code(context_from_picture(picture)) == self.code:
                        found[picture.get_id()] = picture
            if remaining:
                client.request_items(remaining.pop(0), received, fresh=True)
                return
            self.fresh = found
            callback([self._shot(picture) for picture in found.values()])

        received(first=True)

    def _shot(self, picture):
        identifier = picture.get_id()
        if identifier not in self.intent:
            self.intent[identifier] = (
                self.c.campaign_flow.measure_of(picture),
                self._lens_of(picture),
            )
        tilt, lens = self.intent[identifier]
        return publication_values.shot_of(picture, tilt, lens)

    def _lens_of(self, picture):
        """(key, model) of the lens chosen for a picture, None when none was."""
        text = self.c.lens_record_of(picture)
        if text is None:
            text = self.c._stored_lens(picture) if self.c._flat(picture) else ""
        try:
            return publication_values.lens_tag(picture, text)
        except (ValueError, LensError) as error:
            self.too_long = str(error)
            return None

    def _previewed(self, shots) -> None:
        if shots is None:
            self._unreadable()
            return
        self.shots = shots
        self._show_preview()

    def _unreadable(self) -> None:
        self.box.show_idle(
            self.tr("The pictures could not all be read: try again."), "error"
        )

    def _plan(self, shots: list, account: str) -> list:
        if account and account != self.owner:
            return []  # nothing but what the preview showed is ever sent
        kept, values = publication.chosen(shots, self.values, self.box.chosen())
        return publication.plan(kept, values, account)

    def _show_preview(self) -> None:
        if self.values is None or self.sending:
            return
        everything = publication.plan(self.shots, self.values, self.owner)
        counts = publication.summary(everything)
        lines = [
            (group, self._title(group), self._detail(group, counts))
            for group, keys in publication.GROUPS.items()
            if any(key in counts for key in keys)
            or (group == publication.TILT_GROUP and publication.ANGLES in counts)
        ]
        who = self.tr("{0}: {1} picture(s) in the campaign.").format(
            QUrl(self.c.map_tool.api_client.base_url).host(), len(self.shots)
        )
        others = sum(1 for shot in self.shots if shot.owner != self.owner)
        if others:
            who += " " + self.tr("Of another account, left as they are: {0}.").format(
                others
            )
        if self.too_long:
            who += " " + self.tr(
                "The lens model {0} is too long for a tag: it is not published."
            ).format(self.too_long)
        if not lines:
            self.box.show_result(
                self.tr("The tags of the {0} pictures are already up to date.").format(
                    len(self.shots)
                ),
                "ok",
            )
            return
        # the boxes exist before they are read: all checked the first time
        self.box.show_preview(who, lines, self.tr("Update"))
        self.changes = self._plan(self.shots, self.owner)
        count = len(self.changes)
        if count > 1:
            button = self.tr("Update the tags of {0} pictures").format(count)
        else:
            button = self.tr("Update the tags of one picture") if count else ""
        self.box.show_preview(who, lines, button)

    def _title(self, group: str) -> str:
        if group == publication.HEIGHT_GROUP:
            return self.tr("Camera height: {0:.2f} m").format(self.values.height["m"])
        return {
            publication.LENS_GROUP: self.tr("Lens"),
            publication.TILT_GROUP: self.tr("Pitch and roll given here"),
            publication.FIX_GROUP: self.tr("Position fix"),
        }[group]

    def _detail(self, group: str, counts: dict) -> str:
        names = {
            "camera:distortion": self.tr("lens model"),
            "camera:warp": self.tr("stretch"),
            "camera:attitude": self.tr("tilt tag"),
            publication.ANGLES: self.tr("pitch and roll of the pictures"),
            "position:shift": self.tr("shift"),
            "position:landmark": self.tr("landmarks"),
            "position:skipped": self.tr("milestones without a landmark"),
            "position:accuracy": self.tr("accuracy"),
        }
        actions = {
            ADDED: self.tr("added to {0}"),
            REPLACED: self.tr("replaced on {0}"),
            REMOVED: self.tr("removed from {0}"),
        }
        keys = publication.GROUPS[group]
        if group == publication.TILT_GROUP:
            keys = (*keys, publication.ANGLES)
        lines = []
        for key in keys:
            said = [
                text.format(counts[key][done])
                for done, text in actions.items()
                if counts.get(key, {}).get(done)
            ]
            if said:
                line = ", ".join(said)
                if key in names:  # the height has its title only
                    line = f"{names[key]} : {line}"
                lines.append(line)
        return "\n".join(lines)

    # -- the update --------------------------------------------------------

    def publish(self) -> None:
        """Ask for an access, in the browser; the update follows."""
        if self.values is None or self.sending:
            return
        self.box.show_busy(
            self.tr("Allow the access in your browser: nothing is sent before.")
        )
        self.sign_in.start(self.c.map_tool.api_client.base_url, publishing=True)

    def _refused(self, why: str) -> None:
        self.box.show_result(
            (
                self.tr("No access was given in five minutes: nothing was changed.")
                if why == "too_long"
                else self.tr("The instance could not be reached: nothing was changed.")
            ),
            "error",
            self.tr("Try again"),
        )

    def _granted(self, token: str, token_id: str, instance: str) -> None:
        self.publisher = publishing.Publisher(
            instance, self._read, self._plan, self, self.transport
        )
        self.publisher.progress.connect(
            lambda done, total: self.box.show_progress(
                self.tr("Updating the tags: {0} of {1} pictures.").format(done, total),
                done,
                total,
            )
        )
        self.publisher.finished.connect(self._done)
        self.box.show_busy(self.tr("Reading the pictures of the campaign…"))
        self.box.btn_cancel.setVisible(False)  # nothing to stop it with
        self.publisher.run(token, token_id)

    def _done(self, report) -> None:
        self.publisher.deleteLater()
        self.publisher = None
        if report.planned:
            self._take_in()
        if report.problem == publishing.NOT_SIGNED_IN:
            self.box.show_result(
                self.tr("The access was not accepted: nothing was changed."),
                "error",
                self.tr("Try again"),
            )
        elif report.problem == publishing.NOT_YOURS:
            self.box.show_result(
                self.tr(
                    "These pictures belong to another account than the one you "
                    "signed in with: nothing was changed."
                ),
                "error",
            )
        elif report.problem:
            sent = (
                self.tr(
                    "The tags were sent but the pictures could not be read again: "
                    "try again to check them."
                )
                if report.planned
                else self.tr("The pictures could not be read: nothing was changed.")
            )
            self.box.show_result(sent, "error", self.tr("Try again"))
        elif report.missing:
            names = ", ".join(report.missing[:NAMED])
            if len(report.missing) > NAMED:
                names += "…"
            text = self.tr(
                "Tags up to date on {0} picture(s), unchanged on {1}: {2}"
            ).format(report.done, len(report.missing), names)
            if report.error:
                text += " " + self.tr("The instance answered: {0}").format(report.error)
            count = len(report.missing)
            self.box.show_result(
                text,
                "warning",
                (
                    self.tr("Retry the tags of these {0} pictures").format(count)
                    if count > 1
                    else self.tr("Retry the tags of this picture")
                ),
            )
        else:
            self.box.show_result(
                self.tr(
                    "Tags up to date on {0} picture(s), checked by reading them again."
                ).format(report.planned),
                "ok",
            )

    def _take_in(self) -> None:
        """What was published is what the pictures say from now on."""
        removed = {
            picture: sorted(keys - self._carried(picture))
            for picture, keys in publication_values.removed_keys(self.changes).items()
        }
        removed = {picture: keys for picture, keys in removed.items() if keys}
        loaded = [self.c.current_picture, self.c.second_view.picture]
        loaded += [p for pictures in self.c.fix._pictures.values() for p in pictures]
        for picture in loaded:
            fresh = self.fresh.get(picture.get_id()) if picture else None
            if fresh is not None and fresh is not picture:
                picture.properties = fresh.properties
                picture.kept_tags = []
                picture.read_tags()
                self.c.forget_kept(picture.get_id())
        seen = self.c._seen_tags.setdefault(self.code, {})
        for identifier, picture in self.fresh.items():
            said = kept_tags.pairs(picture.properties)
            if said:
                seen[identifier] = said
            else:
                seen.pop(identifier, None)
        layer = self.c.panel.target_layer()
        self.c.write_campaign(layer, self.context, {"removed_tags": removed})
        self.c.apply_tilt()
        self.c.refresh_overlay()
        self.c.campaign_flow.refresh()

    def _carried(self, identifier: str) -> set:
        picture = self.fresh.get(identifier)
        if picture is None:
            return set()
        return {key for key, _value in kept_tags.pairs(picture.properties)}
