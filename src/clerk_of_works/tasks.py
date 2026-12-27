"""Task state kept in the repository so any session, on any model, can resume.

Each task gets its own folder under ``.clerk/state/<task-id>/`` so that
people working in parallel do not collide on one shared progress file.
"""

from __future__ import annotations

import html
import json
import re
from datetime import UTC, datetime
from pathlib import Path

STATE_DIR = Path(".clerk") / "state"
# The files `clerk task` writes. Any other file in a task's folder is the project's own.
NOTES = ("feature-list.json", "open-questions.md", "progress.md", "scope.json")
_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class TaskError(ValueError):
    pass


def task_dir(root: Path, task_id: str) -> Path:
    if not _TASK_ID.match(task_id):
        raise TaskError("task id must be letters, digits, '.', '_' or '-' (max 64)")
    return root / STATE_DIR / task_id


def start(root: Path, task_id: str, title: str) -> Path:
    folder = task_dir(root, task_id)
    if folder.exists():
        raise TaskError(f"task {task_id} already exists")
    folder.mkdir(parents=True)
    (folder / "feature-list.json").write_text(
        json.dumps({"task": task_id, "title": title, "features": []}, indent=2) + "\n",
        encoding="utf-8",
    )
    (folder / "progress.md").write_text(f"# {task_id}: {title}\n\n", encoding="utf-8")
    (folder / "open-questions.md").write_text("# Open questions\n\n", encoding="utf-8")
    return folder


def log(root: Path, task_id: str, note: str) -> Path:
    folder = task_dir(root, task_id)
    if not folder.exists():
        raise TaskError(f'no task {task_id}; run `clerk task start {task_id} "<title>"`')
    stamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    with (folder / "progress.md").open("a", encoding="utf-8") as handle:
        handle.write(f"- {stamp}: {note.strip()}\n")
    return folder / "progress.md"


def _folders(root: Path) -> list[Path]:
    base = root / STATE_DIR
    return sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []


def _status_lines(folder: Path) -> list[str]:
    features = []
    try:
        data = _load(folder / "feature-list.json")
        features = data.get("features", [])
        title = data.get("title", "")
    except TaskError:
        title = "(unreadable feature list)"
    passing = sum(1 for f in features if f.get("passes"))
    lines = [f"{folder.name}: {title} ({passing}/{len(features)} features passing)"]
    progress = folder / "progress.md"
    has_entries = progress.exists() and any(
        ln.startswith("- ") for ln in progress.read_text(encoding="utf-8").splitlines()
    )
    if not features and has_entries:
        lines.append(
            f"  hint: no features tracked for {folder.name};"
            f' consider `clerk task feature {folder.name} add "..."`'
        )
    return lines


def status(root: Path) -> list[str]:
    """Every task with a folder here, open or not."""
    return [line for folder in _folders(root) for line in _status_lines(folder)]


def open_status(root: Path, base: str) -> list[str]:
    """The open tasks, those whose notes this branch put away, and a count of the rest, which
    came from ``base``. Every task when there is nothing to compare with."""
    from clerk_of_works import guards

    differing = _differing_here(root, base)
    if differing is None:
        return status(root)
    away = {task: commit for task, commit in put_away(root, base).items() if task not in differing}
    active = guards.active_scope(root)[0]
    lines: list[str] = []
    hidden = 0
    for name in sorted({folder.name for folder in _folders(root)} | set(away)):
        folder = root / STATE_DIR / name
        if name in away:
            lines.append(_way_back(name, away[name]))
        elif not has_notes(root, name):
            continue
        elif name in differing or name == active or _unfinished(folder):
            lines += _status_lines(folder)
        else:
            hidden += 1
    if hidden:
        lines = lines or ["clerk: no open tasks"]
        lines.append(
            f"clerk: {hidden} more came from {base} and are not open here;"
            " `clerk task status --all` lists them"
        )
    return lines


def has_notes(root: Path, task_id: str) -> bool:
    return any((root / STATE_DIR / task_id / name).is_file() for name in NOTES)


def _unfinished(folder: Path) -> bool:
    """A feature is left, or nobody can tell."""
    try:
        features = _load(folder / "feature-list.json").get("features", [])
    except TaskError:
        return True
    return any(not f.get("passes") for f in features)


