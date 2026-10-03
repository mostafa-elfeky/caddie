"""List local folders for the project chooser without reading their files."""
import os
from pathlib import Path


def folders(value=None):
    if value is not None and not isinstance(value, str):
        raise ValueError('Choose a folder or enter its full path.')
    path = Path(value.strip()).expanduser() if value and value.strip() else Path.home()
    if not path.is_absolute():
        raise ValueError('Enter the full folder path, starting with /.')
    try:
        path = path.resolve(strict=True)
        if not path.is_dir():
            raise ValueError('Choose a folder, not a file.')
        children = []
        with os.scandir(path) as entries:
            for entry in entries:
                if entry.name.startswith('.'):
                    continue
                try:
                    if entry.is_dir():
                        children.append({'name': entry.name, 'path': str(Path(entry.path).resolve())})
                except OSError:
                    continue
    except FileNotFoundError as exc:
        raise ValueError('That folder no longer exists. Choose another folder.') from exc
    except PermissionError as exc:
        raise ValueError('Caddie cannot read this folder. Choose another folder or check its permissions.') from exc
    except (OSError, RuntimeError) as exc:
        raise ValueError('This folder cannot be opened. Check the path and try again.') from exc
    engine = Path(__file__).resolve().parent
    shortcuts = [{'name': 'Home', 'path': str(Path.home())},
                 {'name': engine.parent.name or '/', 'path': str(engine.parent)},
                 {'name': 'Caddie', 'path': str(engine)}]
    return {'path': str(path), 'name': path.name, 'parent': str(path.parent) if path != path.parent else None,
            'folders': sorted(children, key=lambda entry: (entry['name'].casefold(), entry['name'])),
            'shortcuts': shortcuts}
