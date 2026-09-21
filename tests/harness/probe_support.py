"""Shared support for the native fixture probes."""
import os


def replace_once(source, needle, replacement):
    assert source.count(needle) == 1, f"source rewrite needle count != 1: {needle!r}"
    result = source.replace(needle, replacement)
    assert result != source, f"source rewrite made no change: {needle!r}"
    return result


def isolated_env(tree, extra_excludes=()):
    excluded = {"HOME", "DBUS_SESSION_BUS_ADDRESS", *extra_excludes}
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GH_", "GITHUB_", "QS_", "QT_", "XDG_"))
           and key not in excluded}
    for variable, directory in (("HOME", "home"), ("XDG_CONFIG_HOME", "config"),
                                ("XDG_DATA_HOME", "data"), ("XDG_STATE_HOME", "state"),
                                ("XDG_CACHE_HOME", "cache"), ("XDG_RUNTIME_DIR", "runtime")):
        path = tree / directory
        path.mkdir(mode=0o700)
        env[variable] = str(path)
    return env


def scrubbed(log, root, tree):
    log.seek(0)
    return log.read().replace(str(root), "<source>").replace(str(tree), "<probe>")