def _features_file(root: Path, task_id: str) -> Path:
    folder = task_dir(root, task_id)
    if not folder.exists():
        raise TaskError(f'no task {task_id}; run `clerk task start {task_id} "<title>"`')
    return folder / "feature-list.json"


def _load(path: Path) -> dict:
    """The feature list, or a TaskError when it cannot be read or has the wrong shape, so
    that no caller goes on to rewrite a file it did not understand."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise TaskError(f"cannot read {path.name}: {exc}") from exc
    return _parse(text, path)


def _parse(text: str, path: Path) -> dict:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise TaskError(f"cannot read {path.name}: {exc}") from exc
    features = data.get("features", []) if isinstance(data, dict) else None
    if not isinstance(features, list) or not all(isinstance(f, dict) for f in features):
        raise TaskError(
            f'cannot read {path.name}: it should be an object whose "features" is a list of objects'
        )
    return data


def add_feature(root: Path, task_id: str, description: str) -> int:
    path = _features_file(root, task_id)
    data = _load(path)
    features = data.setdefault("features", [])
    number = max((f["id"] for f in features if isinstance(f.get("id"), int)), default=0) + 1
    features.append({"id": number, "description": description.strip(), "passes": False})
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return number


def set_passing(root: Path, task_id: str, number: int, passes: bool = True) -> str:
    path = _features_file(root, task_id)
    data = _load(path)
    for feature in data.get("features", []):
        if feature.get("id") == number:
            feature["passes"] = passes
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            return feature.get("description", "")
    raise TaskError(f"task {task_id} has no feature {number}")


def write_scope(root: Path, task_id: str, scope: list[str]) -> Path | None:
    """Write scope to the committed task state so other branches can read it."""
    folder = task_dir(root, task_id)
    if not folder.exists():
        return None
    path = folder / "scope.json"
    data = json.dumps({"task": task_id, "scope": scope}, indent=2) + "\n"
    path.write_text(data, encoding="utf-8")
    return path


def read_scope(root: Path, task_id: str) -> list[str]:
    """Read the declared scope from committed task state."""
    path = task_dir(root, task_id) / "scope.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [str(s) for s in data.get("scope", [])]
    except (OSError, json.JSONDecodeError, ValueError):
        return []


def list_features(root: Path, task_id: str) -> list[str]:
    data = _load(_features_file(root, task_id))
    return [
        f"{'[x]' if f.get('passes') else '[ ]'} {f.get('id')}. {f.get('description', '')}"
        for f in data.get("features", [])
    ]


def feature_counts(root: Path, task_id: str) -> tuple[int, int]:
    """(passing, total) for a task's features. Returns (0, 0) if none."""
    try:
        data = _load(_features_file(root, task_id))
    except TaskError:
        return 0, 0
    features = data.get("features", [])
    passing = sum(1 for f in features if f.get("passes"))
    return passing, len(features)


def first_failing(root: Path, task_id: str) -> str:
    """Description of the first failing feature, or empty string."""
    try:
        data = _load(_features_file(root, task_id))
    except TaskError:
        return ""
    for f in data.get("features", []):
        if not f.get("passes"):
            return str(f.get("description", ""))
    return ""


def _commit_stats(root: Path, base: str) -> dict[str, int]:
    """Commit and diff stats for the branch vs base."""
    from clerk_of_works import git, trailers

    log = git.run(root, "log", "--format=%H", f"{base}..HEAD", check=False)
    total = sum(1 for line in log.strip().splitlines() if line)
    # Whole messages, NUL-separated: a squash merge leaves the labels where
    # `%(trailers)` does not see them (see trailers.provenance).
    messages = git.run(root, "log", "-z", "--format=%B", f"{base}..HEAD", check=False)
    ai_count = sum(1 for message in messages.split("\0") if trailers.provenance(message)[0])
    numstat = git.run(root, "diff", "--numstat", f"{base}...HEAD", check=False)
    files_changed = insertions = deletions = 0
    for line in numstat.strip().splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            files_changed += 1
            if parts[0].isdigit():
                insertions += int(parts[0])
            if parts[1].isdigit():
                deletions += int(parts[1])
    return {
        "total_commits": total,
        "ai_assisted": ai_count,
        "files_changed": files_changed,
        "insertions": insertions,
        "deletions": deletions,
    }


def _heading(progress: str) -> str:
    return progress.split("\n", 1)[0].lstrip("# ").strip()


