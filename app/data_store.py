"""JSON persistence with atomic writes, rolling backups and corrupt-file recovery."""
import copy
import json
import os
import shutil
import tempfile
from datetime import datetime


def validate_progress(data):
    """Raise ValueError unless data looks like a Genki Study progress file."""
    if not isinstance(data, dict):
        raise ValueError("progress must be a JSON object")
    known = {"xp", "streak", "words", "dailyXp", "lastStudied", "dailyGoal"}
    if not known & set(data):
        raise ValueError("not a Genki Study progress file")
    for key in ("xp", "streak", "dailyGoal"):
        if key in data and (not isinstance(data[key], int) or isinstance(data[key], bool)
                            or data[key] < 0):
            raise ValueError(f"{key} must be a non-negative whole number")
    for key in ("words", "dailyXp", "stars"):
        if key in data and not isinstance(data[key], dict):
            raise ValueError(f"{key} must be an object")
    if "lastStudied" in data and data["lastStudied"] is not None \
            and not isinstance(data["lastStudied"], str):
        raise ValueError("lastStudied must be a date string")
    return data


class DataStore:
    """State lives in one JSON file. Saves are atomic (temp + replace); the
    previous file is copied to backups/ before each overwrite. Backups are
    pruned to the newest MAX_BACKUPS plus the last one of each of the most
    recent DAILY_BACKUP_DAYS days."""

    MAX_BACKUPS = 30
    DAILY_BACKUP_DAYS = 30

    def __init__(self, path):
        self.path = path
        self.backup_dir = os.path.join(os.path.dirname(path), "backups")
        self.recovered_from = None   # backup path used when the main file was unreadable
        self.corrupt_copy = None     # where an unreadable main file was set aside
        self._last_backup_stamp = None

    # ---------- loading ----------
    @staticmethod
    def _merge(default, data):
        merged = copy.deepcopy(default or {})
        merged.update(data)
        return merged

    def _read(self, path):
        with open(path, encoding="utf-8") as f:
            return validate_progress(json.load(f))

    def _backups_newest_first(self):
        if not os.path.isdir(self.backup_dir):
            return []
        names = [n for n in os.listdir(self.backup_dir)
                 if n.startswith("progress-") and n.endswith(".json")]
        return [os.path.join(self.backup_dir, n) for n in sorted(names, reverse=True)]

    def load(self, default=None):
        self.recovered_from = None
        self.corrupt_copy = None
        if not os.path.exists(self.path):
            return self._merge(default, {})
        try:
            return self._merge(default, self._read(self.path))
        except (OSError, ValueError):
            pass
        # Main file unreadable: keep it aside so it is never overwritten, then
        # fall back to the newest backup that still parses.
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        corrupt = os.path.join(os.path.dirname(self.path), f"progress.corrupt-{stamp}.json")
        try:
            shutil.copy2(self.path, corrupt)
            self.corrupt_copy = corrupt
        except OSError:
            pass
        for backup in self._backups_newest_first():
            try:
                data = self._read(backup)
            except (OSError, ValueError):
                continue
            self.recovered_from = backup
            return self._merge(default, data)
        self.recovered_from = None
        return self._merge(default, {})

    # ---------- saving ----------
    def save(self, data):
        folder = os.path.dirname(self.path)
        os.makedirs(folder, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            if os.path.exists(self.path):
                self._backup_current()
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    def _backup_current(self):
        # One backup per second at most (an answer burst would otherwise churn).
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        if stamp == self._last_backup_stamp:
            return
        try:
            self._read(self.path)  # never back up an unreadable file over good ones
        except (OSError, ValueError):
            return
        os.makedirs(self.backup_dir, exist_ok=True)
        try:
            shutil.copy2(self.path, os.path.join(self.backup_dir, f"progress-{stamp}.json"))
            self._last_backup_stamp = stamp
        except OSError:
            return
        self._prune_backups()

    def _prune_backups(self):
        backups = self._backups_newest_first()
        keep = set(backups[:self.MAX_BACKUPS])
        days = {}
        for path in backups:                      # newest first: first seen = last of that day
            day = os.path.basename(path)[len("progress-"):len("progress-") + 8]
            if day not in days and len(days) < self.DAILY_BACKUP_DAYS:
                days[day] = path
        keep.update(days.values())
        for path in backups:
            if path not in keep:
                try:
                    os.remove(path)
                except OSError:
                    pass

    # ---------- export / import ----------
    def export_json(self):
        with open(self.path, encoding="utf-8") as f:
            return f.read()

    def import_json(self, text, default=None):
        """Validate, merge with defaults and save. Raises ValueError on bad input."""
        data = validate_progress(json.loads(text))  # json errors are ValueErrors too
        from app import models as M
        merged = self._merge(M.DEFAULT_PROGRESS if default is None else default, data)
        self.save(merged)
        return merged
