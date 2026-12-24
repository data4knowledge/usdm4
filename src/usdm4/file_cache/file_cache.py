import os
import yaml

# The C (libyaml) safe loader when PyYAML was built with it, else the pure
# Python one. Same result; about 5x faster on the CT and BC caches (15 MB
# CT: 18 s → 3 s), which every Builder reads.
_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class FileCache:
    def __init__(self, filepath: str, filename: str):
        self.filename = filename
        self.filepath = filepath

    def exists(self) -> bool:
        return self._file_exists()

    def save(self, data: dict) -> None:
        """Write the file if there is none."""
        if not self._file_exists():
            self.replace(data)

    def replace(self, data: dict) -> None:
        """Write the file, over any there is. It is written beside the old one
        and swapped in when complete, so a failure leaves the old one as it was."""
        partial = f"{self._full_filepath()}.partial"
        try:
            with open(partial, "w", encoding="utf-8") as f:
                yaml.dump(data, f, indent=2, sort_keys=True)
            os.replace(partial, self._full_filepath())
        except Exception as e:
            if os.path.isfile(partial):
                os.remove(partial)
            raise Exception(f"Failed to save file '{self._full_filepath()}', {str(e)}")

    def read(self) -> dict:
        try:
            if self._file_exists():
                with open(self._full_filepath(), encoding="utf-8") as f:
                    return yaml.load(f, Loader=_LOADER)
            else:
                raise Exception(
                    f"Failed to read file '{self._full_filepath()}', does not exist"
                )
        except Exception as e:
            raise Exception(f"Failed to read file '{self._full_filepath()}', {str(e)}")

    def _file_exists(self) -> bool:
        return os.path.isfile(self._full_filepath())

    def _full_filepath(self) -> str:
        return os.path.join(self.filepath, self.filename)