def _task_title(root: Path, task_id: str) -> str:
    try:
        progress = task_dir(root, task_id) / "progress.md"
        if progress.exists():
            return _heading(progress.read_text(encoding="utf-8"))
    except TaskError:
        pass
    return ""


def _to_review(root: Path, base: str) -> list[str]:
    """What `clerk check --base` lists for a person to review: each notice, and each finding
    that is accepted or claimed to be, with what says so."""
    from clerk_of_works import accept, checks, git
    from clerk_of_works.config import load

    config = load(root, ref=base)  # the base's rules, as the check judges the branch
    by = accept.accepted_by(config, "base", base)
    found, _ = checks.run_all(git.collect(root, "base", base), config, branch=True)
    kept, _ = accept.apply(found, {ident: rule for ident, (rule, _) in by.items()}, config, by)
    # The lines hold the branch's own text, and this goes into Markdown. Each is escaped and
    # put in one code span, so an HTML comment cannot hide it and no link in it is read.
    lines = [f.render().replace("`", "'") for f in kept if f.always_listed]
    return [f"- `{html.escape(line, quote=False)}`" for line in lines]


def _summary_extras(root: Path, base: str) -> list[str]:
    from clerk_of_works import git, team

    extras: list[str] = []
    try:
        extras.extend(_to_review(root, base))
    except Exception:  # a check that fails here must not take the rest of the summary with it
        extras.append("- accepted findings could not be listed here; see the output of the check")
    # Only the decisions this branch adds, not the whole log.
    code, diff_out = git.run_with_code(root, "diff", f"{base}...HEAD", "--", team.DECISIONS)
    added = sum(1 for ln in diff_out.splitlines() if ln.startswith("+- ")) if code == 0 else 0
    if added:
        extras.append(f"- {added} decision(s) recorded")
    return extras


def changed_task_ids(root: Path, base: str, ref: str = "HEAD") -> tuple[str, ...] | None:
    """Task ids whose ``.clerk/state/`` files this branch adds or modifies.

    Returns ``None`` when the diff cannot run (no shared history), ``()``
    when the diff succeeds but no task state files were changed.
    """
    from clerk_of_works import git

    code, out = git.run_with_code(
        root, "diff", "--name-only", "-z", f"{base}...{ref}", "--", ".clerk/state/"
    )
    if code is None or code != 0:
        return None
    ids: set[str] = set()
    for name in out.split("\0"):
        name = name.strip()
        if not name:
            continue
        segment = name.removeprefix(".clerk/state/").split("/", 1)[0]
        if segment:
            ids.add(segment)
    return tuple(sorted(ids))


# --- notes that a branch brings, and notes it put away --------------------------

_COMMIT = "commit:"


def _note_paths(task_id: str) -> list[str]:
    return [(STATE_DIR / task_id / name).as_posix() for name in NOTES]


def _task_of(path: str) -> str:
    """The task one of whose notes ``path`` is, or "" for any other file."""
    folder, _, name = path.rpartition("/")
    state, _, task_id = folder.rpartition("/")
    return task_id if name in NOTES and state == STATE_DIR.as_posix() else ""


def _tasks_listed(root: Path, *args: str) -> set[str] | None:
    """The tasks whose notes a git command lists, or None when it cannot run."""
    from clerk_of_works import git

    code, out = git.run_with_code(root, *args, "--", f"{STATE_DIR.as_posix()}/")
    return {t for t in map(_task_of, out.split("\0")) if t} if code == 0 else None


def _tasks_brought(root: Path, base: str, ref: str = "HEAD") -> set[str] | None:
    """The tasks whose notes merging ``ref`` into ``base`` changes there."""
    # Without --no-renames, git lists one task's file as moved to another's and leaves out the old.
    return _tasks_listed(root, "diff", "--no-renames", "--name-only", "-z", f"{base}...{ref}")


def _differing(root: Path, commit: str) -> set[str] | None:
    """The tasks whose notes here, committed or not, ignored or not, are not as in ``commit``."""
    diff = ("diff", "--no-renames", "--name-only", "-z")
    found: set[str] = set()
    for args in ((*diff, commit, "HEAD"), (*diff, "--cached", commit), (*diff, commit),
                 ("ls-files", "-z", "--others")):  # fmt: skip
        listed = _tasks_listed(root, *args)
        if listed is None:
            return None
        found |= listed
    return found


