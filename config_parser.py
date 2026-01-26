"""Parse the user_data.txt configuration file."""


def load_user_data(filepath: str = "user_data.txt") -> dict:
    """Read key=value pairs from the data file, ignoring comments and blanks."""
    data = {}
    with open(filepath, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip()
    return data
