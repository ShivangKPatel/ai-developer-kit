"""Cloud Ops keyboard menus, using the AI Developer Kit terminal controls."""
import os
import shutil
import sys
import textwrap
from contextlib import contextmanager

TTY = sys.stdin.isatty() and sys.stdout.isatty() and os.environ.get("TERM") != "dumb"


@contextmanager
def keyboard():
    if os.name == "nt":
        import msvcrt

        def read():
            key = msvcrt.getwch()
            if key in ("\x00", "\xe0"):
                return {"H": "up", "P": "down", "K": "up", "M": "down"}.get(msvcrt.getwch(), "")
            return key
        yield read
    else:
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)

        def read():
            key = os.read(fd, 1)
            if not key:
                raise EOFError("Terminal input closed")
            if key == b"\x1b":
                import select
                if select.select([fd], [], [], 0.12)[0] and os.read(fd, 1) in (b"[", b"O"):
                    return {b"A": "up", b"B": "down", b"C": "down", b"D": "up"}.get(os.read(fd, 1), "")
                return "q"
            return key.decode("ascii", "ignore")

        try:
            tty.setcbreak(fd)
            yield read
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


def menu(title, items, multi=False, *, description=""):
    """Use arrow keys, space for multi-select, Enter, and Q; leave state unchanged on cancel."""
    if not items:
        raise ValueError("No menu choices")
    def safe(text):
        return "".join(c if c.isprintable() else "?" for c in str(text))
    index, marked = 0, set()
    keys = "Up/Down  " + ("Space mark  A all  " if multi else "") + "Enter choose  Q quit"
    print("\033[?1049h\033[?25l", end="")
    try:
        with keyboard() as read:
            while True:
                width, height = shutil.get_terminal_size()
                width, height = width or 80, height or 24
                # Keep the same alternate-screen layout and highlighted selection as the main installer.
                help_lines = textwrap.wrap(safe(description), max(8, width - 2))[:max(0, min(4, height - 10))]
                size = max(1, min(height - 8 - len(help_lines), 14))
                start = max(0, min(index - size // 2, len(items) - size))
                rows = [("CLOUD OPS KIT    /    " + safe(title))[:max(8, width - 2)], "", *help_lines, keys[:max(8, width - 2)], ""]
                for i in range(start, min(len(items), start + size)):
                    mark = ("[x] " if i in marked else "[ ] ") if multi else ""
                    label = safe(items[i])
                    row = ("> " if i == index else "  ") + mark + label
                    row = row[:max(8, width - 2)]
                    rows.append("\033[1;36m" + row + "\033[0m" if i == index else row)
                rows += ["", f"{index+1}/{len(items)}" + (f"    {len(marked)} selected" if multi else "")]
                print("\033[H\033[2J" + "\n".join(rows), end="", flush=True)
                key = read()
                if key in ("q", "Q", "\x03", "\x1b"):
                    raise EOFError("Cancelled")
                if key in ("up", "k"):
                    index = (index - 1) % len(items)
                if key in ("down", "j"):
                    index = (index + 1) % len(items)
                if multi and key == " ":
                    marked.symmetric_difference_update([index])
                if multi and key in ("a", "A"):
                    marked = set() if len(marked) == len(items) else set(range(len(items)))
                if key in ("\r", "\n"):
                    if not multi:
                        return index
                    if marked:
                        return sorted(marked)
    finally:
        print("\033[0m\033[?25h\033[?1049l", end="", flush=True)