def _differing_here(root: Path, base: str) -> set[str] | None:
    from clerk_of_works import git

    start = git.run(root, "merge-base", base, "HEAD", check=False).strip() if base else ""
    return _differing(root, start) if start else None


def _notes_in(root: Path, commit: str, task_id: str) -> dict[str, str]:
    """The path of each of the task's notes in ``commit``, with its mode and object id."""
    from clerk_of_works import git

    out = git.run(root, "ls-tree", "-z", commit, "--", *_note_paths(task_id))
    entries = (line.partition("\t") for line in out.split("\0") if line)
    return {path: entry for entry, _, path in entries}


def _holds_notes(root: Path, base: str, commit: str, task_id: str) -> bool:
    """Whether ``commit`` has notes that are not simply those it started from. It is compared
    with its own merge base: main may have got newer notes of the same task since."""
    from clerk_of_works import git

    notes = _notes_in(root, commit, task_id)
    start = git.run(root, "merge-base", base, commit, check=False).strip()
    return bool(notes) and notes != (_notes_in(root, start, task_id) if start else {})


def put_away(root: Path, base: str, ref: str = "HEAD") -> dict[str, str]:
    """The tasks whose notes the commits of ``ref`` hold but merging it would not bring, each
    with the newest commit that holds them. The task touched last comes first."""
    from clerk_of_works import git

    brought = _tasks_brought(root, base, ref)
    # --full-history: git leaves out the side of a merge that changed nothing in the end, which
    # is where the notes are. -m: only a merge may hold the notes of both its sides.
    code, out = git.run_with_code(
        root, "log", "--full-history", "--date-order", "-m", "--no-show-signature",
        "--no-renames", "--name-only", "-z", f"--format={_COMMIT}%H",
        f"{base}..{ref}", "--", f"{STATE_DIR.as_posix()}/",
    )  # fmt: skip
    if brought is None or code != 0:
        return {}
    touched: dict[str, dict[str, None]] = {}  # each task's commits, newest first
    commit = ""
    for word in (w.strip("\n") for w in out.split("\0")):
        if word.startswith(_COMMIT):
            commit = word.removeprefix(_COMMIT)
        elif (task_id := _task_of(word)) and _TASK_ID.fullmatch(task_id):
            touched.setdefault(task_id, {})[commit] = None
    found = {
        task_id: next((c for c in commits if _holds_notes(root, base, c, task_id)), "")
        for task_id, commits in touched.items()
        if task_id not in brought
    }
    return {task_id: commit for task_id, commit in found.items() if commit}


def _way_back(task_id: str, commit: str) -> str:
    return (
        f"{task_id}: notes put away; `git checkout {commit} -- {(STATE_DIR / task_id).as_posix()}`"
        " brings them back"
    )


def refuse_if_away(root: Path, task_id: str, base: str, ref: str = "") -> None:
    """No new notes over those that were put away, which they would hide. With ``ref``, the
    question is asked of a new worktree made from it, which has no uncommitted notes."""
    if not ref and task_id in (_differing_here(root, base) or ()):
        return
    if commit := put_away(root, base, ref or "HEAD").get(task_id):
        raise TaskError(_way_back(task_id, commit))


def clear_notes(root: Path, task_id: str, base: str) -> str:
    """Put the task's notes back as they were where the branch started, in a commit of their
    own. Returns what they said, and which commit still holds them."""
    from clerk_of_works import git

    folder = task_dir(root, task_id)
    head, start = git.head(root), git.merge_base(root, base, "HEAD")
    held, before = _notes_in(root, head, task_id), _notes_in(root, start, task_id)
    changed = sorted(p for p in {*held, *before} if held.get(p) != before.get(p))
    if not held or not changed:
        raise TaskError(f"this branch brings no notes of task {task_id} to {base}")
    if task_id in (_differing(root, head) or ()):
        raise TaskError(f"{folder.relative_to(root).as_posix()} has uncommitted notes")
    features = _load(folder / "feature-list.json").get("features", [])
    left = [str(f.get("description", "")) for f in features if not f.get("passes")]
    if left:
        raise TaskError(f"task {task_id} is not finished ({left[0]}); its notes stay")
    said = _handover(folder, head)
    _commit_notes_of(root, start, changed, f"chore: put away the notes of task {task_id}")
    if _notes_in(root, "HEAD", task_id) != before:
        raise TaskError("a git hook changed the notes in the commit, so some still come along")
    notes = _note_paths(task_id)
    rest = sorted(p.relative_to(root).as_posix() for p in folder.rglob("*") if not p.is_dir())
    if kept := [path for path in rest if path not in notes]:
        said += f"\nclerk: kept, as clerk did not write it: {', '.join(kept)}"
    return said


