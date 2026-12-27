import os
import sys

from . import CookbookError, files, recipe


def back_up(name):
    source = files.file_of(name)
    folder = files.folder() / "backup"
    folder.mkdir(exist_ok=True)
    temp = folder / f".{source.name}.{os.getpid()}"
    try:
        temp.write_bytes(source.read_bytes())
        temp.chmod(source.stat().st_mode & 0o777)
        os.link(temp, folder / source.name)
    except FileExistsError:
        raise CookbookError(f"{source.name} has a backup already, not migrated")
    finally:
        temp.unlink(missing_ok=True)


def migrate(name, dry_run):
    old = files.load(name)
    version = old.get("version", 1)
    if version == files.NEWEST:
        return
    new = recipe.upgraded(old)
    if (files.folder() / "backup" / f"{name}.json").exists():
        raise CookbookError(f"{name}.json has a backup already, not migrated")
    if not dry_run:
        back_up(name)
        files.save(name, new)
    print(f"{name}.json: {version} -> {files.NEWEST}")


def migrate_all(dry_run):
    problems = 0
    for name in files.names():
        try:
            migrate(name, dry_run)
        except (CookbookError, OSError) as error:
            print(f"cookbook: {error}", file=sys.stderr)
            problems = 1
    return problems
