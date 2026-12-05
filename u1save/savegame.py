"""Save slots: finding PLAYER1.U1-PLAYER4.U1, reading and writing them safely, backups."""

from __future__ import annotations

import datetime as _dt
import os
import re
import shutil
from typing import Optional

from .gamedata import find_ci
from .player import PlayerData

SLOT_RE = re.compile(r"^player([1-4])\.u1$", re.IGNORECASE)
BACKUP_DIR_NAME = "u1editor-backups"
KEEP_BACKUPS = 25


def _atomic_write(path: str, data: bytes):
    tmp = path + ".tmp-u1editor"
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def list_slot_files(root: str) -> list[str]:
    """PLAYERn.U1 files in ``root``, in slot order."""
    try:
        entries = os.listdir(root)
    except OSError:
        return []
    out = [os.path.join(root, e) for e in entries
           if SLOT_RE.match(e) and os.path.isfile(os.path.join(root, e))]
    return sorted(out, key=lambda p: int(SLOT_RE.match(os.path.basename(p)).group(1)))


def find_save_root(path: str) -> Optional[str]:
    """Given a save folder, a PLAYERn.U1 or the game folder, find the folder holding the saves.

    With GOG the game writes its saves to cloud_saves (mounted over the game
    folder), so that folder wins over the game folder itself.
    """
    if not path:
        return None
    path = os.path.abspath(path)
    if os.path.isfile(path):
        path = os.path.dirname(path)
    candidates = []
    for base in (path, os.path.dirname(path)):
        cloud = find_ci(base, "cloud_saves")
        if cloud:
            candidates.append(cloud)
        candidates.append(base)
    for cand in candidates:
        if list_slot_files(cand):
            return cand
    return None


class SaveSlot:
    def __init__(self, path: str):
        self.path = os.path.abspath(path)
        self.root = os.path.dirname(self.path)
        self.file_name = os.path.basename(self.path)
        m = SLOT_RE.match(self.file_name)
        self.number = int(m.group(1)) if m else 0
        self.label = f"Slot {self.number}" if self.number else self.file_name
        self.reload()

    def reload(self):
        self.player = PlayerData.load(self.path)
        self.mtime = os.path.getmtime(self.path)

    @property
    def modified(self) -> bool:
        return self.player.is_modified()

    def changed_on_disk(self) -> bool:
        try:
            return os.path.getmtime(self.path) != self.mtime
        except OSError:
            return True

    # -- backups -------------------------------------------------------------------------
    @property
    def backup_root(self) -> str:
        stem = os.path.splitext(self.file_name)[0].upper()
        return os.path.join(self.root, BACKUP_DIR_NAME, stem)

    def backup(self) -> str:
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = os.path.join(self.backup_root, stamp)
        n = 1
        while os.path.exists(dest):
            n += 1
            dest = os.path.join(self.backup_root, f"{stamp}-{n}")
        os.makedirs(dest)
        if os.path.isfile(self.path):
            shutil.copy2(self.path, os.path.join(dest, self.file_name))
        self._prune_backups()
        return dest

    def _prune_backups(self):
        for old in self.list_backups()[KEEP_BACKUPS:]:
            shutil.rmtree(old, ignore_errors=True)

    def list_backups(self) -> list[str]:
        """Backup folders, newest first."""
        try:
            entries = [os.path.join(self.backup_root, e) for e in os.listdir(self.backup_root)]
        except OSError:
            return []
        return sorted((e for e in entries if os.path.isdir(e)), reverse=True)

    def restore(self, backup_dir: str):
        """Put a backup back (after backing up the current file)."""
        src = find_ci(backup_dir, self.file_name)
        if src is None:
            raise OSError(f"{backup_dir} holds no {self.file_name}")
        with open(src, "rb") as fh:
            data = fh.read()
        PlayerData(data)                             # refuse anything that is not a save
        self.backup()
        _atomic_write(self.path, data)
        self.reload()

    # -- saving --------------------------------------------------------------------------
    def save(self, make_backup: bool = True) -> Optional[str]:
        """Write the save. Returns the backup folder, if one was made."""
        data = self.player.to_bytes()
        if PlayerData(data).to_bytes() != data:       # re-read what is about to be written
            raise RuntimeError("internal error: the save does not read back identically")
        backup = self.backup() if make_backup else None
        if data != self.player.original or not os.path.isfile(self.path):
            _atomic_write(self.path, data)
        self.reload()
        return backup