def _commit_notes_of(root: Path, commit: str, paths: list[str], message: str) -> None:
    """Commit these files, and no others, as they are in ``commit``: all of it or nothing."""
    from clerk_of_works import git

    def put(source: str) -> None:
        git.run(root, "restore", f"--source={source}", "--staged", "--worktree", "--", *paths)

    head, done = git.head(root), False
    try:
        put(commit)
        # The project's hooks run here, and may take as long as its tests do.
        git.run(root, "commit", "-q", "-m", message, "--", *paths, timeout=3600)
        done = True
    except git.GitError as exc:
        why = f"git refused the commit, so the notes are back where they were: {exc}"
        raise TaskError(why) from exc
    finally:
        if not done:
            put(head)


def _handover(folder: Path, commit: str) -> str:
    """What the notes say, for the pull request, as nobody finds them on main."""
    root, task_id = folder.parents[2], folder.name

    def read(name: str) -> str:
        path = folder / name
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""

    # A note may run over several lines, so the last one starts at the last time stamp.
    entries = re.split(r"(?m)^- (?=\d{4}-\d\d-\d\d )", read("progress.md"))[1:]
    questions = [ln for ln in read("open-questions.md").splitlines() if ln.strip()]
    asked = [ln for ln in questions if not ln.startswith("# ")]
    return "\n".join(
        [
            _heading(read("progress.md")) or task_id,
            f"notes put away; commit {commit} still holds them",
            "features:",
            *(list_features(root, task_id) or ["none"]),
            "open questions:",
            *(asked or ["none"]),
            "last note:",
            entries[-1].strip() if entries else "none",
        ]
    )


# --- summary -------------------------------------------------------------------


def detect_task(root: Path, base: str) -> str:
    """Work out the task id from the notes the branch brings, else from those it put away."""
    brought = _tasks_brought(root, base)
    if brought:
        return next(iter(brought)) if len(brought) == 1 else ""
    return next(iter(put_away(root, base)), "")


def _progress(root: Path, task_id: str, base: str) -> tuple[str, int, int]:
    """The task's title, and its features passing and in all. Of notes that were put away,
    from the commit that holds them: the folder may hold those of an earlier part."""
    from clerk_of_works import git

    commit = put_away(root, base).get(task_id)
    if not commit:
        return _task_title(root, task_id), *feature_counts(root, task_id)

    def read(name: str) -> str:
        path = (STATE_DIR / task_id / name).as_posix()
        return git.run(root, "cat-file", "blob", f"{commit}:{path}", check=False)

    try:
        name = "feature-list.json"
        features = _parse(read(name), Path(name)).get("features", [])
    except TaskError:
        features = []
    return _heading(read("progress.md")), sum(1 for f in features if f.get("passes")), len(features)


def summary(root: Path, task_id: str, base: str) -> str:
    """Markdown summary for CI job output or local review."""
    lines: list[str] = []
    title, passing, total = _progress(root, task_id, base) if task_id else ("", 0, 0)
    header = f"## Clerk: task {task_id}" if task_id else "## Clerk: branch summary"
    if title:
        header += f" -- {title}"
    lines.append(header)
    lines.append("")

    if total:
        lines.append(f"- {passing}/{total} features passing")

    stats = _commit_stats(root, base)
    plural = "s" if stats["total_commits"] != 1 else ""
    commit_desc = f"{stats['total_commits']} commit{plural}"
    if stats["ai_assisted"]:
        commit_desc += f" ({stats['ai_assisted']} AI-assisted)"
    lines.append(f"- {commit_desc}")

    if stats["files_changed"]:
        lines.append(
            f"- {stats['files_changed']} files changed,"
            f" +{stats['insertions']} -{stats['deletions']} lines"
        )

    lines.extend(_summary_extras(root, base))
    lines.extend(
        f"- merging brings `{STATE_DIR.as_posix()}/{name}/` along; when the work is ready for"
        f" review, run `clerk task clear-notes {name}`"
        for name in sorted(_tasks_brought(root, base) or ())
        if _TASK_ID.fullmatch(name) and _notes_in(root, "HEAD", name)
    )
    return "\n".join(lines)
