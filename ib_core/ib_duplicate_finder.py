import hashlib
import os
from ib_core.ib_safety_utils import compute_file_sha256


class DuplicateFinder:
    """Yerel klasörlerde boyut + kısmi/tam SHA-256 hash ile çift (duplicate) dosyaları tespit eden sınıf."""

    CHUNK_SIZE = 65536

    @classmethod
    def _partial_hash(cls, file_path, fsize):
        """Dosyanın ilk ve son 64 KB bloklarından hızlı kısmi SHA-256 özeti hesaplar."""
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            h.update(f.read(cls.CHUNK_SIZE))
            if fsize > cls.CHUNK_SIZE * 2:
                f.seek(-cls.CHUNK_SIZE, os.SEEK_END)
                h.update(f.read(cls.CHUNK_SIZE))
        return h.hexdigest()

    @classmethod
    def _full_hash(cls, file_path, cancel_check=None):
        """Dosyanın tamamı için SHA-256 özeti hesaplar."""
        return compute_file_sha256(file_path, cancel_check=cancel_check, chunk_size=1048576)

    @classmethod
    def find_duplicates(cls, root_dirs, cancel_check=None, progress_cb=None):
        """Verilen yerel klasör ve/veya dosya yolu listesinde çift dosyaları bulur ve (gruplar, gereksiz_bayt) döndürür."""
        size_groups = {}
        seen_paths = set()
        scanned = 0

        for r_dir in root_dirs:
            if cancel_check and cancel_check():
                return [], 0
            if not r_dir:
                continue
            if os.path.isfile(r_dir):
                try:
                    norm_key = os.path.normcase(os.path.abspath(r_dir))
                    if norm_key not in seen_paths:
                        seen_paths.add(norm_key)
                        fsize = int(os.stat(r_dir, follow_symlinks=False).st_size)
                        scanned += 1
                        if fsize > 0:
                            size_groups.setdefault(fsize, []).append(r_dir)
                        if progress_cb and scanned % 250 == 0:
                            progress_cb(f"⏳ Dosya boyutları taranıyor ({scanned:,} dosya)...".replace(",", "."))
                except OSError:
                    pass
                continue
            if not os.path.isdir(r_dir):
                continue
            stack = [r_dir]
            while stack and not (cancel_check and cancel_check()):
                curr = stack.pop()
                try:
                    with os.scandir(curr) as it:
                        for entry in it:
                            if cancel_check and cancel_check():
                                return [], 0
                            try:
                                if entry.is_dir(follow_symlinks=False):
                                    stack.append(entry.path)
                                else:
                                    norm_key = os.path.normcase(os.path.abspath(entry.path))
                                    if norm_key in seen_paths:
                                        continue
                                    seen_paths.add(norm_key)
                                    fsize = int(entry.stat(follow_symlinks=False).st_size)
                                    scanned += 1
                                    if fsize > 0:
                                        size_groups.setdefault(fsize, []).append(entry.path)
                                    if progress_cb and scanned % 250 == 0:
                                        progress_cb(f"⏳ Dosya boyutları taranıyor ({scanned:,} dosya)...".replace(",", "."))
                            except OSError:
                                continue
                except OSError:
                    continue

        candidates = [(sz, paths) for sz, paths in size_groups.items() if len(paths) > 1]
        total_cand = sum(len(p) for _, p in candidates)
        checked = 0
        partial_groups = {}

        for sz, paths in candidates:
            for p in paths:
                if cancel_check and cancel_check():
                    return [], 0
                checked += 1
                try:
                    ph = cls._partial_hash(p, sz)
                    partial_groups.setdefault((sz, ph), []).append(p)
                except OSError:
                    continue
                if progress_cb and checked % 50 == 0:
                    progress_cb(f"⏳ Kısmi hash kontrolü ({checked:,} / {total_cand:,})...".replace(",", "."))

        full_groups = {}
        for (sz, ph), paths in partial_groups.items():
            if len(paths) < 2:
                continue
            if sz <= cls.CHUNK_SIZE:
                full_groups[(sz, ph)] = list(paths)
                continue
            for p in paths:
                if cancel_check and cancel_check():
                    return [], 0
                try:
                    fh = cls._full_hash(p, cancel_check=cancel_check)
                    if fh:
                        full_groups.setdefault((sz, fh), []).append(p)
                except OSError:
                    continue

        dup_groups = []
        wasted_bytes = 0
        for (sz, fh), paths in full_groups.items():
            if len(paths) > 1:
                dup_groups.append((fh[:12], sz, sorted(paths)))
                wasted_bytes += sz * (len(paths) - 1)

        dup_groups.sort(key=lambda g: g[1] * (len(g[2]) - 1), reverse=True)
        return dup_groups, wasted_bytes
